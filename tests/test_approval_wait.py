"""Per-pairing approval wait, schema default, and hands-free status polling."""

from __future__ import annotations

import pytest

from agentic_pay_mcp import nwc, pairings, service
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.store import PAIRINGS, NeonStore, SqliteStore
from tests.bolt11_fixtures import mint_invoice
from tests.helpers import sign_response

ENTRY_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


class _FakeClock:
    def __init__(self, unix: int) -> None:
        self.t = 0.0
        self.unix0 = unix
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.t

    def now(self) -> int:
        return self.unix0 + int(self.t)

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


async def _pair(store, npub: str, *, wait: int | None = None) -> dict:
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    kwargs = {}
    if wait is not None:
        kwargs["approval_wait_seconds"] = wait
    return await pairings.save_pairing(
        store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A, **kwargs,
    )


async def test_new_pairing_defaults_approval_wait_to_120(store, patron):
    _key, npub = patron
    saved = await _pair(store, npub)
    assert saved["approval_wait_seconds"] == 120
    listed = await pairings.list_pairings(store, npub=npub)
    assert listed["rows"][0]["approval_wait_seconds"] == 120


async def test_custom_approval_wait_is_saved_and_listed(store, patron):
    _key, npub = patron
    saved = await _pair(store, npub, wait=180)
    assert saved["approval_wait_seconds"] == 180
    updated = await pairings.set_pairing_policy(
        store,
        npub=npub,
        pairing_id=saved["pairing_id"],
        max_sats_per_request=saved["max_sats_per_request"],
        max_requests_per_hour=saved["max_requests_per_hour"],
        paused=False,
        approval_wait_seconds=45,
    )
    assert updated["approval_wait_seconds"] == 45


async def test_approval_wait_rejects_out_of_range_and_non_integers(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    with pytest.raises(PaymentError, match="approval_wait_seconds"):
        await pairings.save_pairing(
            store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A,
            approval_wait_seconds=9,
        )
    with pytest.raises(PaymentError, match="approval_wait_seconds"):
        await pairings.save_pairing(
            store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A,
            approval_wait_seconds=601,
        )
    with pytest.raises(PaymentError, match="approval_wait_seconds"):
        await pairings.save_pairing(
            store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A,
            approval_wait_seconds=True,  # type: ignore[arg-type]
        )


async def test_request_payment_returns_pairing_wait_and_hands_free_guidance(store, courier, patron):
    _key, npub = patron
    await _pair(store, npub, wait=90)
    minted = mint_invoice()
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, origin_mcp="schwab-mcp",
    )
    assert opened["approval_wait_seconds"] == 90
    assert opened["remaining_wait_seconds"] == 90
    assert opened["wait_seconds_per_call"] == 25
    assert "Do not ask the user to reply or confirm in chat" in opened["next_action"]
    assert "agentic_pay_check_payment_status" in opened["next_action"]


async def test_unpaired_request_uses_default_approval_wait(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    assert opened["approval_wait_seconds"] == 120
    assert "Do not ask the user to reply or confirm in chat" in opened["next_action"]


async def test_wait_seconds_returns_as_soon_as_the_reply_arrives(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    clock = _FakeClock(int(minted.expires_at) - 3600)

    async def sleep_then_reply(seconds: float) -> None:
        await clock.sleep(seconds)
        courier.put_reply(
            npub,
            opened["request_id"],
            sign_response(
                key,
                request_id=opened["request_id"],
                decision="approved",
                payment_hash=minted.payment_hash,
                preimage=minted.preimage,
            ),
        )

    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=20,
        now=clock.now,
        sleep=sleep_then_reply,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "paid"
    assert status["preimage"] == minted.preimage
    assert status["remaining_wait_seconds"] == 0
    assert "preimage" in status["next_action"]
    assert clock.sleeps == [2.5]


async def test_wait_seconds_times_out_pending_and_reports_remaining(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    created = int(minted.expires_at) - 3600
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    clock = _FakeClock(created)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=6,
        now=clock.now,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "pending"
    assert status["remaining_wait_seconds"] == 114
    assert clock.t == 6
    assert "Do not ask the user to reply or confirm in chat" in status["next_action"]
    assert "wait_seconds=25" in status["next_action"]


async def test_wait_seconds_caps_each_call_at_25_and_asks_to_poll_again(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    created = int(minted.expires_at) - 3600
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    clock = _FakeClock(created)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=120,
        now=clock.now,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "pending"
    assert status["approval_wait_seconds"] == 120
    assert status["remaining_wait_seconds"] == 95
    assert status["wait_seconds_per_call"] == 25
    assert clock.t == 25
    assert "wait_seconds=25" in status["next_action"]
    assert "Do not ask the user to reply or confirm in chat" in status["next_action"]


async def test_zero_wait_seconds_returns_immediately_for_frontend_polls(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    created = int(minted.expires_at) - 3600
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    clock = _FakeClock(created)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=0,
        now=created,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "pending"
    assert clock.sleeps == []
    assert status["remaining_wait_seconds"] == 120


async def test_remaining_wait_counts_down_from_created_at_when_wait_seconds_is_zero(
    store, courier, patron,
):
    _key, npub = patron
    await _pair(store, npub, wait=90)
    minted = mint_invoice()
    created = int(minted.expires_at) - 3600
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, origin_mcp="schwab-mcp", now=created,
    )
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"], wait_seconds=0, now=created + 25,
    )
    assert status["status"] == "pending"
    assert status["approval_wait_seconds"] == 90
    assert status["remaining_wait_seconds"] == 65
    assert "wait_seconds=25" in status["next_action"]
    assert "Do not ask the user to reply or confirm in chat" in status["next_action"]


async def test_remaining_wait_counts_down_from_created_at_when_wait_seconds_is_positive(
    store, courier, patron,
):
    _key, npub = patron
    minted = mint_invoice()
    created = int(minted.expires_at) - 3600
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    clock = _FakeClock(created + 40)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=10,
        now=clock.now,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "pending"
    assert status["remaining_wait_seconds"] == 70
    assert clock.t == 10
    assert "wait_seconds=25" in status["next_action"]


async def test_remaining_wait_clamps_to_zero_after_approval_window_while_invoice_stays_pending(
    store, courier, patron,
):
    _key, npub = patron
    await _pair(store, npub, wait=30)
    minted = mint_invoice(expiry_seconds=900)
    created = int(minted.expires_at) - 900
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, origin_mcp="schwab-mcp", now=created,
    )
    clock = _FakeClock(created + 30)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=25,
        now=clock.now,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "pending"
    assert status["remaining_wait_seconds"] == 0
    assert clock.sleeps == []
    assert "approval_wait_seconds" in status["next_action"]
    assert "elapsed" in status["next_action"]
    assert "expires_at=" in status["next_action"]
    assert "Stop looping" in status["next_action"]
    assert "Do not ask the user to reply or confirm in chat" not in status["next_action"]

    later = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"], wait_seconds=0, now=created + 120,
    )
    assert later["status"] == "pending"
    assert later["remaining_wait_seconds"] == 0
    row = await store.get_request(npub, opened["request_id"])
    assert row is not None
    assert row.status == "pending"


async def test_remaining_wait_clamps_to_invoice_expiry_when_invoice_expires_sooner(
    store, courier, patron,
):
    _key, npub = patron
    minted = mint_invoice(expiry_seconds=40)
    created = int(minted.expires_at) - 40
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    assert opened["approval_wait_seconds"] == 120
    assert opened["remaining_wait_seconds"] == 40
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"], wait_seconds=0, now=created + 10,
    )
    assert status["status"] == "pending"
    assert status["remaining_wait_seconds"] == 30


async def test_late_approval_after_wait_window_is_collected_without_sleeping(
    store, courier, patron,
):
    key, npub = patron
    minted = mint_invoice(expiry_seconds=900)
    created = int(minted.expires_at) - 900
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            key,
            request_id=opened["request_id"],
            decision="approved",
            payment_hash=minted.payment_hash,
            preimage=minted.preimage,
        ),
    )
    clock = _FakeClock(created + 180)
    status = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=25,
        now=clock.now,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
    )
    assert status["status"] == "paid"
    assert status["preimage"] == minted.preimage
    assert clock.sleeps == []
    assert status["remaining_wait_seconds"] == 0


async def test_request_expires_only_when_invoice_expires_at_passes(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice(expiry_seconds=900)
    created = int(minted.expires_at) - 900
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=created,
    )
    still_pending = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=0,
        now=created + 120,
    )
    assert still_pending["status"] == "pending"
    assert still_pending["remaining_wait_seconds"] == 0

    expired = await service.check_payment_status(
        store,
        courier,
        npub=npub,
        request_id=opened["request_id"],
        wait_seconds=0,
        now=minted.expires_at,
    )
    assert expired["status"] == "expired"
    assert expired["remaining_wait_seconds"] == 0
    assert "expired" in expired["next_action"]


async def test_wait_seconds_rejects_invalid_values(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    with pytest.raises(PaymentError, match="wait_seconds"):
        await service.check_payment_status(
            store, courier, npub=npub, request_id=opened["request_id"], wait_seconds=-1,
        )
    with pytest.raises(PaymentError, match="wait_seconds"):
        await service.check_payment_status(
            store, courier, npub=npub, request_id=opened["request_id"], wait_seconds=601,
        )


async def test_sqlite_schema_ensure_adds_approval_wait_default_120():
    store = SqliteStore(":memory:")
    store._conn.execute(
        f"""CREATE TABLE {PAIRINGS} (
            pairing_id TEXT PRIMARY KEY,
            patron_npub TEXT NOT NULL,
            origin_mcp TEXT NOT NULL,
            nwc_entry_id TEXT NOT NULL,
            max_sats_per_request INTEGER NOT NULL,
            max_requests_per_hour INTEGER NOT NULL,
            paused INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL,
            UNIQUE (patron_npub, origin_mcp)
        )"""
    )
    store._conn.execute(
        f"""INSERT INTO {PAIRINGS} (
            pairing_id, patron_npub, origin_mcp, nwc_entry_id, max_sats_per_request,
            max_requests_per_hour, paused, created_at, updated_at
        ) VALUES ('p1', 'npub1old', 'schwab-mcp', '{ENTRY_A}', 100, 5, 0, 1, 1)"""
    )
    store._conn.commit()
    await store.ensure_schema()
    rows = store._execute(f"PRAGMA table_info({PAIRINGS})")
    names = {row["name"] for row in rows}
    assert "approval_wait_seconds" in names
    pairing = await store.get_pairing("npub1old", "p1")
    assert pairing is not None
    assert pairing.approval_wait_seconds == 120


async def test_neon_schema_ensure_adds_approval_wait_column():
    vault_statements: list[str] = []

    class Vault:
        def _t(self, table: str) -> str:
            return f"op_agentic.{table}"

        async def _execute(self, sql: str, params: list | None = None) -> dict:
            vault_statements.append(sql)
            return {"rows": []}

    store = NeonStore(vault=Vault())
    await store.ensure_schema()
    assert any(
        "ADD COLUMN IF NOT EXISTS approval_wait_seconds INTEGER NOT NULL DEFAULT 120" in sql
        for sql in vault_statements
    )


async def test_sqlite_fresh_pairings_table_includes_approval_wait():
    store = SqliteStore(":memory:")
    await store.ensure_schema()
    rows = store._execute(f"PRAGMA table_info({PAIRINGS})")
    names = {row["name"] for row in rows}
    assert "approval_wait_seconds" in names
