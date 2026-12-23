"""Last-used timestamps and receipt filters stay backwards compatible."""

from __future__ import annotations

import pytest

from agentic_pay_mcp import nwc, pairings, server, service
from agentic_pay_mcp.errors import PaymentError
from tests.bolt11_fixtures import mint_invoice

ENTRY_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


async def test_pairing_and_nwc_rows_include_last_used(store, courier, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(
        store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}], now=10,
    )
    listed = await nwc.list_nwc_entries(store, npub=npub)
    assert listed["rows"][0]["last_used"] is None
    await pairings.save_pairing(
        store, npub=npub, origin_mcp="schwab-mcp", nwc_entry_id=ENTRY_A, now=20,
    )
    unused = await pairings.list_pairings(store, npub=npub)
    assert unused["rows"][0]["last_used"] is None
    minted = mint_invoice(amount_sats=7)
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, origin_mcp="schwab-mcp",
    )
    stored = await store.get_request(npub, opened["request_id"])
    assert stored is not None
    used = await pairings.list_pairings(store, npub=npub)
    assert used["rows"][0]["last_used"] == stored.created_at
    nwc_used = await nwc.list_nwc_entries(store, npub=npub)
    assert nwc_used["rows"][0]["last_used"] == stored.created_at


async def test_list_receipts_filters_by_origin_search_and_status(store, courier, patron):
    _key, npub = patron
    first = mint_invoice(amount_sats=11)
    second = mint_invoice(amount_sats=22)
    await service.request_payment(
        store, courier, npub=npub, bolt11=first.bolt11, origin_mcp="schwab-mcp", agent_note="coffee",
    )
    await service.request_payment(
        store, courier, npub=npub, bolt11=second.bolt11, origin_mcp="goodearth-mcp", agent_note="soil",
    )
    schwab = await service.list_receipts(store, npub=npub, origin_mcp="schwab-mcp")
    assert schwab["total"] == 1
    assert schwab["rows"][0]["origin_mcp"] == "schwab-mcp"
    searched = await service.list_receipts(store, npub=npub, search="soil")
    assert searched["total"] == 1
    pending = await service.list_receipts(store, npub=npub, status="pending", limit=1, offset=0)
    assert pending["total"] == 2
    assert len(pending["rows"]) == 1
    with pytest.raises(PaymentError, match="sort is not a known receipt column"):
        await service.list_receipts(store, npub=npub, sort="wallet")


async def test_policy_and_nwc_tool_wording_stays_backwards_compatible():
    tools = await server.mcp.list_tools()
    by_name = {tool.name: tool for tool in tools}
    assert "agentic_pay_list_nwc_entries" in by_name
    assert "nwc_entry_id" in (
        by_name["agentic_pay_save_pairing"].parameters
        if hasattr(by_name["agentic_pay_save_pairing"], "parameters")
        else by_name["agentic_pay_save_pairing"].inputSchema
    ).get("properties", {})
    policy = by_name["agentic_pay_get_policy"].description or ""
    assert "default policy" in policy
    assert "single-invoice cap" in policy
    status = by_name["agentic_pay_check_payment_status"].description or ""
    assert "Pricing Studio Watch app" in status
    assert "Pricing Studio on iPhone or iPad" in status
    listed = by_name["agentic_pay_list_nwc_entries"].description or ""
    assert "NWC connection" in listed
    instructions = server.mcp.instructions or ""
    assert "default policy caps" in instructions
    assert "patron-level caps" not in instructions
