"""Dispatch and collect payment_approval messages through Secure Courier.

Gift-wrap construction, NIP-44, and seal verification stay in tollbooth-dpyc.
This module only chooses the payload, the ``["t", "dpyc-approval"]`` outer
tag, and how a collected DM becomes a ``SignedCourierReply``.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Protocol

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.protocol import (
    GIFT_WRAP_OUTER_TAGS,
    REQUEST_KIND,
    PaymentApprovalRequest,
    SignedCourierReply,
)

logger = logging.getLogger(__name__)

# Courier requests a human may not read at once stay on the relay for an hour.
_PING_EXPIRES_IN = 3600


class CourierTransport(Protocol):
    async def dispatch(self, patron_npub: str, request: PaymentApprovalRequest) -> dict[str, Any]: ...
    async def collect(self, patron_npub: str, request_id: str) -> SignedCourierReply | None: ...


class SdkCourierTransport:
    """Live transport: SDK gift wrap out, SDK unwrap and seal check in."""

    def __init__(self, runtime: Any) -> None:
        self._runtime = runtime

    async def dispatch(self, patron_npub: str, request: PaymentApprovalRequest) -> dict[str, Any]:
        exchange = await self._exchange()
        payload = request.to_payload()
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        greeting = _greeting(request)
        message = f"{greeting}\n\n{body}"
        expires_in = max(60, min(_PING_EXPIRES_IN, max(60, request.expires_at - request.created_at)))
        try:
            landed = await asyncio.to_thread(
                exchange.send_dm,
                patron_npub,
                message,
                rumor_tags=[["kind", REQUEST_KIND], ["request_id", request.request_id]],
                expires_in=expires_in,
                outer_tags=GIFT_WRAP_OUTER_TAGS,
            )
        except Exception as exc:
            raise PaymentError(f"Secure Courier could not deliver the payment approval: {exc}") from exc
        if not landed:
            raise PaymentError("Secure Courier gift wrap was refused by the relays")
        return {"delivered": True, "request_id": request.request_id}

    async def collect(self, patron_npub: str, request_id: str) -> SignedCourierReply | None:
        from tollbooth.npub import npub_to_hex

        exchange = await self._exchange()
        patron_hex = npub_to_hex(patron_npub)
        await asyncio.to_thread(exchange._fetch_dms_from_relays)
        candidates = exchange._find_dm_candidates(patron_hex)
        for candidate in candidates:
            try:
                plaintext = exchange._decrypt_dm(candidate, patron_hex)
            except Exception:
                logger.debug("skipping undecryptable courier DM", exc_info=True)
                continue
            payload = _extract_json(plaintext)
            if payload is None:
                continue
            if payload.get("request_id") != request_id:
                continue
            signer_event = candidate.get("_sender_event") or {}
            signer_hex = signer_event.get("pubkey") or candidate.get("pubkey") or ""
            signer_npub = _hex_to_npub(signer_hex) if signer_hex else ""
            return SignedCourierReply(
                payload=payload,
                signer_npub=signer_npub,
                event=signer_event,
            )
        return None

    async def _exchange(self) -> Any:
        courier = await self._runtime.courier()
        exchange = getattr(courier, "_exchange", None)
        if exchange is None:
            raise PaymentError("Secure Courier is not ready")
        return exchange


class MemoryCourier:
    """In-process Courier stand-in. Verification still runs on collect."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, PaymentApprovalRequest]] = []
        self.replies: dict[tuple[str, str], SignedCourierReply] = {}
        self.fail_dispatch = False

    async def dispatch(self, patron_npub: str, request: PaymentApprovalRequest) -> dict[str, Any]:
        if self.fail_dispatch:
            raise PaymentError("Secure Courier could not deliver the payment approval")
        self.sent.append((patron_npub, request))
        return {"delivered": True, "request_id": request.request_id}

    async def collect(self, patron_npub: str, request_id: str) -> SignedCourierReply | None:
        return self.replies.get((patron_npub, request_id))

    def put_reply(self, patron_npub: str, request_id: str, reply: SignedCourierReply) -> None:
        self.replies[(patron_npub, request_id)] = reply


_transport: CourierTransport | None = None


def configure_courier(transport: CourierTransport) -> None:
    global _transport
    _transport = transport


def reset_courier() -> None:
    global _transport
    _transport = None


async def get_courier(runtime: Any) -> CourierTransport:
    global _transport
    if _transport is not None:
        return _transport
    _transport = SdkCourierTransport(runtime)
    return _transport


def _greeting(request: PaymentApprovalRequest) -> str:
    if request.dry_run:
        return (
            "Agentic Pay ping for Pricing Studio on iPad and the Pricing Studio Watch app (dry run). This request does not spend sats. "
            "Reply to confirm Pricing Studio on iPad or the Pricing Studio Watch app can see payment approvals."
        )
    return (
        f"Agentic Pay asks you to approve {request.amount_sats} sats. "
        f"Payment hash {request.payment_hash}."
    )


def _extract_json(plaintext: str) -> dict[str, Any] | None:
    text = plaintext.strip()
    if not text:
        return None
    # Greeting plus JSON: take the last JSON object in the DM.
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _hex_to_npub(pubkey_hex: str) -> str:
    from pynostr.key import PublicKey  # type: ignore[import-untyped]

    return PublicKey(bytes.fromhex(pubkey_hex)).bech32()
