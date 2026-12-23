"""Payment-approval domain logic.

Tools in ``server.py`` call these functions. Store and Courier are injected
so tests exercise decode, policy, idempotency, and preimage checks without
standing up relays or Neon.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from agentic_pay_mcp.courier import CourierTransport
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.invoice import decode_invoice
from agentic_pay_mcp.pairings import approval_wait_for_origin, resolve_request_policy
from agentic_pay_mcp.policy import HOUR_SECONDS, enforce_spend_policy, validate_policy_values
from agentic_pay_mcp.protocol import (
    PaymentApprovalRequest,
    clip_agent_note,
    clip_origin,
    request_expired,
    require_matching_preimage,
    verify_signed_reply,
)
from agentic_pay_mcp.store import (
    PaymentReceipt,
    PaymentRequest,
    PaymentStore,
    load_policy,
    require_npub,
)

PING_TTL_SECONDS = 600
MAX_PAGE = 100
# Horizon allows 170s, but MCP clients commonly time out a silent tool call
# around 30–60s and Horizon does not stream keepalives. Cap each wait so the
# HTTP call returns before those shorter client limits.
MAX_STATUS_WAIT_PER_CALL_SECONDS = 25
STATUS_POLL_INTERVAL_SECONDS = 2.5
MAX_STATUS_WAIT_SECONDS = 600

HANDS_FREE_POLL = (
    "Do not ask the user to reply or confirm in chat. "
    "Call agentic_pay_check_payment_status immediately and keep polling until "
    "status leaves pending (paid, denied, expired, failed, or cancelled) "
    "or remaining_wait_seconds reaches 0."
)

Clock = int | Callable[[], int] | None


def _now(now: Clock) -> int:
    if now is None:
        return int(time.time())
    if callable(now):
        return int(now())
    return int(now)


def remaining_approval_wait_seconds(
    *,
    created_at: int,
    approval_wait_seconds: int,
    expires_at: int,
    now: int,
) -> int:
    """Seconds left in the patron response window, clamped to invoice expiry.

    ``approval_wait_seconds`` is how long the patron wants to give themselves
    to respond. The Lightning invoice ``expires_at`` is a separate timeout.
    """
    wait_left = (int(created_at) + int(approval_wait_seconds)) - int(now)
    invoice_left = int(expires_at) - int(now)
    return max(0, int(min(wait_left, invoice_left)))


def validate_wait_seconds(value: int | None) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int):
        raise PaymentError("wait_seconds must be an integer")
    if value < 0 or value > MAX_STATUS_WAIT_SECONDS:
        raise PaymentError(f"wait_seconds must be between 0 and {MAX_STATUS_WAIT_SECONDS}")
    return value


def _next_action_for_status(
    status: str,
    *,
    remaining_wait_seconds: int,
    request_id: str,
    expires_at: int | None = None,
) -> str:
    if status == "paid":
        return "Proceed with the workflow using the returned preimage."
    if status == "pending":
        if remaining_wait_seconds > 0:
            poll_wait = min(MAX_STATUS_WAIT_PER_CALL_SECONDS, remaining_wait_seconds)
            return (
                f"{HANDS_FREE_POLL} Call agentic_pay_check_payment_status with "
                f"request_id={request_id} and wait_seconds={poll_wait}."
            )
        expiry = f"expires_at={expires_at}" if expires_at is not None else "expires_at"
        return (
            "The patron's approval wait window (approval_wait_seconds) has elapsed "
            "without a reply. This request is still pending; the Lightning invoice "
            f"itself remains pending until {expiry}. Stop looping on "
            "agentic_pay_check_payment_status and tell the patron clearly that the "
            "wait window ended while the invoice is still live. A later approval "
            "before invoice expiry can still be collected with one "
            "agentic_pay_check_payment_status call."
        )
    return f"The request is {status}. Stop waiting and continue from that outcome."


async def _with_wait_guidance(
    store: PaymentStore,
    result: dict[str, Any],
    *,
    patron: str,
    origin_mcp: str,
    created_at: int,
    expires_at: int,
    now: int,
) -> dict[str, Any]:
    wait = await approval_wait_for_origin(store, patron, origin_mcp)
    remaining = remaining_approval_wait_seconds(
        created_at=created_at,
        approval_wait_seconds=wait,
        expires_at=expires_at,
        now=now,
    )
    if result.get("status") != "pending":
        remaining = 0
    result["approval_wait_seconds"] = wait
    result["remaining_wait_seconds"] = remaining
    result["wait_seconds_per_call"] = MAX_STATUS_WAIT_PER_CALL_SECONDS
    result["next_action"] = _next_action_for_status(
        str(result.get("status") or ""),
        remaining_wait_seconds=remaining,
        request_id=str(result.get("request_id") or ""),
        expires_at=expires_at,
    )
    return result


async def request_payment(
    store: PaymentStore,
    courier: CourierTransport,
    *,
    npub: str,
    bolt11: str,
    origin_mcp: str = "",
    agent_note: str = "",
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    decoded = decode_invoice(bolt11, now=clock)
    origin = clip_origin(origin_mcp)
    note = clip_agent_note(agent_note)

    await store.expire_due(patron, now=clock)
    existing = await store.get_request_by_hash(patron, decoded.payment_hash)
    if existing is not None:
        return await _with_wait_guidance(
            store,
            await _existing_request_result(store, existing),
            patron=patron,
            origin_mcp=existing.origin_mcp,
            created_at=existing.created_at,
            expires_at=existing.expires_at,
            now=clock,
        )

    policy, origin_scope = await resolve_request_policy(store, patron, origin, now=clock)
    recent = await store.count_requests_since(patron, clock - HOUR_SECONDS, origin_mcp=origin_scope)
    enforce_spend_policy(policy, amount_sats=decoded.amount_sats, requests_in_last_hour=recent)

    request_id = str(uuid.uuid4())
    row = PaymentRequest(
        request_id=request_id,
        patron_npub=patron,
        payment_hash=decoded.payment_hash,
        bolt11=decoded.bolt11,
        amount_sats=decoded.amount_sats,
        description=decoded.description,
        payee_pubkey=decoded.payee_pubkey,
        expires_at=decoded.expires_at,
        origin_mcp=origin,
        agent_note=note,
        status="pending",
        dry_run=False,
        created_at=clock,
        updated_at=clock,
    )
    stored = await store.insert_request(row)
    if stored.request_id != request_id:
        return await _with_wait_guidance(
            store,
            await _existing_request_result(store, stored),
            patron=patron,
            origin_mcp=stored.origin_mcp,
            created_at=stored.created_at,
            expires_at=stored.expires_at,
            now=clock,
        )

    payload = PaymentApprovalRequest(
        request_id=request_id,
        dry_run=False,
        bolt11=decoded.bolt11,
        payment_hash=decoded.payment_hash,
        amount_sats=decoded.amount_sats,
        description=decoded.description,
        payee_pubkey=decoded.payee_pubkey,
        expires_at=decoded.expires_at,
        origin_mcp=origin,
        agent_note=note,
        created_at=clock,
    )
    try:
        await courier.dispatch(patron, payload)
    except Exception:
        stored.status = "failed"
        stored.error = "Secure Courier dispatch failed"
        stored.updated_at = clock
        await store.update_request(stored)
        raise

    return await _with_wait_guidance(
        store,
        {
            "success": True,
            "request_id": request_id,
            "status": "pending",
            "bolt11": decoded.bolt11,
            "payment_hash": decoded.payment_hash,
            "amount_sats": decoded.amount_sats,
            "description": decoded.description,
            "payee_pubkey": decoded.payee_pubkey,
            "expires_at": decoded.expires_at,
            "origin_mcp": origin,
            "agent_note": note,
            "idempotent": False,
        },
        patron=patron,
        origin_mcp=origin,
        created_at=clock,
        expires_at=decoded.expires_at,
        now=clock,
    )


async def check_payment_status(
    store: PaymentStore,
    courier: CourierTransport,
    *,
    npub: str,
    request_id: str,
    wait_seconds: int | None = 0,
    now: Clock = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
    monotonic: Callable[[], float] | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    requested_wait = validate_wait_seconds(wait_seconds)
    sleeper = sleep or asyncio.sleep
    clock_mono = monotonic or time.monotonic
    started = clock_mono()

    while True:
        clock = _now(now)
        result, origin, created_at, expires_at = await _check_payment_status_once(
            store, courier, patron=patron, request_id=request_id, now=clock,
        )
        pairing_wait = await approval_wait_for_origin(store, patron, origin)
        remaining = remaining_approval_wait_seconds(
            created_at=created_at,
            approval_wait_seconds=pairing_wait,
            expires_at=expires_at,
            now=clock,
        )
        elapsed = max(0.0, clock_mono() - started)
        # Always poll once. After the patron wait window, return immediately
        # even if the caller asked to wait, so a late approval is not missed
        # and the call does not hang.
        if result["status"] != "pending" or remaining <= 0 or requested_wait <= 0:
            return await _with_wait_guidance(
                store,
                result,
                patron=patron,
                origin_mcp=origin,
                created_at=created_at,
                expires_at=expires_at,
                now=clock,
            )

        budget = min(requested_wait, MAX_STATUS_WAIT_PER_CALL_SECONDS, remaining)
        leftover_budget = budget - elapsed
        if leftover_budget <= 0:
            return await _with_wait_guidance(
                store,
                result,
                patron=patron,
                origin_mcp=origin,
                created_at=created_at,
                expires_at=expires_at,
                now=clock,
            )

        await sleeper(min(STATUS_POLL_INTERVAL_SECONDS, leftover_budget))


async def _check_payment_status_once(
    store: PaymentStore,
    courier: CourierTransport,
    *,
    patron: str,
    request_id: str,
    now: int | None = None,
) -> tuple[dict[str, Any], str, int, int]:
    clock = _now(now)
    if not request_id or not isinstance(request_id, str):
        raise PaymentError("request_id is required")

    await store.expire_due(patron, now=clock)
    row = await store.get_request(patron, request_id.strip())
    if row is None:
        raise PaymentError("unknown request_id")

    if row.status == "paid":
        receipt = await store.get_receipt_by_hash(patron, row.payment_hash)
        return _status_result(row, receipt), row.origin_mcp, row.created_at, row.expires_at

    if row.status != "pending":
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    if request_expired(row.expires_at, now=clock):
        row.status = "expired"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    reply = await courier.collect(patron, row.request_id)
    if reply is None:
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    response = verify_signed_reply(reply, patron)
    if response.request_id != row.request_id:
        raise PaymentError("response request_id does not match")
    if not row.dry_run and response.payment_hash and response.payment_hash != row.payment_hash:
        raise PaymentError("response payment_hash does not match this invoice")

    if response.decision == "denied":
        row.status = "denied"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    if response.decision == "expired":
        row.status = "expired"
        row.error = response.error
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    if response.decision == "failed":
        row.status = "failed"
        row.error = response.error or "payment failed"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    # approved
    if row.dry_run:
        row.status = "paid"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None), row.origin_mcp, row.created_at, row.expires_at

    try:
        preimage = require_matching_preimage(response.preimage, row.payment_hash)
    except PaymentError as exc:
        row.status = "failed"
        row.error = str(exc)
        row.updated_at = clock
        await store.update_request(row)
        raise

    receipt = await _record_paid(store, row, preimage, paid_at=response.paid_at or clock)
    return _status_result(row, receipt), row.origin_mcp, row.created_at, row.expires_at


HISTORY_STATUSES = {"pending", "paid", "denied", "expired", "failed", "cancelled"}
HISTORY_SORTS = {"when", "amount", "status", "origin", "description"}


def _optional_unix(value: int | None, *, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise PaymentError(f"{field} must be a non-negative unix timestamp")
    return value


async def list_receipts(
    store: PaymentStore,
    *,
    npub: str,
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    origin_mcp: str | None = None,
    search: str | None = None,
    created_from: int | None = None,
    created_to: int | None = None,
    sort: str | None = None,
    direction: str | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise PaymentError("limit must be a positive integer")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise PaymentError("offset must be a non-negative integer")
    limit = min(limit, MAX_PAGE)
    if status is not None and status != "":
        if status not in HISTORY_STATUSES:
            raise PaymentError("status filter is not a known request status")
    else:
        status = None
    origin = clip_origin(origin_mcp) if origin_mcp else None
    needle = search.strip() if isinstance(search, str) and search.strip() else None
    if sort is not None and sort != "":
        if sort not in HISTORY_SORTS:
            raise PaymentError("sort is not a known receipt column")
    else:
        sort = None
    if direction is not None and direction != "":
        if direction not in {"asc", "desc"}:
            raise PaymentError("direction must be asc or desc")
    else:
        direction = None
    total, rows = await store.list_history(
        patron,
        limit=limit,
        offset=offset,
        status=status,
        origin_mcp=origin,
        search=needle,
        created_from=_optional_unix(created_from, field="created_from"),
        created_to=_optional_unix(created_to, field="created_to"),
        sort=sort,
        direction=direction,
    )
    return {"success": True, "total": total, "limit": limit, "offset": offset, "rows": rows}


async def list_pending_requests(store: PaymentStore, *, npub: str, now: int | None = None) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    rows = await store.list_pending(patron, now=clock)
    return {
        "success": True,
        "rows": [row.to_dict() for row in rows],
        "total": len(rows),
    }


async def submit_manual_preimage(
    store: PaymentStore,
    *,
    npub: str,
    request_id: str,
    preimage: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    await store.expire_due(patron, now=clock)
    row = await store.get_request(patron, request_id)
    if row is None:
        raise PaymentError("unknown request_id")
    if row.dry_run:
        raise PaymentError("a dry-run ping cannot be settled with a preimage")
    if row.status == "paid":
        receipt = await store.get_receipt_by_hash(patron, row.payment_hash)
        return _status_result(row, receipt)
    if row.status != "pending":
        raise PaymentError(f"request is {row.status} and cannot be settled")
    if request_expired(row.expires_at, now=clock):
        row.status = "expired"
        row.updated_at = clock
        await store.update_request(row)
        raise PaymentError("request has expired")

    matched = require_matching_preimage(preimage, row.payment_hash)
    receipt = await _record_paid(store, row, matched, paid_at=clock)
    return _status_result(row, receipt)


async def cancel_request(
    store: PaymentStore,
    *,
    npub: str,
    request_id: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    await store.expire_due(patron, now=clock)
    row = await store.get_request(patron, request_id)
    if row is None:
        raise PaymentError("unknown request_id")
    if row.status == "cancelled":
        return _status_result(row, None)
    if row.status != "pending":
        raise PaymentError(f"request is {row.status} and cannot be cancelled")
    row.status = "cancelled"
    row.updated_at = clock
    await store.update_request(row)
    return _status_result(row, None)


async def get_policy(store: PaymentStore, *, npub: str, now: int | None = None) -> dict[str, Any]:
    patron = require_npub(npub)
    policy = await load_policy(store, patron, now=_now(now))
    return {"success": True, **policy.to_dict()}


async def set_policy(
    store: PaymentStore,
    *,
    npub: str,
    max_sats_per_request: int,
    max_requests_per_hour: int,
    paused: bool,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    sats, hourly, pause = validate_policy_values(max_sats_per_request, max_requests_per_hour, paused)
    from agentic_pay_mcp.policy import PatronPolicy

    policy = PatronPolicy(
        patron_npub=patron,
        max_sats_per_request=sats,
        max_requests_per_hour=hourly,
        paused=pause,
        updated_at=clock,
    )
    stored = await store.upsert_policy(policy)
    return {"success": True, **stored.to_dict()}


async def test_watch_ping(
    store: PaymentStore,
    courier: CourierTransport,
    *,
    npub: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    request_id = str(uuid.uuid4())
    # Unique synthetic hash so dry-run rows do not collide on the
    # (patron_npub, payment_hash) constraint. The Courier payload still
    # carries an empty payment_hash, as the protocol specifies.
    synthetic_hash = f"dry-run-{request_id}"
    row = PaymentRequest(
        request_id=request_id,
        patron_npub=patron,
        payment_hash=synthetic_hash,
        bolt11="",
        amount_sats=0,
        description="Reachability ping for the Pricing Studio Watch app",
        payee_pubkey="",
        expires_at=clock + PING_TTL_SECONDS,
        origin_mcp="agentic-pay-mcp",
        agent_note="",
        status="pending",
        dry_run=True,
        created_at=clock,
        updated_at=clock,
    )
    await store.insert_request(row)
    payload = PaymentApprovalRequest(
        request_id=request_id,
        dry_run=True,
        bolt11="",
        payment_hash="",
        amount_sats=0,
        description="Reachability ping for the Pricing Studio Watch app",
        payee_pubkey="",
        expires_at=row.expires_at,
        origin_mcp="agentic-pay-mcp",
        agent_note="",
        created_at=clock,
    )
    await courier.dispatch(patron, payload)
    return {
        "success": True,
        "request_id": request_id,
        "status": "pending",
        "dry_run": True,
        "expires_at": row.expires_at,
    }


async def _existing_request_result(store: PaymentStore, existing: PaymentRequest) -> dict[str, Any]:
    receipt = None
    if existing.status == "paid":
        receipt = await store.get_receipt_by_hash(existing.patron_npub, existing.payment_hash)
    result = {
        "success": True,
        "request_id": existing.request_id,
        "status": existing.status,
        "bolt11": existing.bolt11,
        "payment_hash": existing.payment_hash,
        "amount_sats": existing.amount_sats,
        "description": existing.description,
        "payee_pubkey": existing.payee_pubkey,
        "expires_at": existing.expires_at,
        "origin_mcp": existing.origin_mcp,
        "agent_note": existing.agent_note,
        "idempotent": True,
    }
    if receipt is not None:
        result["preimage"] = receipt.preimage
        result["paid_at"] = receipt.paid_at
        result["receipt_id"] = receipt.receipt_id
    return result


async def _record_paid(
    store: PaymentStore,
    row: PaymentRequest,
    preimage: str,
    *,
    paid_at: int,
) -> PaymentReceipt:
    receipt = PaymentReceipt(
        receipt_id=str(uuid.uuid4()),
        request_id=row.request_id,
        patron_npub=row.patron_npub,
        payment_hash=row.payment_hash,
        amount_sats=row.amount_sats,
        preimage=preimage,
        paid_at=paid_at,
        description=row.description,
        origin_mcp=row.origin_mcp,
        bolt11=row.bolt11,
    )
    stored = await store.insert_receipt(receipt)
    row.status = "paid"
    row.updated_at = paid_at
    row.error = ""
    await store.update_request(row)
    return stored


def _status_result(row: PaymentRequest, receipt: PaymentReceipt | None) -> dict[str, Any]:
    result = {
        "success": True,
        "request_id": row.request_id,
        "status": row.status,
        "bolt11": row.bolt11,
        "payment_hash": row.payment_hash if not row.dry_run else "",
        "amount_sats": row.amount_sats,
        "description": row.description,
        "payee_pubkey": row.payee_pubkey,
        "expires_at": row.expires_at,
        "dry_run": row.dry_run,
        "error": row.error,
    }
    if receipt is not None:
        result["preimage"] = receipt.preimage
        result["paid_at"] = receipt.paid_at
        result["receipt_id"] = receipt.receipt_id
    return result
