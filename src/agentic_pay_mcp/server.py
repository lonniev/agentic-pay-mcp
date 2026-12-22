"""Agentic Pay — stateless Lightning payment-approval broker MCP.

Standard DPYC tools (check_balance, purchase_credits, Secure Courier,
Oracle, pricing, constraints) come from ``register_standard_tools``.
Only the payment-brokerage tools are defined here.

Run locally:
    python -m agentic_pay_mcp.server
"""

from __future__ import annotations

import logging
from typing import Any

from fastmcp import FastMCP
from mcp.types import Icon
from tollbooth.credential_templates import CredentialTemplate, FieldSpec
from tollbooth.credential_validators import validate_btcpay_creds
from tollbooth.params import PatronNpub
from tollbooth.runtime import OperatorRuntime, register_standard_tools
from tollbooth.tool_identity import (
    READS,
    READS_REMOTE,
    STANDARD_IDENTITIES,
    WRITES,
    WRITES_REMOTE,
    ToolIdentity,
)

from agentic_pay_mcp import __version__, service
from agentic_pay_mcp.courier import get_courier
from agentic_pay_mcp.store import get_store

logger = logging.getLogger(__name__)

mcp = FastMCP(
    "agentic-pay-mcp",
    version=__version__,
    website_url="https://agentic-pay.tollbooth-dpyc.com",
    icons=[Icon(src="https://tollbooth-dpyc.com/dpyc-logo.png", mimeType="image/png")],
    instructions=(
        "Agentic Pay — a stateless, zero-custody Lightning payment-approval broker. "
        "Monetized via Tollbooth DPYC Bitcoin Lightning micropayments.\n\n"
        "## What it does\n"
        "An agent presents a BOLT11 invoice. This broker decodes it on the server "
        "and asks the patron to approve through Secure Courier. The Pricing Studio "
        "Watch app is an application that people may use to conveniently approve "
        "npub grants and an agent's wallet payments. The broker records a receipt "
        "only when sha256(preimage) equals the invoice payment hash. "
        "The broker never stores NWC URIs, wallet secrets, or private keys.\n\n"
        "## Tools\n"
        "agentic_pay_request_payment decodes the invoice and asks the patron to approve.\n"
        "agentic_pay_check_payment_status collects the signed reply from the Pricing Studio Watch app.\n"
        "agentic_pay_list_pending_requests returns open invoices for QR payment.\n"
        "agentic_pay_submit_manual_preimage settles a request the patron paid by QR.\n"
        "agentic_pay_list_receipts is the paginated history.\n"
        "agentic_pay_get_policy / agentic_pay_set_policy hold caps and the pause switch.\n"
        "agentic_pay_test_watch_ping sends a non-spending dry-run Courier ping.\n\n"
        "## Onboarding\n"
        "Call agentic_pay_get_operator_onboarding_status to check configuration readiness.\n"
        "1. Register with an Authority (provides a Neon database automatically)\n"
        "2. Deliver operator secrets via Secure Courier:\n"
        "   - btcpay_host, btcpay_api_key, btcpay_store_id\n"
        "   Call agentic_pay_request_credential_channel to start.\n"
        "3. Prove the patron npub, then request a payment.\n\n"
        "## Pricing\n"
        "Tool prices are set dynamically by the operator's pricing model. "
        "Use `agentic_pay_check_price` to preview costs and `agentic_pay_check_balance` "
        "to see your balance."
    ),
)

# Frozen UUIDs — declared once at tool birth and never changed.
REQUEST_PAYMENT_UUID = "a5c91074-3419-4e6f-a15f-ce7091121e2f"
CHECK_PAYMENT_STATUS_UUID = "42ce99f2-387d-49ce-81f1-217b9596b231"
LIST_RECEIPTS_UUID = "b35bfe70-1988-4faf-a979-312619185960"
LIST_PENDING_REQUESTS_UUID = "b260529e-4f95-455f-b742-025a37220294"
SUBMIT_MANUAL_PREIMAGE_UUID = "cc9baa51-53b0-455a-95af-c9e73f5187fc"
CANCEL_REQUEST_UUID = "88b1f4ac-22fe-4161-b257-1b6ef337ab2e"
GET_POLICY_UUID = "12fbbcb7-2cbb-41bf-8cc7-a27e317738b2"
SET_POLICY_UUID = "03c1928a-4808-4eff-a18d-6d7d65e5c405"
TEST_WATCH_PING_UUID = "332d9989-4ffa-4aa0-b490-011092896d64"

_DOMAIN_TOOLS = [
    ToolIdentity(
        tool_id=REQUEST_PAYMENT_UUID,
        capability="request_payment",
        category="write",
        title="Request payment approval",
        behavior=WRITES_REMOTE,
        intent="Decode a BOLT11 invoice and ask the patron to approve payment",
    ),
    ToolIdentity(
        tool_id=CHECK_PAYMENT_STATUS_UUID,
        capability="check_payment_status",
        category="free",
        title="Check payment status",
        behavior=READS_REMOTE,
        intent="Collect a signed payment-approval response and return status",
    ),
    ToolIdentity(
        tool_id=LIST_RECEIPTS_UUID,
        capability="list_receipts",
        category="free",
        title="List receipts",
        behavior=READS,
        intent="Paginated payment-request and receipt history",
    ),
    ToolIdentity(
        tool_id=LIST_PENDING_REQUESTS_UUID,
        capability="list_pending_requests",
        category="free",
        title="List pending requests",
        behavior=READS,
        intent="Active pending payment requests with BOLT11 invoices",
    ),
    ToolIdentity(
        tool_id=SUBMIT_MANUAL_PREIMAGE_UUID,
        capability="submit_manual_preimage",
        category="write",
        title="Submit manual preimage",
        behavior=WRITES,
        intent="Settle a pending request with a preimage after QR payment",
    ),
    ToolIdentity(
        tool_id=CANCEL_REQUEST_UUID,
        capability="cancel_request",
        category="write",
        title="Cancel request",
        behavior=WRITES,
        intent="Cancel a pending payment request",
    ),
    ToolIdentity(
        tool_id=GET_POLICY_UUID,
        capability="get_policy",
        category="free",
        title="Get payment policy",
        behavior=READS,
        intent="Read this patron's payment-approval caps and pause switch",
    ),
    ToolIdentity(
        tool_id=SET_POLICY_UUID,
        capability="set_policy",
        category="write",
        title="Set payment policy",
        behavior=WRITES,
        intent="Set payment-approval caps and the service pause switch",
    ),
    ToolIdentity(
        tool_id=TEST_WATCH_PING_UUID,
        capability="test_watch_ping",
        category="free",
        title="Test the Pricing Studio Watch app ping",
        behavior=WRITES_REMOTE,
        intent="Send a non-spending payment_approval ping to the Pricing Studio Watch app",
    ),
]

TOOL_REGISTRY: dict[str, ToolIdentity] = {ti.tool_id: ti for ti in _DOMAIN_TOOLS}

runtime = OperatorRuntime(
    tool_registry={**STANDARD_IDENTITIES, **TOOL_REGISTRY},
    operator_credential_template=CredentialTemplate(
        service="agentic-pay-mcp-operator",
        version=2,
        description="Operator credentials for BTCPay Lightning payments",
        fields={
            "btcpay_host": FieldSpec(
                required=True, sensitive=True,
                description=(
                    "The URL of your BTCPay Server instance "
                    "(e.g. https://btcpay.example.com)."
                ),
            ),
            "btcpay_api_key": FieldSpec(
                required=True, sensitive=True,
                description=(
                    "Your BTCPay Server API key. Generate one in "
                    "BTCPay under Account > Manage Account > API Keys."
                ),
            ),
            "btcpay_store_id": FieldSpec(
                required=True, sensitive=True,
                description=(
                    "Your BTCPay Store ID. Find it in BTCPay "
                    "under Stores > Settings > General."
                ),
            ),
        },
    ),
    operator_credential_greeting=(
        "Hi — I'm Agentic Pay, a Lightning payment-approval broker. "
        "You (or your AI agent) requested a credential channel."
    ),
    service_name="Agentic Pay",
    credential_validator=validate_btcpay_creds,
    holder_auth_url="https://agentic-pay-mcp.fastmcp.app",
)

tool = register_standard_tools(
    mcp,
    "agentic_pay",
    runtime,
    service_name="agentic-pay-mcp",
    service_version=__version__,
)


async def _deps():
    store = await get_store(runtime)
    courier = await get_courier(runtime)
    return store, courier


@tool
@runtime.paid_tool(REQUEST_PAYMENT_UUID)
async def request_payment(
    bolt11: str,
    origin_mcp: str = "",
    agent_note: str = "",
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Decode a BOLT11 invoice and ask the patron to approve payment.

    Amount, payment hash, payee, and expiry are decoded on the server.
    A second call for the same invoice returns the existing pending request
    or paid receipt and does not send another Courier DM.

    Args:
        bolt11: Lightning invoice the patron is asked to pay.
        origin_mcp: Optional name of the MCP that asked for payment.
        agent_note: Optional note shown to the patron in the Pricing Studio Watch app.
    """
    store, courier = await _deps()
    return await service.request_payment(
        store, courier, npub=npub, bolt11=bolt11, origin_mcp=origin_mcp, agent_note=agent_note,
    )


@tool
@runtime.paid_tool(CHECK_PAYMENT_STATUS_UUID)
async def check_payment_status(
    request_id: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Collect a signed payment-approval response and return the request status.

    When the patron approved and paid, the response includes the preimage
    after sha256(preimage) is checked against the invoice payment hash.

    Args:
        request_id: The id returned by agentic_pay_request_payment.
    """
    store, courier = await _deps()
    return await service.check_payment_status(
        store, courier, npub=npub, request_id=request_id,
    )


@tool
@runtime.paid_tool(LIST_RECEIPTS_UUID)
async def list_receipts(
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Paginated payment-request and receipt history for this patron.

    Returns ``total`` plus ``rows`` for a TableShell.

    Args:
        limit: Page size (1-100, default 20).
        offset: Rows to skip.
        status: Optional filter: pending, paid, denied, expired, failed, cancelled.
    """
    store, _courier = await _deps()
    return await service.list_receipts(
        store, npub=npub, limit=limit, offset=offset, status=status,
    )


@tool
@runtime.paid_tool(LIST_PENDING_REQUESTS_UUID)
async def list_pending_requests(
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Active pending payment requests, including bolt11 for QR payment."""
    store, _courier = await _deps()
    return await service.list_pending_requests(store, npub=npub)


@tool
@runtime.paid_tool(SUBMIT_MANUAL_PREIMAGE_UUID)
async def submit_manual_preimage(
    request_id: str,
    preimage: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Settle a pending request after the patron paid the invoice by QR.

    The preimage is accepted only when sha256(preimage) equals the invoice
    payment hash.

    Args:
        request_id: The pending request to settle.
        preimage: 64-hex payment preimage from the wallet.
    """
    store, _courier = await _deps()
    return await service.submit_manual_preimage(
        store, npub=npub, request_id=request_id, preimage=preimage,
    )


@tool
@runtime.paid_tool(CANCEL_REQUEST_UUID)
async def cancel_request(
    request_id: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Cancel a pending payment request.

    Args:
        request_id: The pending request to cancel.
    """
    store, _courier = await _deps()
    return await service.cancel_request(store, npub=npub, request_id=request_id)


@tool
@runtime.paid_tool(GET_POLICY_UUID)
async def get_policy(
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Read this patron's payment-approval caps and pause switch."""
    store, _courier = await _deps()
    return await service.get_policy(store, npub=npub)


@tool
@runtime.paid_tool(SET_POLICY_UUID)
async def set_policy(
    max_sats_per_request: int,
    max_requests_per_hour: int,
    paused: bool,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Set payment-approval caps and the service pause switch.

    Args:
        max_sats_per_request: Maximum decoded invoice amount this patron will consider.
        max_requests_per_hour: Maximum new payment requests in a rolling hour.
        paused: When true, new spending requests are refused.
    """
    store, _courier = await _deps()
    return await service.set_policy(
        store,
        npub=npub,
        max_sats_per_request=max_sats_per_request,
        max_requests_per_hour=max_requests_per_hour,
        paused=paused,
    )


@tool
@runtime.paid_tool(TEST_WATCH_PING_UUID)
async def test_watch_ping(
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Send a non-spending payment_approval ping to verify reachability of the Pricing Studio Watch app."""
    store, courier = await _deps()
    return await service.test_watch_ping(store, courier, npub=npub)


def main() -> None:
    """Main entry point for the server."""
    from tollbooth import validate_operator_tools

    missing = validate_operator_tools(mcp, "agentic_pay")
    if missing:
        import sys

        print(
            f"\u26a0 Missing base-catalog tools: {', '.join(missing)}",
            file=sys.stderr,
        )
    mcp.run()


if __name__ == "__main__":
    main()
