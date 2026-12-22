"""Payment-approval domain logic.

Tools in ``server.py`` call these functions. Store and Courier are injected
so tests exercise decode, policy, idempotency, and preimage checks without
standing up relays or Neon.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from agentic_pay_mcp.courier import CourierTransport
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.invoice import decode_invoice
from agentic_pay_mcp.pairings import resolve_request_policy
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


def _now(now: int | None) -> int:
    return int(time.time() if now is None else now)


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
        return await _existing_request_result(store, existing)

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
        return await _existing_request_result(store, stored)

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

    return {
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
    }


async def check_payment_status(
    store: PaymentStore,
    courier: CourierTransport,
    *,
    npub: str,
    request_id: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    if not request_id or not isinstance(request_id, str):
        raise PaymentError("request_id is required")

    await store.expire_due(patron, now=clock)
    row = await store.get_request(patron, request_id.strip())
    if row is None:
        raise PaymentError("unknown request_id")

    if row.status == "paid":
        receipt = await store.get_receipt_by_hash(patron, row.payment_hash)
        return _status_result(row, receipt)

    if row.status != "pending":
        return _status_result(row, None)

    if request_expired(row.expires_at, now=clock):
        row.status = "expired"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None)

    reply = await courier.collect(patron, row.request_id)
    if reply is None:
        return _status_result(row, None)

    response = verify_signed_reply(reply, patron)
    if response.request_id != row.request_id:
        raise PaymentError("response request_id does not match")
    if not row.dry_run and response.payment_hash and response.payment_hash != row.payment_hash:
        raise PaymentError("response payment_hash does not match this invoice")

    if response.decision == "denied":
        row.status = "denied"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None)

    if response.decision == "expired":
        row.status = "expired"
        row.error = response.error
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None)

    if response.decision == "failed":
        row.status = "failed"
        row.error = response.error or "payment failed"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None)

    # approved
    if row.dry_run:
        row.status = "paid"
        row.updated_at = clock
        await store.update_request(row)
        return _status_result(row, None)

    try:
        preimage = require_matching_preimage(response.preimage, row.payment_hash)
    except PaymentError as exc:
        row.status = "failed"
        row.error = str(exc)
        row.updated_at = clock
        await store.update_request(row)
        raise

    receipt = await _record_paid(store, row, preimage, paid_at=response.paid_at or clock)
    return _status_result(row, receipt)


async def list_receipts(
    store: PaymentStore,
    *,
    npub: str,
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise PaymentError("limit must be a positive integer")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise PaymentError("offset must be a non-negative integer")
    limit = min(limit, MAX_PAGE)
    if status is not None and status != "":
        if status not in {"pending", "paid", "denied", "expired", "failed", "cancelled"}:
            raise PaymentError("status filter is not a known request status")
    else:
        status = None
    total, rows = await store.list_history(patron, limit=limit, offset=offset, status=status)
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
