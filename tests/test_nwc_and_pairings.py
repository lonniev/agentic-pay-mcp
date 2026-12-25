"""NWC entry sync, frontend removals, patron isolation, and per-pairing policy."""

from __future__ import annotations

import uuid

import pytest

from agentic_pay_mcp import nwc, pairings, service
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.store import SqliteStore
from tests.bolt11_fixtures import mint_invoice
from tests.helpers import new_patron

ENTRY_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ENTRY_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
NWC_URI = "nostr+walletconnect://abc123?relay=wss://relay.example&secret=deadbeef"


async def test_sync_replaces_the_saved_set(store, patron):
    _key, npub = patron
    first = await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Agent wallet"}, {"id": ENTRY_B, "name": "Spare"}],
        now=10,
    )
    assert first["total"] == 2
    second = await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_B, "name": "Spare renamed"}],
        now=20,
    )
    assert second["total"] == 1
    assert second["rows"][0]["id"] == ENTRY_B
    assert second["rows"][0]["name"] == "Spare renamed"
    listed = await nwc.list_nwc_entries(store, npub=npub)
    assert listed["total"] == 1
    assert listed["removed_ids"] == []


async def test_frontend_removal_stays_removed_until_upload_omits_the_id(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Agent wallet"}, {"id": ENTRY_B, "name": "Spare"}],
        now=10,
    )
    removed = await nwc.remove_nwc_entry(store, npub=npub, entry_id=ENTRY_A, now=11)
    assert removed["removed"] is True
    listed = await nwc.list_nwc_entries(store, npub=npub)
    assert listed["total"] == 1
    assert listed["rows"][0]["id"] == ENTRY_B
    assert listed["removed_ids"] == [ENTRY_A]

    resurrect = await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Agent wallet"}, {"id": ENTRY_B, "name": "Spare"}],
        now=12,
    )
    assert resurrect["total"] == 1
    assert resurrect["rows"][0]["id"] == ENTRY_B
    assert resurrect["removed_ids"] == [ENTRY_A]

    applied = await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_B, "name": "Spare"}],
        now=13,
    )
    assert applied["removed_ids"] == []
    restored = await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Agent wallet again"}, {"id": ENTRY_B, "name": "Spare"}],
        now=14,
    )
    assert restored["total"] == 2
    names = {row["id"]: row["name"] for row in restored["rows"]}
    assert names[ENTRY_A] == "Agent wallet again"


async def test_patron_isolation_for_nwc_and_pairings(store):
    _a, npub_a = new_patron()
    _b, npub_b = new_patron()
    await nwc.sync_nwc_entries(
        store, npub=npub_a, entries=[{"id": ENTRY_A, "name": "A wallet"}], now=1,
    )
    await nwc.sync_nwc_entries(
        store, npub=npub_b, entries=[{"id": ENTRY_B, "name": "B wallet"}], now=1,
    )
    listed_a = await nwc.list_nwc_entries(store, npub=npub_a)
    listed_b = await nwc.list_nwc_entries(store, npub=npub_b)
    assert [row["id"] for row in listed_a["rows"]] == [ENTRY_A]
    assert [row["id"] for row in listed_b["rows"]] == [ENTRY_B]
    with pytest.raises(PaymentError, match="unknown NWC connection"):
        await nwc.rename_nwc_entry(store, npub=npub_b, entry_id=ENTRY_A, name="stolen")
    with pytest.raises(PaymentError, match="unknown NWC connection"):
        await nwc.remove_nwc_entry(store, npub=npub_b, entry_id=ENTRY_A)

    saved = await pairings.save_pairing(
        store, npub=npub_a, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A, now=2,
    )
    other = await pairings.list_pairings(store, npub=npub_b)
    assert other["total"] == 0
    with pytest.raises(PaymentError, match="unknown pairing_id"):
        await pairings.remove_pairing(store, npub=npub_b, pairing_id=saved["pairing_id"])


async def test_connection_strings_are_rejected(store, patron):
    _key, npub = patron
    with pytest.raises(PaymentError, match="connection secret"):
        await nwc.sync_nwc_entries(
            store, npub=npub, entries=[{"id": ENTRY_A, "name": NWC_URI}],
        )
    with pytest.raises(PaymentError, match="connection secret"):
        await nwc.sync_nwc_entries(
            store, npub=npub, entries=[{"id": NWC_URI, "name": "Agent wallet"}],
        )
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    with pytest.raises(PaymentError, match="connection secret"):
        await nwc.rename_nwc_entry(store, npub=npub, entry_id=ENTRY_A, name=NWC_URI)
    with pytest.raises(PaymentError, match="only id, name, and lud16"):
        await nwc.sync_nwc_entries(
            store,
            npub=npub,
            entries=[{"id": ENTRY_A, "name": "Agent wallet", "uri": NWC_URI}],
        )


async def test_rename_keeps_the_id(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A.upper(), "name": "Old"}],
    )
    renamed = await nwc.rename_nwc_entry(
        store, npub=npub, entry_id=ENTRY_A, name="New name", now=5,
    )
    assert renamed["id"] == ENTRY_A
    assert renamed["name"] == "New name"


async def test_removed_ids_are_paginated(store, patron):
    _key, npub = patron
    entries = [{"id": str(uuid.uuid4()), "name": f"Wallet {i}"} for i in range(3)]
    await nwc.sync_nwc_entries(store, npub=npub, entries=entries)
    for item in entries:
        await nwc.remove_nwc_entry(store, npub=npub, entry_id=item["id"])
    first = await nwc.list_nwc_entries(store, npub=npub, removed_limit=2, removed_offset=0)
    assert first["removed_total"] == 3
    assert len(first["removed_ids"]) == 2
    second = await nwc.list_nwc_entries(store, npub=npub, removed_limit=2, removed_offset=2)
    assert len(second["removed_ids"]) == 1
    assert set(first["removed_ids"]).isdisjoint(second["removed_ids"])


async def test_sync_returns_a_paginated_list(store, patron):
    _key, npub = patron
    entries = [{"id": str(uuid.uuid4()), "name": f"Wallet {i}"} for i in range(5)]
    synced = await nwc.sync_nwc_entries(store, npub=npub, entries=entries, limit=2, offset=0)
    assert synced["total"] == 5
    assert synced["limit"] == 2
    assert len(synced["rows"]) == 2
    assert "removed_total" in synced


async def test_list_pairings_paginates(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    for i in range(5):
        await pairings.save_pairing(
            store, npub=npub, origin_mcp=f"mcp-{i}", nwc_entry_id=ENTRY_A, now=10 + i,
        )
    page = await pairings.list_pairings(store, npub=npub, limit=2, offset=0)
    assert page["total"] == 5
    assert page["limit"] == 2
    assert page["offset"] == 0
    assert len(page["rows"]) == 2
    page2 = await pairings.list_pairings(store, npub=npub, limit=2, offset=2)
    assert len(page2["rows"]) == 2
    page3 = await pairings.list_pairings(store, npub=npub, limit=2, offset=4)
    assert len(page3["rows"]) == 1
    ids = [row["pairing_id"] for row in page["rows"] + page2["rows"] + page3["rows"]]
    assert len(set(ids)) == 5
    with pytest.raises(PaymentError, match="limit must be a positive integer"):
        await pairings.list_pairings(store, npub=npub, limit=0)
    with pytest.raises(PaymentError, match="offset must be a non-negative integer"):
        await pairings.list_pairings(store, npub=npub, offset=-1)


async def test_list_nwc_entries_paginates(store, patron):
    _key, npub = patron
    entries = [{"id": str(uuid.uuid4()), "name": f"Wallet {i}"} for i in range(5)]
    await nwc.sync_nwc_entries(store, npub=npub, entries=entries)
    page = await nwc.list_nwc_entries(store, npub=npub, limit=2, offset=0)
    assert page["total"] == 5
    assert len(page["rows"]) == 2
    page2 = await nwc.list_nwc_entries(store, npub=npub, limit=2, offset=2)
    assert len(page2["rows"]) == 2


async def test_pairing_policy_applies_to_matching_origin(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=1000, max_requests_per_hour=10, paused=False,
    )
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    saved = await pairings.save_pairing(
        store,
        npub=npub,
        origin_mcp="schwab-mcp",
        nwc_entry_id=ENTRY_A,
        max_sats_per_request=20,
        max_requests_per_hour=1,
        paused=False,
    )
    assert saved["nwc_name"] == "Agent wallet"
    assert saved["nwc_available"] is True

    too_big = mint_invoice(amount_sats=21)
    with pytest.raises(PaymentError, match="exceeds"):
        await service.request_payment(
            store, courier, npub=npub, bolt11=too_big.bolt11, origin_mcp="schwab-mcp",
        )

    allowed = mint_invoice(amount_sats=15)
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=allowed.bolt11, origin_mcp="schwab-mcp",
    )
    assert opened["status"] == "pending"

    other_origin = mint_invoice(amount_sats=50)
    other = await service.request_payment(
        store, courier, npub=npub, bolt11=other_origin.bolt11, origin_mcp="goodearth-mcp",
    )
    assert other["status"] == "pending"

    second = mint_invoice(amount_sats=10)
    with pytest.raises(PaymentError, match="max_requests_per_hour"):
        await service.request_payment(
            store, courier, npub=npub, bolt11=second.bolt11, origin_mcp="schwab-mcp",
        )

    await pairings.set_pairing_policy(
        store,
        npub=npub,
        pairing_id=saved["pairing_id"],
        max_sats_per_request=20,
        max_requests_per_hour=1,
        paused=True,
    )
    paused_invoice = mint_invoice(amount_sats=5)
    with pytest.raises(PaymentError, match="paused"):
        await service.request_payment(
            store, courier, npub=npub, bolt11=paused_invoice.bolt11, origin_mcp="schwab-mcp",
        )


async def test_unpaired_request_keeps_patron_policy(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=20, max_requests_per_hour=10, paused=False,
    )
    minted = mint_invoice(amount_sats=21)
    with pytest.raises(PaymentError, match="exceeds"):
        await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)


async def test_removed_nwc_marks_pairing_unavailable(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    saved = await pairings.save_pairing(
        store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A,
    )
    await nwc.remove_nwc_entry(store, npub=npub, entry_id=ENTRY_A)
    listed = await pairings.list_pairings(store, npub=npub)
    assert listed["rows"][0]["pairing_id"] == saved["pairing_id"]
    assert listed["rows"][0]["nwc_available"] is False
    assert listed["rows"][0]["nwc_entry_id"] == ENTRY_A


async def test_new_pairing_copies_patron_policy(store, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=77, max_requests_per_hour=4, paused=True,
    )
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}],
    )
    saved = await pairings.save_pairing(
        store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A,
    )
    assert saved["max_sats_per_request"] == 77
    assert saved["max_requests_per_hour"] == 4
    assert saved["paused"] is True
    assert saved["approval_wait_seconds"] == 120


async def test_sqlite_nwc_tables_have_no_wallet_secret_columns():
    store = SqliteStore(":memory:")
    await store.ensure_schema()
    for table in (
        "agentic_pay_nwc_entries",
        "agentic_pay_nwc_removed",
        "agentic_pay_pairings",
    ):
        rows = store._execute(f"PRAGMA table_info({table})")
        names = {row["name"] for row in rows}
        forbidden = {"nwc", "nwc_uri", "wallet_secret", "nsec", "private_key", "macaroon", "uri"}
        assert names.isdisjoint(forbidden)
