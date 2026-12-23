"""Resolve a pairing's Tollbooth DPYC MCP identity to the origin name agents send.

A pairing is stored under ``origin_mcp``, the same string a payment request
carries. Agents send the MCP service name (``goodearth-mcp``). A patron may
type that name, an operator npub, a NIP-05 address, a frontend URL, or an
add-connector MCP URL. This module turns those four public forms into the
service name, and still accepts a bare service name so existing pairings keep
matching.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
from typing import Any
from urllib.parse import urlparse

import httpx

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.protocol import clip_origin

ORACLE_MCP = "https://dpyc-oracle.fastmcp.app/mcp"
_TIMEOUT = 8.0
_NPUB = re.compile(r"^npub1[a-z0-9]{20,}$", re.IGNORECASE)
_NIP05 = re.compile(r"^([a-z0-9._-]+)@((?:[a-z0-9-]+\.)+[a-z]{2,})$", re.IGNORECASE)
_SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$", re.IGNORECASE)
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_MCP_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "Authorization": "Bearer anonymous",
}


def classify_origin_input(value: str) -> str:
    """Return npub, nip05, url, slug, or unknown."""
    text = value.strip()
    if _NPUB.match(text):
        return "npub"
    if _NIP05.match(text):
        return "nip05"
    if text.lower().startswith("https://") or text.lower().startswith("http://"):
        return "url"
    if _SLUG.match(text):
        return "slug"
    return "unknown"


def _fail(message: str) -> PaymentError:
    return PaymentError(message)


def _assert_public_https(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise _fail("URL must be https")
    host = parsed.hostname
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise _fail("URL host is not a public Tollbooth DPYC endpoint")
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise _fail("URL host could not be resolved") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _blocked_address(ip):
            raise _fail("URL host is not a public Tollbooth DPYC endpoint")
    return url


def _blocked_address(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Refuse loopback and RFC1918. Allow public hosts, including a sandbox DNS map."""
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return True
    if ip.version == 4:
        return (
            ip in ipaddress.ip_network("10.0.0.0/8")
            or ip in ipaddress.ip_network("172.16.0.0/12")
            or ip in ipaddress.ip_network("192.168.0.0/16")
        )
    return ip in ipaddress.ip_network("fc00::/7")


def _parse_rpc_body(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if not text:
        raise _fail("MCP endpoint returned an empty response")
    if text.startswith(("{", "[")):
        data = json.loads(text)
        if isinstance(data, dict):
            return data
        raise _fail("MCP endpoint returned a non-object response")
    for line in text.splitlines():
        if line.startswith("data:"):
            data = json.loads(line[5:].strip())
            if isinstance(data, dict):
                return data
    raise _fail("MCP endpoint returned an unreadable response")


def _tool_payload(rpc: dict[str, Any]) -> dict[str, Any]:
    if rpc.get("error"):
        raise _fail("MCP tool call failed")
    result = rpc.get("result") or {}
    if result.get("isError"):
        raise _fail("MCP tool call failed")
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        wrapped = structured.get("result")
        if isinstance(wrapped, dict) and not any(
            key in structured for key in ("services", "success", "service", "operator_npub", "names")
        ):
            return wrapped
        return structured
    content = result.get("content") or []
    if content and isinstance(content[0], dict) and isinstance(content[0].get("text"), str):
        text = content[0]["text"]
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}
        if isinstance(parsed, dict):
            return parsed
    if isinstance(result, dict) and "serverInfo" in result:
        return result
    raise _fail("MCP tool call returned no payload")


async def _rpc(
    client: httpx.AsyncClient,
    url: str,
    method: str,
    params: dict[str, Any] | None = None,
    *,
    rpc_id: int = 1,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": rpc_id, "method": method}
    if params is not None:
        payload["params"] = params
    try:
        response = await client.post(url, json=payload, headers=_MCP_HEADERS)
    except httpx.HTTPError as exc:
        raise _fail("MCP endpoint could not be reached") from exc
    if response.status_code >= 400:
        raise _fail("MCP endpoint refused the request")
    return _parse_rpc_body(response.text)


async def _initialize(client: httpx.AsyncClient, mcp_url: str) -> dict[str, Any]:
    rpc = await _rpc(
        client,
        mcp_url,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "agentic-pay-mcp", "version": "0.1.0"},
        },
    )
    result = rpc.get("result")
    if not isinstance(result, dict):
        raise _fail("MCP initialize did not return server information")
    return result


def _service_name(initialized: dict[str, Any]) -> str:
    info = initialized.get("serverInfo") or {}
    name = str(info.get("name") or "").strip()
    if not name:
        raise _fail("MCP initialize did not name the service")
    return clip_origin(name)


def _tool_prefix(initialized: dict[str, Any]) -> str:
    """Guess the Tollbooth tool prefix from initialize instructions or name."""
    instructions = str(initialized.get("instructions") or "")
    match = re.search(r"\b([a-z][a-z0-9_]*)_service_status\b", instructions)
    if match:
        return match.group(1)
    name = _service_name(initialized)
    if name.endswith("-mcp"):
        return name[: -len("-mcp")].replace("-", "_")
    return name.replace("-", "_")


async def _confirm_tollbooth(client: httpx.AsyncClient, mcp_url: str, initialized: dict[str, Any]) -> str:
    name = _service_name(initialized)
    prefix = _tool_prefix(initialized)
    try:
        rpc = await _rpc(
            client,
            mcp_url,
            "tools/call",
            {"name": f"{prefix}_service_status", "arguments": {}},
            rpc_id=2,
        )
        status = _tool_payload(rpc)
        service = str(status.get("service") or "").strip()
        if service:
            return clip_origin(service)
    except PaymentError:
        pass
    return name


def _mcp_candidates(url: str) -> list[str]:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    origin = f"{parsed.scheme}://{parsed.netloc}"
    candidates: list[str] = []
    if path.endswith("/mcp"):
        candidates.append(url.split("?", 1)[0].rstrip("/"))
    else:
        candidates.append(f"{origin}/mcp")
        if path:
            candidates.append(url.split("?", 1)[0].rstrip("/"))
    # Keep order, drop duplicates.
    seen: set[str] = set()
    ordered: list[str] = []
    for item in candidates:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


async def resolve_mcp_url(url: str, *, client: httpx.AsyncClient) -> str:
    last_error: PaymentError | None = None
    for candidate in _mcp_candidates(url):
        try:
            public = _assert_public_https(candidate)
            initialized = await _initialize(client, public)
            return await _confirm_tollbooth(client, public, initialized)
        except PaymentError as exc:
            last_error = exc
    raise last_error or _fail("Could not resolve that MCP URL")


def _hex_to_npub(hex_key: str) -> str:
    from pynostr.key import PublicKey

    return PublicKey.from_hex(hex_key).bech32()


def _normalize_npub(value: str) -> str:
    from tollbooth.npub import npub_to_hex

    text = value.strip()
    try:
        npub_to_hex(text)
    except ValueError as exc:
        raise _fail("npub is not valid") from exc
    return text


async def resolve_nip05(address: str, *, client: httpx.AsyncClient) -> str:
    match = _NIP05.match(address.strip())
    if not match:
        raise _fail("NIP-05 address is not valid")
    name, domain = match.group(1).lower(), match.group(2).lower()
    url = _assert_public_https(f"https://{domain}/.well-known/nostr.json?name={name}")
    try:
        response = await client.get(url, headers={"Accept": "application/json"})
    except httpx.HTTPError as exc:
        raise _fail("NIP-05 lookup could not reach the domain") from exc
    if response.status_code == 404:
        raise _fail("NIP-05 address was not found")
    if response.status_code >= 400:
        raise _fail("NIP-05 lookup failed")
    try:
        body = response.json()
    except json.JSONDecodeError as exc:
        raise _fail("NIP-05 lookup did not return nostr.json") from exc
    names = body.get("names") if isinstance(body, dict) else None
    if not isinstance(names, dict):
        raise _fail("NIP-05 lookup did not return nostr.json")
    key = names.get(name) or names.get(address.strip())
    if not isinstance(key, str) or not _HEX64.match(key.lower()):
        raise _fail("NIP-05 address was not found")
    return _hex_to_npub(key.lower())


async def resolve_npub(npub: str, *, client: httpx.AsyncClient) -> str:
    patron = _normalize_npub(npub)
    await _rpc(
        client,
        ORACLE_MCP,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "agentic-pay-mcp", "version": "0.1.0"},
        },
    )
    rpc = await _rpc(
        client,
        ORACLE_MCP,
        "tools/call",
        {"name": "lookup_member", "arguments": {"npub": patron}},
        rpc_id=2,
    )
    member = _tool_payload(rpc)
    role = member.get("role")
    if role and role != "operator":
        raise _fail("That npub is not a Tollbooth DPYC MCP operator")
    services = member.get("services") or []
    if not isinstance(services, list) or not services:
        raise _fail("Oracle has no MCP URL for that npub")
    for service in services:
        if not isinstance(service, dict):
            continue
        mcp_url = str(service.get("url") or "").strip()
        if mcp_url:
            return await resolve_mcp_url(mcp_url, client=client)
    raise _fail("Oracle has no MCP URL for that npub")


async def resolve_origin_mcp(
    origin_mcp: str,
    *,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Return the canonical origin_mcp stored on a pairing."""
    text = clip_origin(origin_mcp)
    if not text:
        raise _fail("origin_mcp is required")
    kind = classify_origin_input(text)
    if kind == "slug":
        return text
    if kind == "unknown":
        raise _fail("Enter an npub, a NIP-05 address, a frontend URL, or an MCP URL")

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=False)
    try:
        if kind == "url":
            return await resolve_mcp_url(text, client=http)
        if kind == "nip05":
            npub = await resolve_nip05(text, client=http)
            return await resolve_npub(npub, client=http)
        if kind == "npub":
            return await resolve_npub(text, client=http)
        raise _fail("Enter an npub, a NIP-05 address, a frontend URL, or an MCP URL")
    finally:
        if owns_client:
            await http.aclose()
