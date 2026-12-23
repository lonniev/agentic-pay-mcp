"""Resolve pairing origin inputs: npub, NIP-05, frontend URL, MCP URL, slug."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from agentic_pay_mcp import nwc
from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.origin import classify_origin_input, resolve_origin_mcp
from agentic_pay_mcp.pairings import save_pairing

ENTRY_A = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
NPUB = "npub14rkuqcl50cm7x507jhp3ryk7lghyucxwrjlrgaj6mlznhqh776hqws5gre"
HEX = "a8edc063f47e37e351fe95c31192defa2e4e60ce1cbe34765adfc53b82fef6ae"
FE = "https://goodearth.tollbooth-dpyc.com"
MCP = "https://goodearth-mcp.fastmcp.app/mcp"
ORACLE = "https://dpyc-oracle.fastmcp.app/mcp"


def _sse(payload: dict) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        text=f"event: message\ndata: {json.dumps(payload)}\n\n",
    )


def _init(name: str = "goodearth-mcp") -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "protocolVersion": "2025-03-26",
            "serverInfo": {"name": name, "websiteUrl": FE},
            "instructions": f"{name.replace('-mcp', '')}_service_status checks health.",
        },
    }


def _status(name: str = "goodearth-mcp") -> dict:
    body = {"success": True, "service": name, "slug": name.replace("-mcp", "")}
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {
            "content": [{"type": "text", "text": json.dumps(body)}],
            "structuredContent": body,
            "isError": False,
        },
    }


def _lookup() -> dict:
    body = {
        "npub": NPUB,
        "role": "operator",
        "services": [{"name": "GoodEarth MCP", "url": MCP}],
    }
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {
            "content": [{"type": "text", "text": json.dumps(body)}],
            "structuredContent": body,
            "isError": False,
        },
    }


def _lookup_wrapped() -> dict:
    payload = _lookup()
    body = json.loads(payload["result"]["content"][0]["text"])
    payload["result"]["structuredContent"] = {"result": body}
    return payload


def test_classify_the_four_public_forms_and_a_legacy_slug():
    assert classify_origin_input(NPUB) == "npub"
    assert classify_origin_input("goodearth@tollbooth-dpyc.org") == "nip05"
    assert classify_origin_input(FE) == "url"
    assert classify_origin_input(MCP) == "url"
    assert classify_origin_input("goodearth-mcp") == "slug"
    assert classify_origin_input("not a valid identity") == "unknown"


@pytest.mark.asyncio
async def test_legacy_service_name_is_kept():
    assert await resolve_origin_mcp("schwab-mcp") == "schwab-mcp"


@pytest.mark.asyncio
@respx.mock
async def test_frontend_url_resolves_to_the_mcp_service_name():
    respx.post(f"{FE}/mcp").mock(side_effect=[_sse(_init()), _sse(_status())])
    assert await resolve_origin_mcp(FE) == "goodearth-mcp"


@pytest.mark.asyncio
@respx.mock
async def test_mcp_url_resolves_to_the_mcp_service_name():
    respx.post(MCP).mock(side_effect=[_sse(_init()), _sse(_status())])
    assert await resolve_origin_mcp(MCP) == "goodearth-mcp"
    respx.post("https://agentic-pay-mcp.fastmcp.app/mcp").mock(
        side_effect=[_sse(_init("agentic-pay-mcp")), _sse(_status("agentic-pay-mcp"))]
    )
    assert await resolve_origin_mcp("https://agentic-pay-mcp.fastmcp.app/mcp") == "agentic-pay-mcp"


@pytest.mark.asyncio
@respx.mock
async def test_npub_resolves_through_the_oracle_and_the_mcp():
    respx.post(ORACLE).mock(side_effect=[_sse(_init("dpyc-oracle")), _sse(_lookup_wrapped())])
    respx.post(MCP).mock(side_effect=[_sse(_init()), _sse(_status())])
    assert await resolve_origin_mcp(NPUB) == "goodearth-mcp"


@pytest.mark.asyncio
@respx.mock
async def test_nip05_resolves_to_npub_then_to_the_mcp():
    respx.get(url__regex=r"https://tollbooth-dpyc\.org/\.well-known/nostr\.json.*").mock(
        return_value=httpx.Response(200, json={"names": {"goodearth": HEX}})
    )
    respx.post(ORACLE).mock(side_effect=[_sse(_init("dpyc-oracle")), _sse(_lookup_wrapped())])
    respx.post(MCP).mock(side_effect=[_sse(_init()), _sse(_status())])
    assert await resolve_origin_mcp("goodearth@tollbooth-dpyc.org") == "goodearth-mcp"


@pytest.mark.asyncio
async def test_unknown_input_is_refused():
    with pytest.raises(PaymentError, match="npub, a NIP-05"):
        await resolve_origin_mcp("not a valid identity")


@pytest.mark.asyncio
async def test_http_url_is_refused():
    with pytest.raises(PaymentError, match="https"):
        await resolve_origin_mcp("http://goodearth.tollbooth-dpyc.com")


@pytest.mark.asyncio
@respx.mock
async def test_failed_frontend_lookup_reports_a_clear_error():
    respx.post(f"{FE}/mcp").mock(return_value=httpx.Response(503, text="no"))
    with pytest.raises(PaymentError, match="MCP endpoint"):
        await resolve_origin_mcp(FE)


@pytest.mark.asyncio
@respx.mock
async def test_save_pairing_stores_the_resolved_service_name(store, patron):
    _key, npub = patron
    await nwc.sync_nwc_entries(store, npub=npub, entries=[{"id": ENTRY_A, "name": "Agent wallet"}])
    respx.post(f"{FE}/mcp").mock(side_effect=[_sse(_init()), _sse(_status())])
    saved = await save_pairing(store, npub=npub, origin_mcp=FE, nwc_entry_id=ENTRY_A)
    assert saved["origin_mcp"] == "goodearth-mcp"
