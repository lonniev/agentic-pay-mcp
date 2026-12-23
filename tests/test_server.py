"""Server wiring: slug prefix, tool catalog, and inspect smoke check."""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest

from agentic_pay_mcp import server

EXPECTED_DOMAIN_TOOLS = {
    "agentic_pay_request_payment",
    "agentic_pay_check_payment_status",
    "agentic_pay_list_receipts",
    "agentic_pay_list_pending_requests",
    "agentic_pay_submit_manual_preimage",
    "agentic_pay_cancel_request",
    "agentic_pay_get_policy",
    "agentic_pay_set_policy",
    "agentic_pay_test_watch_ping",
    "agentic_pay_sync_nwc_entries",
    "agentic_pay_list_nwc_entries",
    "agentic_pay_rename_nwc_entry",
    "agentic_pay_remove_nwc_entry",
    "agentic_pay_list_pairings",
    "agentic_pay_save_pairing",
    "agentic_pay_remove_pairing",
    "agentic_pay_set_pairing_policy",
}


async def test_domain_tools_carry_the_agentic_pay_prefix():
    tools = await server.mcp.list_tools()
    names = {t.name for t in tools}
    assert EXPECTED_DOMAIN_TOOLS <= names
    assert "agentic_pay_check_balance" in names
    assert "agentic_pay_request_npub_proof" in names


async def test_request_payment_schema_does_not_accept_an_amount_argument():
    tools = await server.mcp.list_tools()
    tool = next(t for t in tools if t.name == "agentic_pay_request_payment")
    schema = tool.parameters if hasattr(tool, "parameters") else tool.inputSchema
    properties = schema.get("properties", schema)
    assert "bolt11" in properties
    assert "amount_sats" not in properties
    assert "payment_hash" not in properties


async def test_check_payment_status_accepts_wait_seconds():
    tools = await server.mcp.list_tools()
    tool = next(t for t in tools if t.name == "agentic_pay_check_payment_status")
    schema = tool.parameters if hasattr(tool, "parameters") else tool.inputSchema
    properties = schema.get("properties", schema)
    assert "request_id" in properties
    assert "wait_seconds" in properties
    request = next(t for t in tools if t.name == "agentic_pay_request_payment")
    description = request.description or ""
    assert "Do not ask the user to reply or confirm in chat" in description
    status_description = tool.description or ""
    assert "approval_wait_seconds" in status_description
    assert "expires_at" in status_description


async def test_standard_and_domain_tools_are_registered():
    from tollbooth import async_validate_operator_tools

    missing = await async_validate_operator_tools(server.mcp, "agentic_pay")
    # Oracle tools are mounted as agentic_pay_oracle_*; the catalog still
    # lists the unprefixed oracle names. Core operator tools must be present.
    required = {
        "check_balance",
        "purchase_credits",
        "check_payment",
        "request_npub_proof",
        "receive_npub_proof",
        "service_status",
    }
    assert required.isdisjoint(missing)
    tools = await server.mcp.list_tools()
    names = {t.name for t in tools}
    assert "agentic_pay_check_balance" in names
    assert "agentic_pay_oracle_about" in names


def test_fastmcp_inspect_smoke():
    binary = shutil.which("fastmcp")
    if binary is None:
        pytest.skip("fastmcp CLI is not on PATH")
    result = subprocess.run(
        [binary, "inspect", "src/agentic_pay_mcp/server.py:mcp"],
        check=False,
        capture_output=True,
        text=True,
        cwd=".",
    )
    if result.returncode != 0:
        # Some FastMCP versions want the fastmcp.json project form.
        result = subprocess.run(
            [binary, "inspect", "fastmcp.json"],
            check=False,
            capture_output=True,
            text=True,
        )
    assert result.returncode == 0, result.stdout + result.stderr
    combined = result.stdout + result.stderr
    assert "agentic_pay_request_payment" in combined or "Agentic Pay" in combined or "tools" in combined.lower()


def test_holder_auth_provider_is_installed():
    from tollbooth.holder_auth import HolderAuthProvider

    assert server.runtime.holder_auth_enabled is True
    assert isinstance(server.mcp.auth, HolderAuthProvider)


def test_package_imports_without_nsec():
    result = subprocess.run(
        [sys.executable, "-c", "from agentic_pay_mcp.server import mcp, runtime; print(mcp.name)"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "agentic-pay-mcp" in result.stdout
