"""Lightning address (lud16) on saved NWC connections, for receiving Nostr zaps."""

from __future__ import annotations

import pytest

from agentic_pay_mcp import nwc, pairings
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.store import SqliteStore

ENTRY_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
ENTRY_B = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
NWC_WITH_LUD16 = "nostr+walletconnect://abc123?relay=wss://relay.example&secret=deadbeef&lud16=Wallet%40GetAlby.com"
NWC_WITHOUT_LUD16 = "nostr+walletconnect://abc123?relay=wss://relay.example&secret=deadbeef"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("lonnie@getalby.com", "lonnie@getalby.com"),
        ("  Lonnie@GetAlby.COM ", "lonnie@getalby.com"),
        ("lightning:me@coinos.io", "me@coinos.io"),
        ("a.b_c-d+e@sub.example.org", "a.b_c-d+e@sub.example.org"),
        (NWC_WITH_LUD16, "wallet@getalby.com"),
        (NWC_WITHOUT_LUD16, None),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_normalize_lud16(value, expected):
    assert nwc.normalize_lud16(value) == expected


@pytest.mark.parametrize("value", ["not-an-address", "a@b", "a@@b.com", "a b@c.com", "@c.com", 5])
def test_normalize_lud16_rejects_malformed(value):
    with pytest.raises(PaymentError, match="Lightning address"):
        nwc.normalize_lud16(value)


async def _rows(store, npub):
    listed = await nwc.list_nwc_entries(store, npub=npub)
    return {row["id"]: row for row in listed["rows"]}


async def test_sync_harvests_lud16_and_never_keeps_the_uri(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[
            {"id": ENTRY_A, "name": "Alby", "lud16": NWC_WITH_LUD16},
            {"id": ENTRY_B, "name": "Plain", "lud16": "me@coinos.io"},
        ],
    )
    rows = await _rows(store, npub)
    assert rows[ENTRY_A]["lud16"] == "wallet@getalby.com"
    assert rows[ENTRY_B]["lud16"] == "me@coinos.io"
    assert "deadbeef" not in repr(rows) and "walletconnect" not in repr(rows)


async def test_sync_without_lud16_keeps_the_stored_address(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(store, npub=npub, entries=[{"id": ENTRY_A, "name": "Alby"}])
    assert (await _rows(store, npub))[ENTRY_A]["lud16"] is None
    await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_A, lud16="me@coinos.io")
    # Pricing Studio today uploads only id and name: that must not wipe the address.
    await nwc.sync_nwc_entries(store, npub=npub, entries=[{"id": ENTRY_A, "name": "Alby renamed"}])
    rows = await _rows(store, npub)
    assert rows[ENTRY_A]["name"] == "Alby renamed"
    assert rows[ENTRY_A]["lud16"] == "me@coinos.io"
    # A malformed harvested value is ignored rather than failing the upload.
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "garbage"}],
    )
    assert (await _rows(store, npub))[ENTRY_A]["lud16"] == "me@coinos.io"


async def test_sync_with_a_new_lud16_updates_it(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "one@coinos.io"}],
    )
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "two@coinos.io"}],
    )
    assert (await _rows(store, npub))[ENTRY_A]["lud16"] == "two@coinos.io"


async def test_sync_still_refuses_secrets_and_unknown_keys(store, patron):
    _key, npub = patron
    with pytest.raises(PaymentError, match="connection secret"):
        await nwc.sync_nwc_entries(store, npub=npub, entries=[{"id": ENTRY_A, "name": NWC_WITH_LUD16}])
    with pytest.raises(PaymentError, match="only id, name, and lud16"):
        await nwc.sync_nwc_entries(
            store,
            npub=npub,
            entries=[{"id": ENTRY_A, "name": "Alby", "secret": "x"}],
        )


async def test_set_change_and_clear_lud16(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(store, npub=npub, entries=[{"id": ENTRY_A, "name": "Alby"}])
    saved = await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_A, lud16="Me@CoinOS.io", now=7)
    assert saved["success"] is True and saved["lud16"] == "me@coinos.io" and saved["name"] == "Alby"
    changed = await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_A, lud16=NWC_WITH_LUD16)
    assert changed["lud16"] == "wallet@getalby.com"
    cleared = await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_A, lud16="")
    assert cleared["lud16"] is None
    with pytest.raises(PaymentError, match="Lightning address"):
        await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_A, lud16="nope")
    with pytest.raises(PaymentError, match="unknown NWC connection"):
        await nwc.set_nwc_lud16(store, npub=npub, entry_id=ENTRY_B, lud16="me@coinos.io")


async def test_rename_keeps_lud16(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "me@coinos.io"}],
    )
    renamed = await nwc.rename_nwc_entry(store, npub=npub, entry_id=ENTRY_A, name="Renamed")
    assert renamed["lud16"] == "me@coinos.io"


async def test_pairings_report_the_paired_wallet_lud16(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "me@coinos.io"}],
    )
    await pairings.save_pairing(store, npub=npub, origin_mcp="excalibur-mcp", nwc_entry_id=ENTRY_A)
    listed = await pairings.list_pairings(store, npub=npub)
    assert listed["rows"][0]["lud16"] == "me@coinos.io"


async def test_lud16_is_isolated_per_patron(store):
    _a, npub_a = new_patron_pair()
    _b, npub_b = new_patron_pair()
    await nwc.sync_nwc_entries(store, npub=npub_a, entries=[{"id": ENTRY_A, "name": "A"}])
    await nwc.sync_nwc_entries(store, npub=npub_b, entries=[{"id": ENTRY_A, "name": "B"}])
    await nwc.set_nwc_lud16(store, npub=npub_a, entry_id=ENTRY_A, lud16="a@coinos.io")
    assert (await _rows(store, npub_b))[ENTRY_A]["lud16"] is None


def new_patron_pair():
    from tests.helpers import new_patron

    return new_patron()


async def test_sqlite_migrates_existing_nwc_table_and_round_trips_lud16(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE agentic_pay_nwc_entries (patron_npub TEXT NOT NULL, entry_id TEXT NOT NULL, "
        "name TEXT NOT NULL, updated_at INTEGER NOT NULL, PRIMARY KEY (patron_npub, entry_id))"
    )
    conn.commit()
    conn.close()
    store = SqliteStore(str(path))
    _key, npub = new_patron_pair()
    await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=[{"id": ENTRY_A, "name": "Alby", "lud16": "me@coinos.io"}],
    )
    assert (await _rows(store, npub))[ENTRY_A]["lud16"] == "me@coinos.io"
    renamed = await nwc.rename_nwc_entry(store, npub=npub, entry_id=ENTRY_A, name="Again")
    assert renamed["lud16"] == "me@coinos.io"
