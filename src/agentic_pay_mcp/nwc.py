"""Patron NWC connection IDs and names. Connection secrets are never stored."""

from __future__ import annotations

import re
import time
from typing import Any

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.store import NwcEntry, PaymentStore, require_npub

MAX_PAGE = 100
MAX_ENTRIES = 50
MAX_NAME = 80

_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_CONNECTION = re.compile(
    r"nostr\+?walletconnect://|secret=|nsec1[a-z0-9]+",
    re.IGNORECASE,
)


def _now(now: int | None) -> int:
    return int(time.time() if now is None else now)


def reject_connection_material(value: str, *, field: str) -> str:
    if not isinstance(value, str):
        raise PaymentError(f"{field} must be a string")
    if _CONNECTION.search(value):
        raise PaymentError(f"{field} must not contain an NWC connection secret")
    return value


def require_entry_id(entry_id: str) -> str:
    text = reject_connection_material(entry_id, field="entry_id").strip()
    if not _UUID.match(text):
        raise PaymentError("entry_id must be a UUID string")
    return text.lower()


def require_entry_name(name: str) -> str:
    text = reject_connection_material(name, field="name").strip()
    if not text:
        raise PaymentError("name is required")
    if len(text) > MAX_NAME:
        raise PaymentError(f"name must be at most {MAX_NAME} characters")
    return text


def parse_sync_entries(entries: Any) -> list[tuple[str, str]]:
    if not isinstance(entries, list):
        raise PaymentError("entries must be a list of id and name objects")
    if len(entries) > MAX_ENTRIES:
        raise PaymentError(f"entries must contain at most {MAX_ENTRIES} items")
    parsed: list[tuple[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(entries):
        if not isinstance(item, dict):
            raise PaymentError(f"entries[{index}] must be an object with id and name")
        extra = set(item) - {"id", "name"}
        if extra:
            raise PaymentError("entries may contain only id and name")
        entry_id = require_entry_id(str(item.get("id") or ""))
        name = require_entry_name(str(item.get("name") or ""))
        if entry_id in seen:
            raise PaymentError("entries must not repeat an id")
        seen.add(entry_id)
        parsed.append((entry_id, name))
    return parsed


def _page_bounds(limit: int, offset: int) -> tuple[int, int]:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise PaymentError("limit must be a positive integer")
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise PaymentError("offset must be a non-negative integer")
    return min(limit, MAX_PAGE), offset


async def sync_nwc_entries(
    store: PaymentStore,
    *,
    npub: str,
    entries: Any,
    limit: int = 20,
    offset: int = 0,
    removed_limit: int = 20,
    removed_offset: int = 0,
    now: int | None = None,
) -> dict[str, Any]:
    """Replace the patron's saved NWC set from a Pricing Studio upload.

    IDs removed on the Agentic Pay frontend stay removed while a later upload
    still includes them. A removal marker is cleared only when an upload omits
    that ID, which means Pricing Studio has applied the removal. After that, a
    later legitimate re-add of the same ID is accepted.
    """
    patron = require_npub(npub)
    clock = _now(now)
    parsed = parse_sync_entries(entries)
    uploaded_ids = {entry_id for entry_id, _name in parsed}
    removed = await store.list_nwc_removed(patron)
    for entry_id in removed:
        if entry_id not in uploaded_ids:
            await store.clear_nwc_removed(patron, entry_id)
    still_removed = set(await store.list_nwc_removed(patron))
    kept = [
        NwcEntry(patron_npub=patron, entry_id=entry_id, name=name, updated_at=clock)
        for entry_id, name in parsed
        if entry_id not in still_removed
    ]
    await store.replace_nwc_entries(patron, kept)
    return await list_nwc_entries(
        store,
        npub=patron,
        limit=limit,
        offset=offset,
        removed_limit=removed_limit,
        removed_offset=removed_offset,
    )


async def list_nwc_entries(
    store: PaymentStore,
    *,
    npub: str,
    limit: int = 20,
    offset: int = 0,
    removed_limit: int = 20,
    removed_offset: int = 0,
) -> dict[str, Any]:
    patron = require_npub(npub)
    limit, offset = _page_bounds(limit, offset)
    removed_limit, removed_offset = _page_bounds(removed_limit, removed_offset)
    total, rows = await store.list_nwc_entries(patron, limit=limit, offset=offset)
    removed = await store.list_nwc_removed(patron)
    removed_page = removed[removed_offset : removed_offset + removed_limit]
    last_used = await _nwc_last_used(store, patron)
    decorated = []
    for row in rows:
        item = row.to_dict()
        item["last_used"] = last_used.get(row.entry_id)
        decorated.append(item)
    return {
        "success": True,
        "total": total,
        "limit": limit,
        "offset": offset,
        "rows": decorated,
        "removed_ids": removed_page,
        "removed_total": len(removed),
        "removed_limit": removed_limit,
        "removed_offset": removed_offset,
    }


async def _nwc_last_used(store: PaymentStore, patron: str) -> dict[str, int]:
    """Latest payment-request time for each NWC connection, via its pairings."""
    used_by_origin = await store.last_used_by_origin(patron)
    last_used: dict[str, int] = {}
    offset = 0
    while True:
        _total, pairings = await store.list_pairings(patron, limit=MAX_PAGE, offset=offset)
        if not pairings:
            break
        for pairing in pairings:
            stamp = used_by_origin.get(pairing.origin_mcp)
            if stamp is None:
                continue
            previous = last_used.get(pairing.nwc_entry_id, 0)
            if stamp > previous:
                last_used[pairing.nwc_entry_id] = stamp
        offset += len(pairings)
        if len(pairings) < MAX_PAGE:
            break
    return last_used


async def rename_nwc_entry(
    store: PaymentStore,
    *,
    npub: str,
    entry_id: str,
    name: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    wanted = require_entry_id(entry_id)
    new_name = require_entry_name(name)
    existing = await store.get_nwc_entry(patron, wanted)
    if existing is None:
        raise PaymentError("unknown NWC connection")
    stored = await store.upsert_nwc_entry(
        NwcEntry(patron_npub=patron, entry_id=wanted, name=new_name, updated_at=clock)
    )
    return {"success": True, **stored.to_dict()}


async def remove_nwc_entry(
    store: PaymentStore,
    *,
    npub: str,
    entry_id: str,
    now: int | None = None,
) -> dict[str, Any]:
    patron = require_npub(npub)
    clock = _now(now)
    wanted = require_entry_id(entry_id)
    existing = await store.get_nwc_entry(patron, wanted)
    removed = await store.list_nwc_removed(patron)
    if existing is None and wanted not in removed:
        raise PaymentError("unknown NWC connection")
    if existing is not None:
        await store.delete_nwc_entry(patron, wanted)
    await store.mark_nwc_removed(patron, wanted, removed_at=clock)
    return {
        "success": True,
        "id": wanted,
        "removed": True,
    }
