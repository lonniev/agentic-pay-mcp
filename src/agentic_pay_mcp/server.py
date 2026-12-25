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

from agentic_pay_mcp import __version__, nwc, pairings, service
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
        "agentic_pay_check_payment_status collects the signed reply from the patron approving "
        "in the Pricing Studio Watch app or Pricing Studio on iPhone or iPad.\n"
        "After agentic_pay_request_payment, do not ask the user to reply or confirm in chat. "
        "approval_wait_seconds is how long the patron wants to give themselves to respond "
        "(default 120). The Lightning invoice expires_at is a separate timeout, often about "
        "15 minutes. Call agentic_pay_check_payment_status immediately with wait_seconds set "
        "to min(wait_seconds_per_call, remaining_wait_seconds), and keep polling while status "
        "is pending and remaining_wait_seconds is greater than 0. Each check waits on the "
        "server for at most wait_seconds_per_call seconds and returns remaining_wait_seconds "
        "counted down from created_at plus approval_wait_seconds, clamped to expires_at. "
        "When remaining_wait_seconds is 0 and status is still pending, stop looping: the "
        "patron wait window ended, but the invoice stays pending until expires_at. Tell the "
        "patron clearly. When status is paid, proceed with the returned preimage.\n"
        "agentic_pay_list_pending_requests returns open invoices for QR payment.\n"
        "agentic_pay_submit_manual_preimage settles a request the patron paid by QR.\n"
        "agentic_pay_list_receipts is the paginated history.\n"
        "agentic_pay_get_policy / agentic_pay_set_policy hold the default policy caps and pause switch.\n"
        "agentic_pay_sync_nwc_entries / agentic_pay_list_nwc_entries store NWC connection IDs and names.\n"
        "agentic_pay_rename_nwc_entry / agentic_pay_remove_nwc_entry serve the Agentic Pay frontend.\n"
        "agentic_pay_list_pairings / agentic_pay_save_pairing associate a Tollbooth DPYC MCP with an NWC connection.\n"
        "Each pairing stores approval_wait_seconds (default 120): the patron response wait "
        "window, separate from the Lightning invoice expires_at.\n"
        "agentic_pay_test_watch_ping sends a non-spending dry-run Courier ping.\n"
        "The broker never stores NWC URIs, wallet secrets, macaroons, or private keys.\n\n"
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
SYNC_NWC_ENTRIES_UUID = "c80759be-9cf7-4c27-a27e-4b2f3d1fda25"
LIST_NWC_ENTRIES_UUID = "ffd53560-e6cc-420f-90b2-c98e3c9366c5"
RENAME_NWC_ENTRY_UUID = "850cccc4-8958-44b0-84fc-fbe4b31a7072"
REMOVE_NWC_ENTRY_UUID = "8790ce76-8842-4f34-95f3-cb5400702ac0"
LIST_PAIRINGS_UUID = "08fede32-7e54-4cce-8a72-bf4651a3a4a4"
SAVE_PAIRING_UUID = "e9411a03-85d0-4bac-8a03-f3a735c87952"
REMOVE_PAIRING_UUID = "48ef95a0-7484-40be-9ffa-7010c7342a92"
SET_PAIRING_POLICY_UUID = "0c4e2bf5-2c21-46f6-a9c1-5bdd450b1d02"
SET_NWC_LUD16_UUID = "4309f415-0b7f-4706-b06a-fe9f8004e232"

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
        intent="Read this patron's default policy: single-invoice cap, hourly request cap, and pause switch",
    ),
    ToolIdentity(
        tool_id=SET_POLICY_UUID,
        capability="set_policy",
        category="write",
        title="Set payment policy",
        behavior=WRITES,
        intent="Set the default policy: single-invoice cap, hourly request cap, and pause switch",
    ),
    ToolIdentity(
        tool_id=TEST_WATCH_PING_UUID,
        capability="test_watch_ping",
        category="free",
        title="Test the Pricing Studio Watch app ping",
        behavior=WRITES_REMOTE,
        intent="Send a non-spending payment_approval ping to the Pricing Studio Watch app",
    ),
    ToolIdentity(
        tool_id=SYNC_NWC_ENTRIES_UUID,
        capability="sync_nwc_entries",
        category="free",
        title="Sync NWC connections",
        behavior=WRITES,
        intent="Replace this patron's saved NWC connection IDs and names from Pricing Studio on iPhone or iPad",
    ),
    ToolIdentity(
        tool_id=LIST_NWC_ENTRIES_UUID,
        capability="list_nwc_entries",
        category="free",
        title="List NWC connections",
        behavior=READS,
        intent="Paginated NWC connection IDs and names, plus IDs removed on the frontend",
    ),
    ToolIdentity(
        tool_id=SET_NWC_LUD16_UUID,
        capability="set_nwc_lud16",
        category="free",
        title="Set NWC Lightning address",
        behavior=WRITES,
        intent=(
            "Set, change, or clear the Lightning address (lud16) that receives zaps "
            "for one saved NWC connection"
        ),
    ),
    ToolIdentity(
        tool_id=RENAME_NWC_ENTRY_UUID,
        capability="rename_nwc_entry",
        category="free",
        title="Rename NWC connection",
        behavior=WRITES,
        intent="Rename one saved NWC connection without changing its ID",
    ),
    ToolIdentity(
        tool_id=REMOVE_NWC_ENTRY_UUID,
        capability="remove_nwc_entry",
        category="free",
        title="Remove NWC connection",
        behavior=WRITES,
        intent="Remove one saved NWC connection and remember the ID so a later sync cannot restore it",
    ),
    ToolIdentity(
        tool_id=LIST_PAIRINGS_UUID,
        capability="list_pairings",
        category="free",
        title="List pairings",
        behavior=READS,
        intent="Paginated associations of a Tollbooth DPYC MCP and an NWC connection",
    ),
    ToolIdentity(
        tool_id=SAVE_PAIRING_UUID,
        capability="save_pairing",
        category="write",
        title="Save pairing",
        behavior=WRITES,
        intent="Create or update a pairing of one Tollbooth DPYC MCP and one NWC connection",
    ),
    ToolIdentity(
        tool_id=REMOVE_PAIRING_UUID,
        capability="remove_pairing",
        category="write",
        title="Remove pairing",
        behavior=WRITES,
        intent="Remove one pairing of a Tollbooth DPYC MCP and an NWC connection",
    ),
    ToolIdentity(
        tool_id=SET_PAIRING_POLICY_UUID,
        capability="set_pairing_policy",
        category="write",
        title="Set pairing policy",
        behavior=WRITES,
        intent="Set caps, pause, and approval wait for one pairing",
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

    Do not ask the user to reply or confirm in chat after this call.
    approval_wait_seconds is the patron response wait window (default 120).
    The Lightning invoice expires_at is a separate timeout. Call
    agentic_pay_check_payment_status immediately with the returned request_id
    and wait_seconds set to min(25, remaining_wait_seconds). Keep polling
    while status is pending and remaining_wait_seconds is greater than 0.
    When remaining_wait_seconds is 0 and status is still pending, stop
    looping and tell the patron the wait window ended; the invoice stays
    pending until expires_at. Proceed with the preimage when status is paid.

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
    wait_seconds: int = 0,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Collect a signed payment-approval response and return the request status.

    Signed replies come from the patron approving in the Pricing Studio Watch app or Pricing Studio on iPhone or iPad. When the patron approved and paid,
    the response includes the preimage after sha256(preimage) is checked
    against the invoice payment hash.

    Do not ask the user to reply or confirm in chat. approval_wait_seconds is
    how long the patron wants to give themselves to respond. Invoice
    expires_at is a separate Lightning timeout. remaining_wait_seconds counts
    down from created_at plus approval_wait_seconds and is clamped to
    expires_at. This call waits on the server, polling Nostr relays about
    every 2.5 seconds, and returns as soon as a signed reply arrives. Each
    call waits at most 25 seconds so MCP clients and gateways do not time
    out. If status is still pending and remaining_wait_seconds is greater
    than 0, call this tool again immediately with wait_seconds set to
    min(25, remaining_wait_seconds). If remaining_wait_seconds is 0 and
    status is still pending, do not keep looping: the patron wait window
    ended, the invoice stays pending until expires_at, and a late approval
    can still be collected with one later check.

    Args:
        request_id: The id returned by agentic_pay_request_payment.
        wait_seconds: Seconds to keep collecting a signed reply. 0 returns at once. Each call still caps at 25 seconds, and at remaining_wait_seconds.
    """
    store, courier = await _deps()
    return await service.check_payment_status(
        store, courier, npub=npub, request_id=request_id, wait_seconds=wait_seconds,
    )


@tool
@runtime.paid_tool(LIST_RECEIPTS_UUID)
async def list_receipts(
    limit: int = 20,
    offset: int = 0,
    status: str | None = None,
    origin_mcp: str | None = None,
    search: str | None = None,
    created_from: int | None = None,
    created_to: int | None = None,
    sort: str | None = None,
    direction: str | None = None,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Paginated payment-request and receipt history for this patron.

    Returns ``total`` plus ``rows`` for a TableShell.

    Args:
        limit: Page size (1-100, default 20).
        offset: Rows to skip.
        status: Optional filter: pending, paid, denied, expired, failed, cancelled.
        origin_mcp: Optional filter for one Tollbooth DPYC MCP service name.
        search: Optional text match on description, origin MCP, note, status, or amount.
        created_from: Optional inclusive unix timestamp lower bound.
        created_to: Optional inclusive unix timestamp upper bound.
        sort: Optional column: when, amount, status, origin, description.
        direction: Optional sort direction: asc or desc.
    """
    store, _courier = await _deps()
    return await service.list_receipts(
        store,
        npub=npub,
        limit=limit,
        offset=offset,
        status=status,
        origin_mcp=origin_mcp,
        search=search,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        direction=direction,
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
    """Read this patron's default policy.

    The default policy is the single-invoice cap, the rolling-hour request
    cap, and the pause switch used when a payment request has no matching
    pairing. ``max_sats_per_request`` is a per-invoice cap, not a cumulative
    spending budget.
    """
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
    """Set this patron's default policy caps and pause switch.

    ``max_sats_per_request`` is the largest decoded invoice this patron will
    consider. It is a single-invoice cap, not a cumulative spending budget.
    ``max_requests_per_hour`` is the rolling-hour request cap.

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


@tool
@runtime.paid_tool(SYNC_NWC_ENTRIES_UUID)
async def sync_nwc_entries(
    entries: list[dict[str, Any]],
    limit: int = 20,
    offset: int = 0,
    removed_limit: int = 20,
    removed_offset: int = 0,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Replace this patron's saved NWC connection IDs and names.

    Pricing Studio on iPhone or iPad calls this after an add, rename,
    replacement, or removal. Each item is ``{"id": UUID, "name": ...}``.
    Connection secrets (``nostr+walletconnect://`` URIs) are refused. An item
    may also carry ``lud16``, the wallet's Lightning address (or the NWC URI
    itself, from which only ``lud16=`` is kept); an item without a usable
    ``lud16`` keeps the address already stored. IDs
    removed on the Agentic Pay frontend stay removed until an upload omits
    them. The response is the same paginated list contract as
    ``agentic_pay_list_nwc_entries``.

    Args:
        entries: The full set of this patron's NWC connection IDs and names.
        limit: Page size for saved entries (1-100, default 20).
        offset: Saved entries to skip.
        removed_limit: Page size for removed IDs (1-100, default 20).
        removed_offset: Removed IDs to skip.
    """
    store, _courier = await _deps()
    return await nwc.sync_nwc_entries(
        store,
        npub=npub,
        entries=entries,
        limit=limit,
        offset=offset,
        removed_limit=removed_limit,
        removed_offset=removed_offset,
    )


@tool
@runtime.paid_tool(LIST_NWC_ENTRIES_UUID)
async def list_nwc_entries(
    limit: int = 20,
    offset: int = 0,
    removed_limit: int = 20,
    removed_offset: int = 0,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Paginated NWC connection IDs and names for this patron.

    Also returns one page of ``removed_ids`` for connections removed on the
    Agentic Pay frontend, plus ``removed_total``. Pricing Studio on iPhone
    or iPad pages through that collection to delete those connections from
    the iOS Keychain. Each row may include ``last_used``, the unix time of
    the latest payment request that used a pairing of that NWC connection,
    and ``lud16``, the connection's Lightning address for receiving zaps (or null).

    Args:
        limit: Page size for saved entries (1-100, default 20).
        offset: Saved entries to skip.
        removed_limit: Page size for removed IDs (1-100, default 20).
        removed_offset: Removed IDs to skip.
    """
    store, _courier = await _deps()
    return await nwc.list_nwc_entries(
        store,
        npub=npub,
        limit=limit,
        offset=offset,
        removed_limit=removed_limit,
        removed_offset=removed_offset,
    )


@tool
@runtime.paid_tool(RENAME_NWC_ENTRY_UUID)
async def rename_nwc_entry(
    entry_id: str,
    name: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Rename one saved NWC connection. The ID stays the same.

    Args:
        entry_id: UUID of the NWC connection saved by Pricing Studio on iPhone or iPad.
        name: New display name.
    """
    store, _courier = await _deps()
    return await nwc.rename_nwc_entry(store, npub=npub, entry_id=entry_id, name=name)


@tool
@runtime.paid_tool(REMOVE_NWC_ENTRY_UUID)
async def remove_nwc_entry(
    entry_id: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Remove one saved NWC connection from this patron's list.

    The ID is remembered so a later full-set upload from Pricing Studio
    on iPhone or iPad cannot restore it until Pricing Studio omits that ID.

    Args:
        entry_id: UUID of the NWC connection saved by Pricing Studio on iPhone or iPad.
    """
    store, _courier = await _deps()
    return await nwc.remove_nwc_entry(store, npub=npub, entry_id=entry_id)


@tool
@runtime.paid_tool(SET_NWC_LUD16_UUID)
async def set_nwc_lud16(
    entry_id: str,
    lud16: str = "",
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Set, change, or clear the Lightning address (``lud16``) of one saved NWC connection.

    The Lightning address is the public NIP-57 address Nostr clients read from a
    profile to send zaps, e.g. ``you@getalby.com``. It is not a wallet secret.
    Pass "" to clear it. A full ``nostr+walletconnect://`` URI is also accepted:
    only its ``lud16=`` parameter is kept and the secret is discarded.

    Args:
        entry_id: UUID of the NWC connection saved by Pricing Studio on iPhone or iPad.
        lud16: Lightning address like you@getalby.com. Empty clears it.
    """
    store, _courier = await _deps()
    return await nwc.set_nwc_lud16(store, npub=npub, entry_id=entry_id, lud16=lud16)


@tool
@runtime.paid_tool(LIST_PAIRINGS_UUID)
async def list_pairings(
    limit: int = 20,
    offset: int = 0,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Paginated pairings of one Tollbooth DPYC MCP and one NWC connection.

    Each row may include ``last_used``, the unix time of the latest payment
    request whose origin MCP matches that pairing.

    Args:
        limit: Page size (1-100, default 20).
        offset: Rows to skip.
    """
    store, _courier = await _deps()
    return await pairings.list_pairings(store, npub=npub, limit=limit, offset=offset)


@tool
@runtime.paid_tool(SAVE_PAIRING_UUID)
async def save_pairing(
    origin_mcp: str,
    nwc_entry_id: str,
    max_sats_per_request: int | None = None,
    max_requests_per_hour: int | None = None,
    paused: bool | None = None,
    approval_wait_seconds: int | None = None,
    pairing_id: str = "",
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Create or update a pairing of one Tollbooth DPYC MCP and one NWC connection.

    ``origin_mcp`` may be the MCP service name, the operator npub, a NIP-05
    address, a frontend URL that pairs to the MCP, or the add-connector MCP
    URL. The pairing is stored under the MCP service name so a payment
    request whose ``origin_mcp`` matches still finds it. A new pairing copies
    the default policy unless caps or pause are given. Approval wait
    defaults to 120 seconds: the patron response wait window, separate from
    Lightning invoice expiry. ``nwc_entry_id`` is the ID of an NWC connection
    saved by Pricing Studio on iPhone or iPad.

    Args:
        origin_mcp: Tollbooth DPYC MCP identity: service name, operator npub,
            NIP-05 address, frontend URL, or add-connector MCP URL.
        nwc_entry_id: UUID of a saved NWC connection.
        max_sats_per_request: Optional single-invoice cap for this pairing.
        max_requests_per_hour: Optional rolling-hour request cap for this pairing.
        paused: Optional pause switch for this pairing.
        approval_wait_seconds: Patron response wait window in seconds (10-600, default 120). Separate from Lightning invoice expiry.
        pairing_id: Existing pairing to update. Empty creates or updates by origin MCP.
    """
    store, _courier = await _deps()
    return await pairings.save_pairing(
        store,
        npub=npub,
        origin_mcp=origin_mcp,
        nwc_entry_id=nwc_entry_id,
        max_sats_per_request=max_sats_per_request,
        max_requests_per_hour=max_requests_per_hour,
        paused=paused,
        approval_wait_seconds=approval_wait_seconds,
        pairing_id=pairing_id,
    )


@tool
@runtime.paid_tool(REMOVE_PAIRING_UUID)
async def remove_pairing(
    pairing_id: str,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Remove one pairing.

    Args:
        pairing_id: The pairing to remove.
    """
    store, _courier = await _deps()
    return await pairings.remove_pairing(store, npub=npub, pairing_id=pairing_id)


@tool
@runtime.paid_tool(SET_PAIRING_POLICY_UUID)
async def set_pairing_policy(
    pairing_id: str,
    max_sats_per_request: int,
    max_requests_per_hour: int,
    paused: bool,
    approval_wait_seconds: int | None = None,
    npub: PatronNpub = "",
) -> dict[str, Any]:
    """Set caps, pause, and approval wait for one pairing.

    Args:
        pairing_id: The pairing whose policy to change.
        max_sats_per_request: Maximum decoded invoice amount this pairing will consider. Single-invoice cap, not a cumulative budget.
        max_requests_per_hour: Maximum new payment requests for this pairing in a rolling hour.
        paused: When true, new spending requests for this pairing are refused.
        approval_wait_seconds: Patron response wait window in seconds (10-600). Separate from Lightning invoice expiry.
    """
    store, _courier = await _deps()
    return await pairings.set_pairing_policy(
        store,
        npub=npub,
        pairing_id=pairing_id,
        max_sats_per_request=max_sats_per_request,
        max_requests_per_hour=max_requests_per_hour,
        paused=paused,
        approval_wait_seconds=approval_wait_seconds,
    )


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
