"""Policy caps, pause switch, unique hashes, and pagination."""

from __future__ import annotations

import time

import pytest

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.policy import enforce_spend_policy, validate_policy_values
from agentic_pay_mcp.store import NeonStore, PaymentRequest, SqliteStore, get_store, load_policy, reset_store
from tests.helpers import new_patron


def test_validate_policy_rejects_zero_and_negative():
    with pytest.raises(PaymentError, match="max_sats_per_request"):
        validate_policy_values(0, 10, False)
    with pytest.raises(PaymentError, match="max_requests_per_hour"):
        validate_policy_values(100, 0, False)
    with pytest.raises(PaymentError, match="paused"):
        validate_policy_values(100, 10, "yes")  # type: ignore[arg-type]


def test_pause_and_caps():
    _key, npub = new_patron()
    from agentic_pay_mcp.policy import default_policy

    policy = default_policy(npub, now=1)
    paused = type(policy)(
        patron_npub=npub,
        max_sats_per_request=100,
        max_requests_per_hour=2,
        paused=True,
        updated_at=1,
    )
    with pytest.raises(PaymentError, match="paused"):
        enforce_spend_policy(paused, amount_sats=1, requests_in_last_hour=0)

    capped = type(policy)(
        patron_npub=npub,
        max_sats_per_request=100,
        max_requests_per_hour=2,
        paused=False,
        updated_at=1,
    )
    with pytest.raises(PaymentError, match="exceeds"):
        enforce_spend_policy(capped, amount_sats=101, requests_in_last_hour=0)
    with pytest.raises(PaymentError, match="max_requests_per_hour"):
        enforce_spend_policy(capped, amount_sats=50, requests_in_last_hour=2)
    enforce_spend_policy(capped, amount_sats=50, requests_in_last_hour=1)


async def test_sqlite_unique_patron_payment_hash():
    store = SqliteStore(":memory:")
    await store.ensure_schema()
    _key, npub = new_patron()
    now = int(time.time())
    first = PaymentRequest(
        request_id="r1", patron_npub=npub, payment_hash="aa" * 32, bolt11="lnbc1",
        amount_sats=10, description="", payee_pubkey="", expires_at=now + 60,
        origin_mcp="", agent_note="", status="pending", dry_run=False,
        created_at=now, updated_at=now,
    )
    second = PaymentRequest(
        request_id="r2", patron_npub=npub, payment_hash="aa" * 32, bolt11="lnbc1",
        amount_sats=10, description="", payee_pubkey="", expires_at=now + 60,
        origin_mcp="", agent_note="", status="pending", dry_run=False,
        created_at=now, updated_at=now,
    )
    stored = await store.insert_request(first)
    again = await store.insert_request(second)
    assert stored.request_id == "r1"
    assert again.request_id == "r1"


async def test_sqlite_schema_has_no_wallet_secret_columns():
    store = SqliteStore(":memory:")
    await store.ensure_schema()
    for table in (
        "agentic_pay_requests",
        "agentic_pay_receipts",
        "agentic_pay_policies",
        "agentic_pay_nwc_entries",
        "agentic_pay_nwc_removed",
        "agentic_pay_pairings",
    ):
        rows = store._execute(f"PRAGMA table_info({table})")
        names = {row["name"] for row in rows}
        forbidden = {"nwc", "nwc_uri", "wallet_secret", "nsec", "private_key", "macaroon"}
        assert names.isdisjoint(forbidden)


async def test_sqlite_pagination_and_status_filter():
    store = SqliteStore(":memory:")
    await store.ensure_schema()
    _key, npub = new_patron()
    now = int(time.time())
    for i in range(5):
        await store.insert_request(PaymentRequest(
            request_id=f"r{i}", patron_npub=npub, payment_hash=f"{i:02x}" * 32,
            bolt11=f"lnbc{i}", amount_sats=10 + i, description="", payee_pubkey="",
            expires_at=now + 600, origin_mcp="", agent_note="",
            status="paid" if i % 2 == 0 else "pending", dry_run=False,
            created_at=now + i, updated_at=now + i,
        ))
    total, rows = await store.list_history(npub, limit=2, offset=0, status=None)
    assert total == 5
    assert len(rows) == 2
    total_paid, paid_rows = await store.list_history(npub, limit=10, offset=0, status="paid")
    assert total_paid == 3
    assert all(r["status"] == "paid" for r in paid_rows)
    total_page, page = await store.list_history(npub, limit=2, offset=2, status=None)
    assert total_page == 5
    assert len(page) == 2


async def test_default_policy_is_written_once():
    store = SqliteStore(":memory:")
    _key, npub = new_patron()
    first = await load_policy(store, npub, now=10)
    second = await load_policy(store, npub, now=20)
    assert first.max_sats_per_request == second.max_sats_per_request
    assert second.updated_at == 10


class _FakeVault:
    """Records schema SQL and answers later reads with no rows."""

    def __init__(self) -> None:
        self.statements: list[str] = []

    def _t(self, table: str) -> str:
        return f"op_agentic.{table}"

    async def _execute(self, sql: str, params: list | None = None) -> dict:
        self.statements.append(sql)
        return {"rows": []}


async def test_get_store_uses_the_runtime_vault_when_no_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    reset_store()
    vault = _FakeVault()

    class Runtime:
        async def vault(self):
            return vault

    store = await get_store(Runtime())
    assert isinstance(store, NeonStore)
    assert any("op_agentic.agentic_pay_requests" in sql for sql in vault.statements)
    assert any("op_agentic.agentic_pay_nwc_entries" in sql for sql in vault.statements)
    assert any("approval_wait_seconds" in sql for sql in vault.statements)
    reset_store()


async def test_neon_store_qualifies_tables_through_the_given_vault():
    vault = _FakeVault()
    store = NeonStore(vault=vault)
    await store.ensure_schema()
    rows = await store.list_pending("npub1test", now=1)
    assert rows == []
    assert any("op_agentic.agentic_pay_requests" in sql for sql in vault.statements)
