"""Persistence for payment requests, receipts, patron policy, NWC names, and pairings.

Unique ``(patron_npub, payment_hash)``, and no wallet-secret columns.
Production uses the operator runtime vault from Authority bootstrap.
Local development and tests use SQLite or the in-memory store.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import Any, Protocol

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.policy import PatronPolicy, default_policy

DEFAULT_APPROVAL_WAIT_SECONDS = 120

REQUESTS = "agentic_pay_requests"
RECEIPTS = "agentic_pay_receipts"
POLICIES = "agentic_pay_policies"
NWC_ENTRIES = "agentic_pay_nwc_entries"
NWC_REMOVED = "agentic_pay_nwc_removed"
PAIRINGS = "agentic_pay_pairings"

REQUEST_COLUMNS = (
    "request_id, patron_npub, payment_hash, bolt11, amount_sats, description, "
    "payee_pubkey, expires_at, origin_mcp, agent_note, status, dry_run, "
    "created_at, updated_at, error"
)
RECEIPT_COLUMNS = (
    "receipt_id, request_id, patron_npub, payment_hash, amount_sats, preimage, "
    "paid_at, description, origin_mcp, bolt11"
)
PAIRING_COLUMNS = (
    "pairing_id, patron_npub, origin_mcp, nwc_entry_id, max_sats_per_request, "
    "max_requests_per_hour, paused, approval_wait_seconds, created_at, updated_at"
)


@dataclass(slots=True)
class PaymentRequest:
    request_id: str
    patron_npub: str
    payment_hash: str
    bolt11: str
    amount_sats: int
    description: str
    payee_pubkey: str
    expires_at: int
    origin_mcp: str
    agent_note: str
    status: str
    dry_run: bool
    created_at: int
    updated_at: int
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "patron_npub": self.patron_npub,
            "payment_hash": self.payment_hash,
            "bolt11": self.bolt11,
            "amount_sats": self.amount_sats,
            "description": self.description,
            "payee_pubkey": self.payee_pubkey,
            "expires_at": self.expires_at,
            "origin_mcp": self.origin_mcp,
            "agent_note": self.agent_note,
            "status": self.status,
            "dry_run": self.dry_run,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "error": self.error,
        }


@dataclass(slots=True)
class PaymentReceipt:
    receipt_id: str
    request_id: str
    patron_npub: str
    payment_hash: str
    amount_sats: int
    preimage: str
    paid_at: int
    description: str
    origin_mcp: str
    bolt11: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "request_id": self.request_id,
            "patron_npub": self.patron_npub,
            "payment_hash": self.payment_hash,
            "amount_sats": self.amount_sats,
            "preimage": self.preimage,
            "paid_at": self.paid_at,
            "description": self.description,
            "origin_mcp": self.origin_mcp,
            "bolt11": self.bolt11,
            "status": "paid",
        }


@dataclass(slots=True)
class NwcEntry:
    patron_npub: str
    entry_id: str
    name: str
    updated_at: int
    # The wallet's Lightning address (NIP-57 ``lud16``) for receiving zaps, or None.
    lud16: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.entry_id,
            "name": self.name,
            "updated_at": self.updated_at,
            "lud16": self.lud16,
        }


@dataclass(slots=True)
class Pairing:
    pairing_id: str
    patron_npub: str
    origin_mcp: str
    nwc_entry_id: str
    max_sats_per_request: int
    max_requests_per_hour: int
    paused: bool
    created_at: int
    updated_at: int
    approval_wait_seconds: int = DEFAULT_APPROVAL_WAIT_SECONDS

    def to_dict(self) -> dict[str, Any]:
        return {
            "pairing_id": self.pairing_id,
            "patron_npub": self.patron_npub,
            "origin_mcp": self.origin_mcp,
            "nwc_entry_id": self.nwc_entry_id,
            "max_sats_per_request": self.max_sats_per_request,
            "max_requests_per_hour": self.max_requests_per_hour,
            "paused": self.paused,
            "approval_wait_seconds": self.approval_wait_seconds,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class PaymentStore(Protocol):
    async def ensure_schema(self) -> None: ...
    async def get_request(self, patron_npub: str, request_id: str) -> PaymentRequest | None: ...
    async def get_request_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentRequest | None: ...
    async def insert_request(self, row: PaymentRequest) -> PaymentRequest: ...
    async def update_request(self, row: PaymentRequest) -> None: ...
    async def count_requests_since(
        self, patron_npub: str, since: int, *, origin_mcp: str | None = None
    ) -> int: ...
    async def list_pending(self, patron_npub: str, *, now: int) -> list[PaymentRequest]: ...
    async def list_history(
        self,
        patron_npub: str,
        *,
        limit: int,
        offset: int,
        status: str | None,
        origin_mcp: str | None = None,
        search: str | None = None,
        created_from: int | None = None,
        created_to: int | None = None,
        sort: str | None = None,
        direction: str | None = None,
    ) -> tuple[int, list[dict[str, Any]]]: ...
    async def last_used_by_origin(self, patron_npub: str) -> dict[str, int]: ...
    async def get_receipt_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentReceipt | None: ...
    async def insert_receipt(self, row: PaymentReceipt) -> PaymentReceipt: ...
    async def get_policy(self, patron_npub: str) -> PatronPolicy | None: ...
    async def upsert_policy(self, policy: PatronPolicy) -> PatronPolicy: ...
    async def expire_due(self, patron_npub: str, *, now: int) -> None: ...
    async def get_nwc_entry(self, patron_npub: str, entry_id: str) -> NwcEntry | None: ...
    async def upsert_nwc_entry(self, row: NwcEntry) -> NwcEntry: ...
    async def delete_nwc_entry(self, patron_npub: str, entry_id: str) -> None: ...
    async def replace_nwc_entries(self, patron_npub: str, rows: list[NwcEntry]) -> None: ...
    async def list_nwc_entries(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[NwcEntry]]: ...
    async def list_nwc_removed(self, patron_npub: str) -> list[str]: ...
    async def mark_nwc_removed(self, patron_npub: str, entry_id: str, *, removed_at: int) -> None: ...
    async def clear_nwc_removed(self, patron_npub: str, entry_id: str) -> None: ...
    async def get_pairing(self, patron_npub: str, pairing_id: str) -> Pairing | None: ...
    async def get_pairing_by_origin(self, patron_npub: str, origin_mcp: str) -> Pairing | None: ...
    async def upsert_pairing(self, row: Pairing) -> Pairing: ...
    async def delete_pairing(self, patron_npub: str, pairing_id: str) -> None: ...
    async def list_pairings(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[Pairing]]: ...


_DDL = [
    f"""CREATE TABLE IF NOT EXISTS {REQUESTS} (
        request_id TEXT PRIMARY KEY,
        patron_npub TEXT NOT NULL,
        payment_hash TEXT NOT NULL,
        bolt11 TEXT NOT NULL,
        amount_sats INTEGER NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        payee_pubkey TEXT NOT NULL DEFAULT '',
        expires_at INTEGER NOT NULL,
        origin_mcp TEXT NOT NULL DEFAULT '',
        agent_note TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL,
        dry_run INTEGER NOT NULL DEFAULT 0,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        error TEXT NOT NULL DEFAULT '',
        UNIQUE (patron_npub, payment_hash)
    )""",
    f"""CREATE TABLE IF NOT EXISTS {RECEIPTS} (
        receipt_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL,
        patron_npub TEXT NOT NULL,
        payment_hash TEXT NOT NULL,
        amount_sats INTEGER NOT NULL,
        preimage TEXT NOT NULL,
        paid_at INTEGER NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        origin_mcp TEXT NOT NULL DEFAULT '',
        bolt11 TEXT NOT NULL DEFAULT '',
        UNIQUE (patron_npub, payment_hash)
    )""",
    f"""CREATE TABLE IF NOT EXISTS {POLICIES} (
        patron_npub TEXT PRIMARY KEY,
        max_sats_per_request INTEGER NOT NULL,
        max_requests_per_hour INTEGER NOT NULL,
        paused INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL
    )""",
    f"""CREATE TABLE IF NOT EXISTS {NWC_ENTRIES} (
        patron_npub TEXT NOT NULL,
        entry_id TEXT NOT NULL,
        name TEXT NOT NULL,
        updated_at INTEGER NOT NULL,
        lud16 TEXT,
        PRIMARY KEY (patron_npub, entry_id)
    )""",
    f"""CREATE TABLE IF NOT EXISTS {NWC_REMOVED} (
        patron_npub TEXT NOT NULL,
        entry_id TEXT NOT NULL,
        removed_at INTEGER NOT NULL,
        PRIMARY KEY (patron_npub, entry_id)
    )""",
    f"""CREATE TABLE IF NOT EXISTS {PAIRINGS} (
        pairing_id TEXT PRIMARY KEY,
        patron_npub TEXT NOT NULL,
        origin_mcp TEXT NOT NULL,
        nwc_entry_id TEXT NOT NULL,
        max_sats_per_request INTEGER NOT NULL,
        max_requests_per_hour INTEGER NOT NULL,
        paused INTEGER NOT NULL DEFAULT 0,
        approval_wait_seconds INTEGER NOT NULL DEFAULT 120,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        UNIQUE (patron_npub, origin_mcp)
    )""",
]


HISTORY_SORT_COLUMNS = {
    "when": "created_at",
    "amount": "amount_sats",
    "status": "status",
    "origin": "origin_mcp",
    "description": "description",
}


def history_sort_sql(sort: str | None, direction: str | None) -> tuple[str, str]:
    column = HISTORY_SORT_COLUMNS.get((sort or "when").strip().lower(), "created_at")
    order = "ASC" if (direction or "desc").strip().lower() == "asc" else "DESC"
    return column, order


def history_matches_search(row: PaymentRequest, search: str) -> bool:
    needle = search.strip().lower()
    if not needle:
        return True
    haystack = " ".join(
        [
            row.description,
            row.origin_mcp,
            row.agent_note,
            row.status,
            row.request_id,
            str(row.amount_sats),
        ]
    ).lower()
    return needle in haystack


def _pairing_wait_seconds(row: dict[str, Any]) -> int:
    raw = row.get("approval_wait_seconds")
    if raw is None or raw == "":
        return DEFAULT_APPROVAL_WAIT_SECONDS
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_APPROVAL_WAIT_SECONDS
    return value if value > 0 else DEFAULT_APPROVAL_WAIT_SECONDS


def _row_to_request(row: dict[str, Any]) -> PaymentRequest:
    return PaymentRequest(
        request_id=str(row["request_id"]),
        patron_npub=str(row["patron_npub"]),
        payment_hash=str(row["payment_hash"]),
        bolt11=str(row["bolt11"]),
        amount_sats=int(row["amount_sats"]),
        description=str(row.get("description") or ""),
        payee_pubkey=str(row.get("payee_pubkey") or ""),
        expires_at=int(row["expires_at"]),
        origin_mcp=str(row.get("origin_mcp") or ""),
        agent_note=str(row.get("agent_note") or ""),
        status=str(row["status"]),
        dry_run=bool(int(row.get("dry_run") or 0)),
        created_at=int(row["created_at"]),
        updated_at=int(row["updated_at"]),
        error=str(row.get("error") or ""),
    )


def _row_to_receipt(row: dict[str, Any]) -> PaymentReceipt:
    return PaymentReceipt(
        receipt_id=str(row["receipt_id"]),
        request_id=str(row["request_id"]),
        patron_npub=str(row["patron_npub"]),
        payment_hash=str(row["payment_hash"]),
        amount_sats=int(row["amount_sats"]),
        preimage=str(row["preimage"]),
        paid_at=int(row["paid_at"]),
        description=str(row.get("description") or ""),
        origin_mcp=str(row.get("origin_mcp") or ""),
        bolt11=str(row.get("bolt11") or ""),
    )


def _row_to_policy(row: dict[str, Any]) -> PatronPolicy:
    return PatronPolicy(
        patron_npub=str(row["patron_npub"]),
        max_sats_per_request=int(row["max_sats_per_request"]),
        max_requests_per_hour=int(row["max_requests_per_hour"]),
        paused=bool(int(row.get("paused") or 0)),
        updated_at=int(row["updated_at"]),
    )


def _row_to_nwc(row: dict[str, Any]) -> NwcEntry:
    return NwcEntry(
        patron_npub=str(row["patron_npub"]),
        entry_id=str(row["entry_id"]),
        name=str(row["name"]),
        updated_at=int(row["updated_at"]),
        lud16=(str(row["lud16"]) if row.get("lud16") else None),
    )


def _row_to_pairing(row: dict[str, Any]) -> Pairing:
    return Pairing(
        pairing_id=str(row["pairing_id"]),
        patron_npub=str(row["patron_npub"]),
        origin_mcp=str(row["origin_mcp"]),
        nwc_entry_id=str(row["nwc_entry_id"]),
        max_sats_per_request=int(row["max_sats_per_request"]),
        max_requests_per_hour=int(row["max_requests_per_hour"]),
        paused=bool(int(row.get("paused") or 0)),
        created_at=int(row["created_at"]),
        updated_at=int(row["updated_at"]),
        approval_wait_seconds=_pairing_wait_seconds(row),
    )


class MemoryStore:
    """In-process store for tests. Unique hashes are enforced in insert."""

    def __init__(self) -> None:
        self.requests: dict[str, PaymentRequest] = {}
        self.receipts: dict[str, PaymentReceipt] = {}
        self.policies: dict[str, PatronPolicy] = {}
        self.nwc_entries: dict[tuple[str, str], NwcEntry] = {}
        self.nwc_removed: dict[tuple[str, str], int] = {}
        self.pairings: dict[str, Pairing] = {}
        self._hash_index: dict[tuple[str, str], str] = {}

    async def ensure_schema(self) -> None:
        return None

    async def get_request(self, patron_npub: str, request_id: str) -> PaymentRequest | None:
        row = self.requests.get(request_id)
        if row is None or row.patron_npub != patron_npub:
            return None
        return row

    async def get_request_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentRequest | None:
        request_id = self._hash_index.get((patron_npub, payment_hash))
        if not request_id:
            return None
        return self.requests.get(request_id)

    async def insert_request(self, row: PaymentRequest) -> PaymentRequest:
        key = (row.patron_npub, row.payment_hash)
        existing_id = self._hash_index.get(key)
        if existing_id:
            existing = self.requests[existing_id]
            return existing
        self.requests[row.request_id] = row
        if row.payment_hash:
            self._hash_index[key] = row.request_id
        return row

    async def update_request(self, row: PaymentRequest) -> None:
        self.requests[row.request_id] = row

    async def count_requests_since(
        self, patron_npub: str, since: int, *, origin_mcp: str | None = None
    ) -> int:
        return sum(
            1
            for row in self.requests.values()
            if row.patron_npub == patron_npub
            and not row.dry_run
            and row.created_at >= since
            and (origin_mcp is None or row.origin_mcp == origin_mcp)
        )

    async def expire_due(self, patron_npub: str, *, now: int) -> None:
        for row in self.requests.values():
            if row.patron_npub == patron_npub and row.status == "pending" and row.expires_at <= now:
                row.status = "expired"
                row.updated_at = now

    async def list_pending(self, patron_npub: str, *, now: int) -> list[PaymentRequest]:
        await self.expire_due(patron_npub, now=now)
        rows = [
            row
            for row in self.requests.values()
            if row.patron_npub == patron_npub and row.status == "pending" and not row.dry_run
        ]
        rows.sort(key=lambda r: r.created_at, reverse=True)
        return rows

    async def list_history(
        self,
        patron_npub: str,
        *,
        limit: int,
        offset: int,
        status: str | None,
        origin_mcp: str | None = None,
        search: str | None = None,
        created_from: int | None = None,
        created_to: int | None = None,
        sort: str | None = None,
        direction: str | None = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        await self.expire_due(patron_npub, now=int(time.time()))
        rows = [row for row in self.requests.values() if row.patron_npub == patron_npub and not row.dry_run]
        if status:
            rows = [row for row in rows if row.status == status]
        if origin_mcp:
            rows = [row for row in rows if row.origin_mcp == origin_mcp]
        if search:
            rows = [row for row in rows if history_matches_search(row, search)]
        if created_from is not None:
            rows = [row for row in rows if row.created_at >= created_from]
        if created_to is not None:
            rows = [row for row in rows if row.created_at <= created_to]
        column, order = history_sort_sql(sort, direction)
        reverse = order == "DESC"

        def sort_key(row: PaymentRequest) -> tuple[Any, str]:
            if column == "amount_sats":
                return (row.amount_sats, row.request_id)
            if column == "status":
                return (row.status, row.request_id)
            if column == "origin_mcp":
                return (row.origin_mcp, row.request_id)
            if column == "description":
                return (row.description, row.request_id)
            return (row.created_at, row.request_id)

        rows.sort(key=sort_key, reverse=reverse)
        total = len(rows)
        page = rows[offset : offset + limit]
        out: list[dict[str, Any]] = []
        for row in page:
            item = row.to_dict()
            receipt = await self.get_receipt_by_hash(patron_npub, row.payment_hash)
            if receipt is not None:
                item["preimage"] = receipt.preimage
                item["paid_at"] = receipt.paid_at
                item["receipt_id"] = receipt.receipt_id
            out.append(item)
        return total, out

    async def last_used_by_origin(self, patron_npub: str) -> dict[str, int]:
        used: dict[str, int] = {}
        for row in self.requests.values():
            if row.patron_npub != patron_npub or row.dry_run or not row.origin_mcp:
                continue
            previous = used.get(row.origin_mcp, 0)
            if row.created_at > previous:
                used[row.origin_mcp] = row.created_at
        return used

    async def get_receipt_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentReceipt | None:
        for row in self.receipts.values():
            if row.patron_npub == patron_npub and row.payment_hash == payment_hash:
                return row
        return None

    async def insert_receipt(self, row: PaymentReceipt) -> PaymentReceipt:
        existing = await self.get_receipt_by_hash(row.patron_npub, row.payment_hash)
        if existing is not None:
            return existing
        self.receipts[row.receipt_id] = row
        return row

    async def get_policy(self, patron_npub: str) -> PatronPolicy | None:
        return self.policies.get(patron_npub)

    async def upsert_policy(self, policy: PatronPolicy) -> PatronPolicy:
        self.policies[policy.patron_npub] = policy
        return policy

    async def get_nwc_entry(self, patron_npub: str, entry_id: str) -> NwcEntry | None:
        return self.nwc_entries.get((patron_npub, entry_id))

    async def upsert_nwc_entry(self, row: NwcEntry) -> NwcEntry:
        self.nwc_entries[(row.patron_npub, row.entry_id)] = row
        return row

    async def delete_nwc_entry(self, patron_npub: str, entry_id: str) -> None:
        self.nwc_entries.pop((patron_npub, entry_id), None)

    async def replace_nwc_entries(self, patron_npub: str, rows: list[NwcEntry]) -> None:
        for key in [key for key in self.nwc_entries if key[0] == patron_npub]:
            del self.nwc_entries[key]
        for row in rows:
            self.nwc_entries[(row.patron_npub, row.entry_id)] = row

    async def list_nwc_entries(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[NwcEntry]]:
        rows = [row for row in self.nwc_entries.values() if row.patron_npub == patron_npub]
        rows.sort(key=lambda r: (r.name.lower(), r.entry_id))
        return len(rows), rows[offset : offset + limit]

    async def list_nwc_removed(self, patron_npub: str) -> list[str]:
        ids = [entry_id for (npub, entry_id) in self.nwc_removed if npub == patron_npub]
        ids.sort()
        return ids

    async def mark_nwc_removed(self, patron_npub: str, entry_id: str, *, removed_at: int) -> None:
        self.nwc_removed[(patron_npub, entry_id)] = removed_at

    async def clear_nwc_removed(self, patron_npub: str, entry_id: str) -> None:
        self.nwc_removed.pop((patron_npub, entry_id), None)

    async def get_pairing(self, patron_npub: str, pairing_id: str) -> Pairing | None:
        row = self.pairings.get(pairing_id)
        if row is None or row.patron_npub != patron_npub:
            return None
        return row

    async def get_pairing_by_origin(self, patron_npub: str, origin_mcp: str) -> Pairing | None:
        for row in self.pairings.values():
            if row.patron_npub == patron_npub and row.origin_mcp == origin_mcp:
                return row
        return None

    async def upsert_pairing(self, row: Pairing) -> Pairing:
        self.pairings[row.pairing_id] = row
        return row

    async def delete_pairing(self, patron_npub: str, pairing_id: str) -> None:
        row = self.pairings.get(pairing_id)
        if row is not None and row.patron_npub == patron_npub:
            del self.pairings[pairing_id]

    async def list_pairings(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[Pairing]]:
        rows = [row for row in self.pairings.values() if row.patron_npub == patron_npub]
        rows.sort(key=lambda r: (r.origin_mcp.lower(), r.pairing_id))
        return len(rows), rows[offset : offset + limit]


class SqliteStore:
    """SQLite backend for local development and tests."""

    def __init__(self, path: str = ":memory:") -> None:
        self._path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._schema_done = False

    async def ensure_schema(self) -> None:
        if self._schema_done:
            return
        with self._lock:
            for stmt in _DDL:
                self._conn.execute(stmt)
            self._migrate_pairing_wait_sqlite()
            self._migrate_nwc_lud16_sqlite()
            self._conn.commit()
        self._schema_done = True

    def _migrate_pairing_wait_sqlite(self) -> None:
        rows = [dict(r) for r in self._conn.execute(f"PRAGMA table_info({PAIRINGS})").fetchall()]
        names = {str(row["name"]) for row in rows}
        if "approval_wait_seconds" not in names:
            self._conn.execute(
                f"ALTER TABLE {PAIRINGS} ADD COLUMN approval_wait_seconds "
                f"INTEGER NOT NULL DEFAULT {DEFAULT_APPROVAL_WAIT_SECONDS}"
            )

    def _migrate_nwc_lud16_sqlite(self) -> None:
        rows = [dict(r) for r in self._conn.execute(f"PRAGMA table_info({NWC_ENTRIES})").fetchall()]
        if "lud16" not in {str(row["name"]) for row in rows}:
            self._conn.execute(f"ALTER TABLE {NWC_ENTRIES} ADD COLUMN lud16 TEXT")

    def _execute(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, params)
            rows = [dict(r) for r in cur.fetchall()]
            self._conn.commit()
            return rows

    async def get_request(self, patron_npub: str, request_id: str) -> PaymentRequest | None:
        await self.ensure_schema()
        rows = self._execute(
            f"SELECT {REQUEST_COLUMNS} FROM {REQUESTS} WHERE patron_npub = ? AND request_id = ?",
            (patron_npub, request_id),
        )
        return _row_to_request(rows[0]) if rows else None

    async def get_request_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentRequest | None:
        await self.ensure_schema()
        rows = self._execute(
            f"SELECT {REQUEST_COLUMNS} FROM {REQUESTS} WHERE patron_npub = ? AND payment_hash = ?",
            (patron_npub, payment_hash),
        )
        return _row_to_request(rows[0]) if rows else None

    async def insert_request(self, row: PaymentRequest) -> PaymentRequest:
        await self.ensure_schema()
        try:
            self._execute(
                f"""INSERT INTO {REQUESTS} (
                    request_id, patron_npub, payment_hash, bolt11, amount_sats, description,
                    payee_pubkey, expires_at, origin_mcp, agent_note, status, dry_run,
                    created_at, updated_at, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row.request_id, row.patron_npub, row.payment_hash, row.bolt11, row.amount_sats,
                    row.description, row.payee_pubkey, row.expires_at, row.origin_mcp, row.agent_note,
                    row.status, int(row.dry_run), row.created_at, row.updated_at, row.error,
                ),
            )
        except sqlite3.IntegrityError:
            existing = await self.get_request_by_hash(row.patron_npub, row.payment_hash)
            if existing is not None:
                return existing
            raise
        return row

    async def update_request(self, row: PaymentRequest) -> None:
        await self.ensure_schema()
        self._execute(
            f"""UPDATE {REQUESTS} SET status = ?, updated_at = ?, error = ?
                WHERE request_id = ? AND patron_npub = ?""",
            (row.status, row.updated_at, row.error, row.request_id, row.patron_npub),
        )

    async def count_requests_since(
        self, patron_npub: str, since: int, *, origin_mcp: str | None = None
    ) -> int:
        await self.ensure_schema()
        if origin_mcp is None:
            rows = self._execute(
                f"""SELECT COUNT(*) AS n FROM {REQUESTS}
                    WHERE patron_npub = ? AND dry_run = 0 AND created_at >= ?""",
                (patron_npub, since),
            )
        else:
            rows = self._execute(
                f"""SELECT COUNT(*) AS n FROM {REQUESTS}
                    WHERE patron_npub = ? AND dry_run = 0 AND created_at >= ? AND origin_mcp = ?""",
                (patron_npub, since, origin_mcp),
            )
        return int(rows[0]["n"]) if rows else 0

    async def expire_due(self, patron_npub: str, *, now: int) -> None:
        await self.ensure_schema()
        self._execute(
            f"""UPDATE {REQUESTS} SET status = 'expired', updated_at = ?
                WHERE patron_npub = ? AND status = 'pending' AND expires_at <= ?""",
            (now, patron_npub, now),
        )

    async def list_pending(self, patron_npub: str, *, now: int) -> list[PaymentRequest]:
        await self.expire_due(patron_npub, now=now)
        rows = self._execute(
            f"""SELECT {REQUEST_COLUMNS} FROM {REQUESTS}
                WHERE patron_npub = ? AND status = 'pending' AND dry_run = 0
                ORDER BY created_at DESC""",
            (patron_npub,),
        )
        return [_row_to_request(r) for r in rows]

    async def list_history(
        self,
        patron_npub: str,
        *,
        limit: int,
        offset: int,
        status: str | None,
        origin_mcp: str | None = None,
        search: str | None = None,
        created_from: int | None = None,
        created_to: int | None = None,
        sort: str | None = None,
        direction: str | None = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        await self.expire_due(patron_npub, now=int(time.time()))
        params: list[Any] = [patron_npub]
        where = "patron_npub = ? AND dry_run = 0"
        if status:
            where += " AND status = ?"
            params.append(status)
        if origin_mcp:
            where += " AND origin_mcp = ?"
            params.append(origin_mcp)
        if search:
            like = f"%{search.strip()}%"
            where += (
                " AND (LOWER(description) LIKE LOWER(?) OR LOWER(origin_mcp) LIKE LOWER(?)"
                " OR LOWER(agent_note) LIKE LOWER(?) OR LOWER(status) LIKE LOWER(?)"
                " OR LOWER(request_id) LIKE LOWER(?) OR CAST(amount_sats AS TEXT) LIKE ?)"
            )
            params.extend([like, like, like, like, like, like])
        if created_from is not None:
            where += " AND created_at >= ?"
            params.append(created_from)
        if created_to is not None:
            where += " AND created_at <= ?"
            params.append(created_to)
        column, order = history_sort_sql(sort, direction)
        count_rows = self._execute(f"SELECT COUNT(*) AS n FROM {REQUESTS} WHERE {where}", tuple(params))
        total = int(count_rows[0]["n"]) if count_rows else 0
        page_params = [*params, limit, offset]
        rows = self._execute(
            f"""SELECT {REQUEST_COLUMNS} FROM {REQUESTS} WHERE {where}
                ORDER BY {column} {order}, request_id {order} LIMIT ? OFFSET ?""",
            tuple(page_params),
        )
        out: list[dict[str, Any]] = []
        for raw in rows:
            item = _row_to_request(raw).to_dict()
            receipt = await self.get_receipt_by_hash(patron_npub, item["payment_hash"])
            if receipt is not None:
                item["preimage"] = receipt.preimage
                item["paid_at"] = receipt.paid_at
                item["receipt_id"] = receipt.receipt_id
            out.append(item)
        return total, out

    async def last_used_by_origin(self, patron_npub: str) -> dict[str, int]:
        await self.ensure_schema()
        rows = self._execute(
            f"""SELECT origin_mcp, MAX(created_at) AS last_used FROM {REQUESTS}
                WHERE patron_npub = ? AND dry_run = 0 AND origin_mcp != ''
                GROUP BY origin_mcp""",
            (patron_npub,),
        )
        return {str(row["origin_mcp"]): int(row["last_used"]) for row in rows}

    async def get_receipt_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentReceipt | None:
        await self.ensure_schema()
        rows = self._execute(
            f"SELECT {RECEIPT_COLUMNS} FROM {RECEIPTS} WHERE patron_npub = ? AND payment_hash = ?",
            (patron_npub, payment_hash),
        )
        return _row_to_receipt(rows[0]) if rows else None

    async def insert_receipt(self, row: PaymentReceipt) -> PaymentReceipt:
        await self.ensure_schema()
        try:
            self._execute(
                f"""INSERT INTO {RECEIPTS} (
                    receipt_id, request_id, patron_npub, payment_hash, amount_sats, preimage,
                    paid_at, description, origin_mcp, bolt11
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row.receipt_id, row.request_id, row.patron_npub, row.payment_hash, row.amount_sats,
                    row.preimage, row.paid_at, row.description, row.origin_mcp, row.bolt11,
                ),
            )
        except sqlite3.IntegrityError:
            existing = await self.get_receipt_by_hash(row.patron_npub, row.payment_hash)
            if existing is not None:
                return existing
            raise
        return row

    async def get_policy(self, patron_npub: str) -> PatronPolicy | None:
        await self.ensure_schema()
        rows = self._execute(
            f"""SELECT patron_npub, max_sats_per_request, max_requests_per_hour, paused, updated_at
                FROM {POLICIES} WHERE patron_npub = ?""",
            (patron_npub,),
        )
        return _row_to_policy(rows[0]) if rows else None

    async def upsert_policy(self, policy: PatronPolicy) -> PatronPolicy:
        await self.ensure_schema()
        self._execute(
            f"""INSERT INTO {POLICIES} (
                    patron_npub, max_sats_per_request, max_requests_per_hour, paused, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (patron_npub) DO UPDATE SET
                    max_sats_per_request = excluded.max_sats_per_request,
                    max_requests_per_hour = excluded.max_requests_per_hour,
                    paused = excluded.paused,
                    updated_at = excluded.updated_at""",
            (
                policy.patron_npub, policy.max_sats_per_request, policy.max_requests_per_hour,
                int(policy.paused), policy.updated_at,
            ),
        )
        return policy

    async def get_nwc_entry(self, patron_npub: str, entry_id: str) -> NwcEntry | None:
        await self.ensure_schema()
        rows = self._execute(
            f"SELECT patron_npub, entry_id, name, updated_at, lud16 FROM {NWC_ENTRIES} WHERE patron_npub = ? AND entry_id = ?",
            (patron_npub, entry_id),
        )
        return _row_to_nwc(rows[0]) if rows else None

    async def upsert_nwc_entry(self, row: NwcEntry) -> NwcEntry:
        await self.ensure_schema()
        self._execute(
            f"""INSERT INTO {NWC_ENTRIES} (patron_npub, entry_id, name, updated_at, lud16)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (patron_npub, entry_id) DO UPDATE SET
                    name = excluded.name, updated_at = excluded.updated_at,
                    lud16 = excluded.lud16""",
            (row.patron_npub, row.entry_id, row.name, row.updated_at, row.lud16),
        )
        return row

    async def delete_nwc_entry(self, patron_npub: str, entry_id: str) -> None:
        await self.ensure_schema()
        self._execute(
            f"DELETE FROM {NWC_ENTRIES} WHERE patron_npub = ? AND entry_id = ?",
            (patron_npub, entry_id),
        )

    async def replace_nwc_entries(self, patron_npub: str, rows: list[NwcEntry]) -> None:
        await self.ensure_schema()
        self._execute(f"DELETE FROM {NWC_ENTRIES} WHERE patron_npub = ?", (patron_npub,))
        for row in rows:
            await self.upsert_nwc_entry(row)

    async def list_nwc_entries(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[NwcEntry]]:
        await self.ensure_schema()
        count_rows = self._execute(
            f"SELECT COUNT(*) AS n FROM {NWC_ENTRIES} WHERE patron_npub = ?",
            (patron_npub,),
        )
        total = int(count_rows[0]["n"]) if count_rows else 0
        rows = self._execute(
            f"""SELECT patron_npub, entry_id, name, updated_at, lud16 FROM {NWC_ENTRIES}
                WHERE patron_npub = ? ORDER BY name COLLATE NOCASE, entry_id LIMIT ? OFFSET ?""",
            (patron_npub, limit, offset),
        )
        return total, [_row_to_nwc(r) for r in rows]

    async def list_nwc_removed(self, patron_npub: str) -> list[str]:
        await self.ensure_schema()
        rows = self._execute(
            f"SELECT entry_id FROM {NWC_REMOVED} WHERE patron_npub = ? ORDER BY entry_id",
            (patron_npub,),
        )
        return [str(r["entry_id"]) for r in rows]

    async def mark_nwc_removed(self, patron_npub: str, entry_id: str, *, removed_at: int) -> None:
        await self.ensure_schema()
        self._execute(
            f"""INSERT INTO {NWC_REMOVED} (patron_npub, entry_id, removed_at)
                VALUES (?, ?, ?)
                ON CONFLICT (patron_npub, entry_id) DO UPDATE SET removed_at = excluded.removed_at""",
            (patron_npub, entry_id, removed_at),
        )

    async def clear_nwc_removed(self, patron_npub: str, entry_id: str) -> None:
        await self.ensure_schema()
        self._execute(
            f"DELETE FROM {NWC_REMOVED} WHERE patron_npub = ? AND entry_id = ?",
            (patron_npub, entry_id),
        )

    async def get_pairing(self, patron_npub: str, pairing_id: str) -> Pairing | None:
        await self.ensure_schema()
        rows = self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {PAIRINGS} WHERE patron_npub = ? AND pairing_id = ?""",
            (patron_npub, pairing_id),
        )
        return _row_to_pairing(rows[0]) if rows else None

    async def get_pairing_by_origin(self, patron_npub: str, origin_mcp: str) -> Pairing | None:
        await self.ensure_schema()
        rows = self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {PAIRINGS} WHERE patron_npub = ? AND origin_mcp = ?""",
            (patron_npub, origin_mcp),
        )
        return _row_to_pairing(rows[0]) if rows else None

    async def upsert_pairing(self, row: Pairing) -> Pairing:
        await self.ensure_schema()
        self._execute(
            f"""INSERT INTO {PAIRINGS} (
                    pairing_id, patron_npub, origin_mcp, nwc_entry_id, max_sats_per_request,
                    max_requests_per_hour, paused, approval_wait_seconds, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (pairing_id) DO UPDATE SET
                    origin_mcp = excluded.origin_mcp,
                    nwc_entry_id = excluded.nwc_entry_id,
                    max_sats_per_request = excluded.max_sats_per_request,
                    max_requests_per_hour = excluded.max_requests_per_hour,
                    paused = excluded.paused,
                    approval_wait_seconds = excluded.approval_wait_seconds,
                    updated_at = excluded.updated_at""",
            (
                row.pairing_id, row.patron_npub, row.origin_mcp, row.nwc_entry_id,
                row.max_sats_per_request, row.max_requests_per_hour, int(row.paused),
                row.approval_wait_seconds, row.created_at, row.updated_at,
            ),
        )
        return row

    async def delete_pairing(self, patron_npub: str, pairing_id: str) -> None:
        await self.ensure_schema()
        self._execute(
            f"DELETE FROM {PAIRINGS} WHERE patron_npub = ? AND pairing_id = ?",
            (patron_npub, pairing_id),
        )

    async def list_pairings(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[Pairing]]:
        await self.ensure_schema()
        count_rows = self._execute(
            f"SELECT COUNT(*) AS n FROM {PAIRINGS} WHERE patron_npub = ?",
            (patron_npub,),
        )
        total = int(count_rows[0]["n"]) if count_rows else 0
        rows = self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {PAIRINGS} WHERE patron_npub = ?
                ORDER BY origin_mcp COLLATE NOCASE, pairing_id LIMIT ? OFFSET ?""",
            (patron_npub, limit, offset),
        )
        return total, [_row_to_pairing(r) for r in rows]


class NeonStore:
    """Neon Postgres backend using the SDK vault's SQL-over-HTTP client."""

    def __init__(self, database_url: str = "", *, vault: Any | None = None) -> None:
        if vault is None:
            from tollbooth.vaults import NeonVault

            if not database_url:
                raise ValueError("NeonStore needs a database URL or an open vault")
            vault = NeonVault(database_url=database_url)
        self._vault = vault
        self._schema_done = False

    def _t(self, table: str) -> str:
        return self._vault._t(table)

    async def _execute(self, sql: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        result = await self._vault._execute(sql, params or [])
        return list(result.get("rows") or [])

    async def ensure_schema(self) -> None:
        if self._schema_done:
            return
        for stmt in _DDL:
            qualified = (
                stmt.replace(REQUESTS, self._t(REQUESTS))
                .replace(RECEIPTS, self._t(RECEIPTS))
                .replace(POLICIES, self._t(POLICIES))
                .replace(NWC_ENTRIES, self._t(NWC_ENTRIES))
                .replace(NWC_REMOVED, self._t(NWC_REMOVED))
                .replace(PAIRINGS, self._t(PAIRINGS))
            )
            await self._execute(qualified)
        await self._execute(
            f"ALTER TABLE {self._t(PAIRINGS)} ADD COLUMN IF NOT EXISTS "
            f"approval_wait_seconds INTEGER NOT NULL DEFAULT {DEFAULT_APPROVAL_WAIT_SECONDS}"
        )
        await self._execute(
            f"ALTER TABLE {self._t(NWC_ENTRIES)} ADD COLUMN IF NOT EXISTS lud16 TEXT"
        )
        self._schema_done = True

    async def get_request(self, patron_npub: str, request_id: str) -> PaymentRequest | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"SELECT {REQUEST_COLUMNS} FROM {self._t(REQUESTS)} WHERE patron_npub = $1 AND request_id = $2",
            [patron_npub, request_id],
        )
        return _row_to_request(rows[0]) if rows else None

    async def get_request_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentRequest | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"SELECT {REQUEST_COLUMNS} FROM {self._t(REQUESTS)} WHERE patron_npub = $1 AND payment_hash = $2",
            [patron_npub, payment_hash],
        )
        return _row_to_request(rows[0]) if rows else None

    async def insert_request(self, row: PaymentRequest) -> PaymentRequest:
        await self.ensure_schema()
        try:
            await self._execute(
                f"""INSERT INTO {self._t(REQUESTS)} (
                    request_id, patron_npub, payment_hash, bolt11, amount_sats, description,
                    payee_pubkey, expires_at, origin_mcp, agent_note, status, dry_run,
                    created_at, updated_at, error
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)""",
                [
                    row.request_id, row.patron_npub, row.payment_hash, row.bolt11, row.amount_sats,
                    row.description, row.payee_pubkey, row.expires_at, row.origin_mcp, row.agent_note,
                    row.status, int(row.dry_run), row.created_at, row.updated_at, row.error,
                ],
            )
        except Exception:
            existing = await self.get_request_by_hash(row.patron_npub, row.payment_hash)
            if existing is not None:
                return existing
            raise
        return row

    async def update_request(self, row: PaymentRequest) -> None:
        await self.ensure_schema()
        await self._execute(
            f"""UPDATE {self._t(REQUESTS)} SET status = $1, updated_at = $2, error = $3
                WHERE request_id = $4 AND patron_npub = $5""",
            [row.status, row.updated_at, row.error, row.request_id, row.patron_npub],
        )

    async def count_requests_since(
        self, patron_npub: str, since: int, *, origin_mcp: str | None = None
    ) -> int:
        await self.ensure_schema()
        if origin_mcp is None:
            rows = await self._execute(
                f"""SELECT COUNT(*) AS n FROM {self._t(REQUESTS)}
                    WHERE patron_npub = $1 AND dry_run = 0 AND created_at >= $2""",
                [patron_npub, since],
            )
        else:
            rows = await self._execute(
                f"""SELECT COUNT(*) AS n FROM {self._t(REQUESTS)}
                    WHERE patron_npub = $1 AND dry_run = 0 AND created_at >= $2 AND origin_mcp = $3""",
                [patron_npub, since, origin_mcp],
            )
        return int(rows[0]["n"]) if rows else 0

    async def expire_due(self, patron_npub: str, *, now: int) -> None:
        await self.ensure_schema()
        await self._execute(
            f"""UPDATE {self._t(REQUESTS)} SET status = 'expired', updated_at = $1
                WHERE patron_npub = $2 AND status = 'pending' AND expires_at <= $3""",
            [now, patron_npub, now],
        )

    async def list_pending(self, patron_npub: str, *, now: int) -> list[PaymentRequest]:
        await self.expire_due(patron_npub, now=now)
        rows = await self._execute(
            f"""SELECT {REQUEST_COLUMNS} FROM {self._t(REQUESTS)}
                WHERE patron_npub = $1 AND status = 'pending' AND dry_run = 0
                ORDER BY created_at DESC""",
            [patron_npub],
        )
        return [_row_to_request(r) for r in rows]

    async def list_history(
        self,
        patron_npub: str,
        *,
        limit: int,
        offset: int,
        status: str | None,
        origin_mcp: str | None = None,
        search: str | None = None,
        created_from: int | None = None,
        created_to: int | None = None,
        sort: str | None = None,
        direction: str | None = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        await self.expire_due(patron_npub, now=int(time.time()))
        table = self._t(REQUESTS)
        clauses = ["patron_npub = $1", "dry_run = 0"]
        params: list[Any] = [patron_npub]
        next_i = 2
        if status:
            clauses.append(f"status = ${next_i}")
            params.append(status)
            next_i += 1
        if origin_mcp:
            clauses.append(f"origin_mcp = ${next_i}")
            params.append(origin_mcp)
            next_i += 1
        if search:
            like = f"%{search.strip()}%"
            clauses.append(
                f"(description ILIKE ${next_i} OR origin_mcp ILIKE ${next_i} OR agent_note ILIKE ${next_i}"
                f" OR status ILIKE ${next_i} OR request_id ILIKE ${next_i}"
                f" OR CAST(amount_sats AS TEXT) ILIKE ${next_i})"
            )
            params.append(like)
            next_i += 1
        if created_from is not None:
            clauses.append(f"created_at >= ${next_i}")
            params.append(created_from)
            next_i += 1
        if created_to is not None:
            clauses.append(f"created_at <= ${next_i}")
            params.append(created_to)
            next_i += 1
        where = " AND ".join(clauses)
        column, order = history_sort_sql(sort, direction)
        count_rows = await self._execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE {where}",
            params,
        )
        rows = await self._execute(
            f"""SELECT {REQUEST_COLUMNS} FROM {table}
                WHERE {where}
                ORDER BY {column} {order}, request_id {order}
                LIMIT ${next_i} OFFSET ${next_i + 1}""",
            [*params, limit, offset],
        )
        total = int(count_rows[0]["n"]) if count_rows else 0
        out: list[dict[str, Any]] = []
        for raw in rows:
            item = _row_to_request(raw).to_dict()
            receipt = await self.get_receipt_by_hash(patron_npub, item["payment_hash"])
            if receipt is not None:
                item["preimage"] = receipt.preimage
                item["paid_at"] = receipt.paid_at
                item["receipt_id"] = receipt.receipt_id
            out.append(item)
        return total, out

    async def last_used_by_origin(self, patron_npub: str) -> dict[str, int]:
        await self.ensure_schema()
        rows = await self._execute(
            f"""SELECT origin_mcp, MAX(created_at) AS last_used FROM {self._t(REQUESTS)}
                WHERE patron_npub = $1 AND dry_run = 0 AND origin_mcp != ''
                GROUP BY origin_mcp""",
            [patron_npub],
        )
        return {str(row["origin_mcp"]): int(row["last_used"]) for row in rows}

    async def get_receipt_by_hash(self, patron_npub: str, payment_hash: str) -> PaymentReceipt | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"SELECT {RECEIPT_COLUMNS} FROM {self._t(RECEIPTS)} WHERE patron_npub = $1 AND payment_hash = $2",
            [patron_npub, payment_hash],
        )
        return _row_to_receipt(rows[0]) if rows else None

    async def insert_receipt(self, row: PaymentReceipt) -> PaymentReceipt:
        await self.ensure_schema()
        try:
            await self._execute(
                f"""INSERT INTO {self._t(RECEIPTS)} (
                    receipt_id, request_id, patron_npub, payment_hash, amount_sats, preimage,
                    paid_at, description, origin_mcp, bolt11
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)""",
                [
                    row.receipt_id, row.request_id, row.patron_npub, row.payment_hash, row.amount_sats,
                    row.preimage, row.paid_at, row.description, row.origin_mcp, row.bolt11,
                ],
            )
        except Exception:
            existing = await self.get_receipt_by_hash(row.patron_npub, row.payment_hash)
            if existing is not None:
                return existing
            raise
        return row

    async def get_policy(self, patron_npub: str) -> PatronPolicy | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"""SELECT patron_npub, max_sats_per_request, max_requests_per_hour, paused, updated_at
                FROM {self._t(POLICIES)} WHERE patron_npub = $1""",
            [patron_npub],
        )
        return _row_to_policy(rows[0]) if rows else None

    async def upsert_policy(self, policy: PatronPolicy) -> PatronPolicy:
        await self.ensure_schema()
        await self._execute(
            f"""INSERT INTO {self._t(POLICIES)} (
                    patron_npub, max_sats_per_request, max_requests_per_hour, paused, updated_at
                ) VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (patron_npub) DO UPDATE SET
                    max_sats_per_request = excluded.max_sats_per_request,
                    max_requests_per_hour = excluded.max_requests_per_hour,
                    paused = excluded.paused,
                    updated_at = excluded.updated_at""",
            [
                policy.patron_npub, policy.max_sats_per_request, policy.max_requests_per_hour,
                int(policy.paused), policy.updated_at,
            ],
        )
        return policy

    async def get_nwc_entry(self, patron_npub: str, entry_id: str) -> NwcEntry | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"""SELECT patron_npub, entry_id, name, updated_at, lud16 FROM {self._t(NWC_ENTRIES)}
                WHERE patron_npub = $1 AND entry_id = $2""",
            [patron_npub, entry_id],
        )
        return _row_to_nwc(rows[0]) if rows else None

    async def upsert_nwc_entry(self, row: NwcEntry) -> NwcEntry:
        await self.ensure_schema()
        await self._execute(
            f"""INSERT INTO {self._t(NWC_ENTRIES)} (patron_npub, entry_id, name, updated_at, lud16)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (patron_npub, entry_id) DO UPDATE SET
                    name = excluded.name, updated_at = excluded.updated_at,
                    lud16 = excluded.lud16""",
            [row.patron_npub, row.entry_id, row.name, row.updated_at, row.lud16],
        )
        return row

    async def delete_nwc_entry(self, patron_npub: str, entry_id: str) -> None:
        await self.ensure_schema()
        await self._execute(
            f"DELETE FROM {self._t(NWC_ENTRIES)} WHERE patron_npub = $1 AND entry_id = $2",
            [patron_npub, entry_id],
        )

    async def replace_nwc_entries(self, patron_npub: str, rows: list[NwcEntry]) -> None:
        await self.ensure_schema()
        await self._execute(
            f"DELETE FROM {self._t(NWC_ENTRIES)} WHERE patron_npub = $1",
            [patron_npub],
        )
        for row in rows:
            await self.upsert_nwc_entry(row)

    async def list_nwc_entries(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[NwcEntry]]:
        await self.ensure_schema()
        table = self._t(NWC_ENTRIES)
        count_rows = await self._execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE patron_npub = $1",
            [patron_npub],
        )
        total = int(count_rows[0]["n"]) if count_rows else 0
        rows = await self._execute(
            f"""SELECT patron_npub, entry_id, name, updated_at, lud16 FROM {table}
                WHERE patron_npub = $1 ORDER BY name, entry_id LIMIT $2 OFFSET $3""",
            [patron_npub, limit, offset],
        )
        return total, [_row_to_nwc(r) for r in rows]

    async def list_nwc_removed(self, patron_npub: str) -> list[str]:
        await self.ensure_schema()
        rows = await self._execute(
            f"SELECT entry_id FROM {self._t(NWC_REMOVED)} WHERE patron_npub = $1 ORDER BY entry_id",
            [patron_npub],
        )
        return [str(r["entry_id"]) for r in rows]

    async def mark_nwc_removed(self, patron_npub: str, entry_id: str, *, removed_at: int) -> None:
        await self.ensure_schema()
        await self._execute(
            f"""INSERT INTO {self._t(NWC_REMOVED)} (patron_npub, entry_id, removed_at)
                VALUES ($1, $2, $3)
                ON CONFLICT (patron_npub, entry_id) DO UPDATE SET removed_at = excluded.removed_at""",
            [patron_npub, entry_id, removed_at],
        )

    async def clear_nwc_removed(self, patron_npub: str, entry_id: str) -> None:
        await self.ensure_schema()
        await self._execute(
            f"DELETE FROM {self._t(NWC_REMOVED)} WHERE patron_npub = $1 AND entry_id = $2",
            [patron_npub, entry_id],
        )

    async def get_pairing(self, patron_npub: str, pairing_id: str) -> Pairing | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {self._t(PAIRINGS)} WHERE patron_npub = $1 AND pairing_id = $2""",
            [patron_npub, pairing_id],
        )
        return _row_to_pairing(rows[0]) if rows else None

    async def get_pairing_by_origin(self, patron_npub: str, origin_mcp: str) -> Pairing | None:
        await self.ensure_schema()
        rows = await self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {self._t(PAIRINGS)} WHERE patron_npub = $1 AND origin_mcp = $2""",
            [patron_npub, origin_mcp],
        )
        return _row_to_pairing(rows[0]) if rows else None

    async def upsert_pairing(self, row: Pairing) -> Pairing:
        await self.ensure_schema()
        await self._execute(
            f"""INSERT INTO {self._t(PAIRINGS)} (
                    pairing_id, patron_npub, origin_mcp, nwc_entry_id, max_sats_per_request,
                    max_requests_per_hour, paused, approval_wait_seconds, created_at, updated_at
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (pairing_id) DO UPDATE SET
                    origin_mcp = excluded.origin_mcp,
                    nwc_entry_id = excluded.nwc_entry_id,
                    max_sats_per_request = excluded.max_sats_per_request,
                    max_requests_per_hour = excluded.max_requests_per_hour,
                    paused = excluded.paused,
                    approval_wait_seconds = excluded.approval_wait_seconds,
                    updated_at = excluded.updated_at""",
            [
                row.pairing_id, row.patron_npub, row.origin_mcp, row.nwc_entry_id,
                row.max_sats_per_request, row.max_requests_per_hour, int(row.paused),
                row.approval_wait_seconds, row.created_at, row.updated_at,
            ],
        )
        return row

    async def delete_pairing(self, patron_npub: str, pairing_id: str) -> None:
        await self.ensure_schema()
        await self._execute(
            f"DELETE FROM {self._t(PAIRINGS)} WHERE patron_npub = $1 AND pairing_id = $2",
            [patron_npub, pairing_id],
        )

    async def list_pairings(
        self, patron_npub: str, *, limit: int, offset: int
    ) -> tuple[int, list[Pairing]]:
        await self.ensure_schema()
        table = self._t(PAIRINGS)
        count_rows = await self._execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE patron_npub = $1",
            [patron_npub],
        )
        total = int(count_rows[0]["n"]) if count_rows else 0
        rows = await self._execute(
            f"""SELECT {PAIRING_COLUMNS}
                FROM {table} WHERE patron_npub = $1
                ORDER BY origin_mcp, pairing_id LIMIT $2 OFFSET $3""",
            [patron_npub, limit, offset],
        )
        return total, [_row_to_pairing(r) for r in rows]


_store: PaymentStore | None = None


def reset_store() -> None:
    """Drop the cached store. Tests use this between cases."""
    global _store
    _store = None


def configure_store(store: PaymentStore) -> None:
    global _store
    _store = store


async def get_store(runtime: Any | None = None) -> PaymentStore:
    """Return the process store.

    Production operators receive their Neon URL from the Authority during
    bootstrap, not from ``DATABASE_URL``. When a runtime is given, domain
    tables live on that vault. Local development without a runtime still
    uses ``DATABASE_URL`` / ``NEON_DATABASE_URL``, otherwise SQLite.
    """
    global _store
    if _store is not None:
        await _store.ensure_schema()
        return _store

    if runtime is not None:
        vault = await runtime.vault()
        _store = NeonStore(vault=vault)
    else:
        url = os.environ.get("DATABASE_URL") or os.environ.get("NEON_DATABASE_URL") or ""
        if url:
            _store = NeonStore(url)
        else:
            path = os.environ.get("AGENTIC_PAY_SQLITE") or "agentic-pay.sqlite3"
            if path == "memory":
                path = ":memory:"
            _store = SqliteStore(path)
    await _store.ensure_schema()
    return _store


async def load_policy(store: PaymentStore, patron_npub: str, *, now: int) -> PatronPolicy:
    existing = await store.get_policy(patron_npub)
    if existing is not None:
        return existing
    policy = default_policy(patron_npub, now=now)
    await store.upsert_policy(policy)
    return policy


def require_npub(npub: str) -> str:
    if not isinstance(npub, str) or not npub.startswith("npub1"):
        raise PaymentError("npub is required")
    return npub
