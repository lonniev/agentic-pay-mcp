"""Associations of one Tollbooth DPYC MCP with one saved NWC connection."""

from __future__ import annotations

import time
import uuid
from typing import Any

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.nwc import require_entry_id
from agentic_pay_mcp.origin import resolve_origin_mcp
from agentic_pay_mcp.policy import PatronPolicy, validate_policy_values
from agentic_pay_mcp.protocol import clip_origin
from agentic_pay_mcp.store import (
    DEFAULT_APPROVAL_WAIT_SECONDS,
    Pairing,
    PaymentStore,
    load_policy,
    require_npub,
)

MAX_PAGE = 100
MIN_APPROVAL_WAIT_SECONDS = 10
MAX_APPROVAL_WAIT_SECONDS = 600


def _now(now: int | None) -> int:
    return int(time.time() if now is None else now)


def require_origin_mcp(origin_mcp: str) -> str:
    origin = clip_origin(origin_mcp)
    if not origin:
        raise PaymentError("origin_mcp is required")
    return origin


def validate_approval_wait_seconds(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PaymentError("approval_wait_seconds must be an integer")
    if value < MIN_APPROVAL_WAIT_SECONDS or value > MAX_APPROVAL_WAIT_SECONDS:
        raise PaymentError(
            f"approval_wait_seconds must be between {MIN_APPROVAL_WAIT_SECONDS} "
            f"and {MAX_APPROVAL_WAIT_SECONDS}"
        )
    return value


async def approval_wait_for_origin(store: PaymentStore, patron_npub: str, origin_mcp: str) -> int:
    origin = clip_origin(origin_mcp)
    if origin:
        pairing = await store.get_pairing_by_origin(patron_npub, origin)
        if pairing is not None:
            return pairing.approval_wait_seconds
    return DEFAULT_APPROVAL_WAIT_SECONDS


def pairing_as_policy(pairing: Pairing) -> PatronPolicy:
    return PatronPolicy(
        patron_npub=pairing.patron_npub,
        max_sats_per_request=pairing.max_sats_per_request,
        max_requests_per_hour=pairing.max_requests_per_hour,
        paused=pairing.paused,
        updated_at=pairing.updated_at,
    )


async def resolve_request_policy(
    store: PaymentStore,
    patron_npub: str,
    origin_mcp: str,
    *,
    now: int,
) -> tuple[PatronPolicy, str | None]:
    """Return the policy for a payment request and the origin used for the hourly count.

    A matching pairing uses that pairing's caps, pause, and hourly count.
    A request with no matching pairing keeps the default policy and the
    patron-wide hourly count, which is the behavior existing patrons already have.
    """
    origin = clip_origin(origin_mcp)
    if origin:
        pairing = await store.get_pairing_by_origin(patron_npub, origin)
        if pairing is not None:
            return pairing_as_policy(pairing), origin
    return await load_policy(store, patron_npub, now=now), None


async def _decorate(
    store: PaymentStore,
    pairing: Pairing,
    *,
    last_used: dict[str, int] | None = None,
) -> dict[str, Any]:
    entry = await store.get_nwc_entry(pairing.patron_npub, pairing.nwc_entry_id)
    item = pairing.to_dict()
    item["nwc_name"] = entry.name if entry is not None else ""
    item["nwc_available"] = entry is not None
    item["lud16"] = entry.lud16 if entry is not None else None
    used = last_used if last_used is not None else await store.last_used_by_origin(pairing.patron_npub)
    item["last_used"] = used.get(pairing.origin_mcp)
    return item


async def list_pairings(
    store: PaymentStore,
    *,
    npub: str,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    patron = require_npub(npub)
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise PaymentError("limit must be a positive integer")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise PaymentError("offset must be a non-negative integer")
    limit = min(limit, MAX_PAGE)
    total, rows = await store.list_pairings(patron, limit=limit, offset=offset)
    last_used = await store.last_used_by_origin(patron)
    decorated = [await _decorate(store, row, last_used=last_used) for row in rows]
    return {
        "success": True,
        "total": total,
        "limit": limit,
        "offset": offset,
        "rows": decorated,
    }


async def save_pairing(
    store: PaymentStore,
    *,
    npub: str,
    origin_mcp: str,
    nwc_entry_id: str,
    max_sats_per_request: int | None = None,
    max_requests_per_hour: int | None = None,
    paused: bool | None = None,
    approval_wait_seconds: int | None = None,
    pairing_id: str = "",
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    origin = require_origin_mcp(await resolve_origin_mcp(origin_mcp))
    entry_id = require_entry_id(nwc_entry_id)
    entry = await store.get_nwc_entry(patron, entry_id)
    if entry is None:
        raise PaymentError("NWC connection is not available")

    existing = None
    if pairing_id:
        existing = await store.get_pairing(patron, pairing_id.strip())
        if existing is None:
            raise PaymentError("unknown pairing_id")
    else:
        existing = await store.get_pairing_by_origin(patron, origin)

    if existing is None:
        fallback = await load_policy(store, patron, now=clock)
        sats = fallback.max_sats_per_request if max_sats_per_request is None else max_sats_per_request
        hourly = fallback.max_requests_per_hour if max_requests_per_hour is None else max_requests_per_hour
        pause = fallback.paused if paused is None else paused
        wait = DEFAULT_APPROVAL_WAIT_SECONDS if approval_wait_seconds is None else approval_wait_seconds
        created = clock
        new_id = str(uuid.uuid4())
    else:
        sats = existing.max_sats_per_request if max_sats_per_request is None else max_sats_per_request
        hourly = existing.max_requests_per_hour if max_requests_per_hour is None else max_requests_per_hour
        pause = existing.paused if paused is None else paused
        wait = existing.approval_wait_seconds if approval_wait_seconds is None else approval_wait_seconds
        created = existing.created_at
        new_id = existing.pairing_id
        other = await store.get_pairing_by_origin(patron, origin)
        if other is not None and other.pairing_id != existing.pairing_id:
            raise PaymentError("this origin MCP already has a pairing")

    sats, hourly, pause = validate_policy_values(sats, hourly, pause)
    wait = validate_approval_wait_seconds(wait)
    stored = await store.upsert_pairing(
        Pairing(
            pairing_id=new_id,
            patron_npub=patron,
            origin_mcp=origin,
            nwc_entry_id=entry_id,
            max_sats_per_request=sats,
            max_requests_per_hour=hourly,
            paused=pause,
            created_at=created,
            updated_at=clock,
            approval_wait_seconds=wait,
        )
    )
    return {"success": True, **(await _decorate(store, stored))}


async def remove_pairing(
    store: PaymentStore,
    *,
    npub: str,
    pairing_id: str,
) -> dict[str, Any]:
    patron = require_npub(npub)
    if not pairing_id or not isinstance(pairing_id, str):
        raise PaymentError("pairing_id is required")
    existing = await store.get_pairing(patron, pairing_id.strip())
    if existing is None:
        raise PaymentError("unknown pairing_id")
    await store.delete_pairing(patron, existing.pairing_id)
    return {"success": True, "pairing_id": existing.pairing_id, "removed": True}


async def set_pairing_policy(
    store: PaymentStore,
    *,
    npub: str,
    pairing_id: str,
    max_sats_per_request: int,
    max_requests_per_hour: int,
    paused: bool,
    approval_wait_seconds: int | None = None,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    existing = await store.get_pairing(patron, pairing_id.strip() if pairing_id else "")
    if existing is None:
        raise PaymentError("unknown pairing_id")
    return await save_pairing(
        store,
        npub=patron,
        origin_mcp=existing.origin_mcp,
        nwc_entry_id=existing.nwc_entry_id,
        max_sats_per_request=max_sats_per_request,
        max_requests_per_hour=max_requests_per_hour,
        paused=paused,
        approval_wait_seconds=approval_wait_seconds,
        pairing_id=existing.pairing_id,
        now=now,
    )
