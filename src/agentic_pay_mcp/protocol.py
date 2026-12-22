"""Payment-approval payload schemas and verification.

Courier transport lives in ``courier.py``. This module is the contract:
build a request, parse a response, verify the signer, and check that a
preimage hashes to the invoice payment hash.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from typing import Any

from agentic_pay_mcp.errors import PaymentError

REQUEST_KIND = "payment_approval"
RESPONSE_KIND = "payment_approval_response"
PROTOCOL_VERSION = 1
APPROVAL_GIFT_WRAP_TAG = "dpyc-approval"
GIFT_WRAP_OUTER_TAGS = [["t", APPROVAL_GIFT_WRAP_TAG]]

DECISIONS = frozenset({"approved", "denied", "expired", "failed"})
STATUSES = frozenset({"pending", "paid", "denied", "expired", "failed", "cancelled"})

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_MAX_NOTE = 500
_MAX_ORIGIN = 200


@dataclass(frozen=True, slots=True)
class PaymentApprovalRequest:
    """Outbound Secure Courier payload."""

    request_id: str
    dry_run: bool
    bolt11: str
    payment_hash: str
    amount_sats: int
    description: str
    payee_pubkey: str
    expires_at: int
    origin_mcp: str
    agent_note: str
    created_at: int

    def to_payload(self) -> dict[str, Any]:
        return {
            "kind": REQUEST_KIND,
            "version": PROTOCOL_VERSION,
            "request_id": self.request_id,
            "dry_run": self.dry_run,
            "bolt11": self.bolt11,
            "payment_hash": self.payment_hash,
            "amount_sats": self.amount_sats,
            "description": self.description,
            "payee_pubkey": self.payee_pubkey,
            "expires_at": self.expires_at,
            "origin_mcp": self.origin_mcp,
            "agent_note": self.agent_note,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class PaymentApprovalResponse:
    """Inbound signed Secure Courier payload."""

    request_id: str
    decision: str
    preimage: str
    payment_hash: str
    paid_at: int
    error: str


@dataclass(frozen=True, slots=True)
class SignedCourierReply:
    """A collected reply plus the identity that signed the seal."""

    payload: dict[str, Any]
    signer_npub: str
    event: dict[str, Any]


def clip_note(value: str, *, limit: int, field: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise PaymentError(f"{field} must be a string")
    text = value.strip()
    if len(text) > limit:
        raise PaymentError(f"{field} must be at most {limit} characters")
    return text


def clip_origin(value: str) -> str:
    return clip_note(value, limit=_MAX_ORIGIN, field="origin_mcp")


def clip_agent_note(value: str) -> str:
    return clip_note(value, limit=_MAX_NOTE, field="agent_note")


def preimage_matches(preimage: str, payment_hash: str) -> bool:
    """True when ``sha256(bytes.fromhex(preimage))`` equals ``payment_hash``."""
    if not isinstance(preimage, str) or not isinstance(payment_hash, str):
        return False
    preimage_hex = preimage.strip().lower()
    hash_hex = payment_hash.strip().lower()
    if not _HEX64.match(preimage_hex) or not _HEX64.match(hash_hex):
        return False
    digest = hashlib.sha256(bytes.fromhex(preimage_hex)).hexdigest()
    return hmac.compare_digest(digest, hash_hex)


def require_matching_preimage(preimage: str, payment_hash: str) -> str:
    """Return the normalized preimage, or raise if it does not prove payment."""
    if not isinstance(preimage, str) or not preimage.strip():
        raise PaymentError("preimage is required")
    normalized = preimage.strip().lower()
    if not _HEX64.match(normalized):
        raise PaymentError("preimage must be 64 hex characters")
    if not preimage_matches(normalized, payment_hash):
        raise PaymentError("preimage does not match this invoice payment hash")
    return normalized


def parse_response_payload(raw: str | dict[str, Any]) -> PaymentApprovalResponse:
    """Parse and validate a payment_approval_response payload."""
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PaymentError("payment approval response is not JSON") from exc
    elif isinstance(raw, dict):
        data = raw
    else:
        raise PaymentError("payment approval response is not an object")

    if data.get("kind") != RESPONSE_KIND:
        raise PaymentError("response kind is not payment_approval_response")
    if data.get("version") != PROTOCOL_VERSION:
        raise PaymentError("response version is not 1")

    request_id = data.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise PaymentError("response request_id is missing")

    decision = data.get("decision")
    if decision not in DECISIONS:
        raise PaymentError("response decision must be approved, denied, expired, or failed")

    payment_hash = str(data.get("payment_hash") or "").strip().lower()
    preimage = str(data.get("preimage") or "").strip().lower()
    paid_at_raw = data.get("paid_at") or 0
    try:
        paid_at = int(paid_at_raw)
    except (TypeError, ValueError) as exc:
        raise PaymentError("response paid_at must be a unix timestamp") from exc
    error = data.get("error")
    error_text = "" if error is None else str(error)

    if decision == "approved":
        if not preimage:
            raise PaymentError("approved response is missing a preimage")
        if payment_hash and not _HEX64.match(payment_hash):
            raise PaymentError("response payment_hash must be 64 hex characters")

    return PaymentApprovalResponse(
        request_id=request_id.strip(),
        decision=decision,
        preimage=preimage,
        payment_hash=payment_hash,
        paid_at=paid_at,
        error=error_text,
    )


def verify_signed_reply(reply: SignedCourierReply, patron_npub: str) -> PaymentApprovalResponse:
    """Verify the seal signature and that the signer is ``patron_npub``."""
    if reply.signer_npub != patron_npub:
        raise PaymentError("payment approval response was not signed by this patron")
    _verify_event_signature(reply.event, patron_npub)
    return parse_response_payload(reply.payload)


def _verify_event_signature(event: dict[str, Any], patron_npub: str) -> None:
    """Verify a Nostr event with the SDK's signed-layer checker."""
    from tollbooth.nostr_credentials import _verify_signed_layer
    from tollbooth.npub import npub_to_hex

    if not event:
        raise PaymentError("payment approval response is missing its signed event")
    expected_hex = npub_to_hex(patron_npub)
    if event.get("pubkey") != expected_hex:
        raise PaymentError("payment approval response was not signed by this patron")
    try:
        _verify_signed_layer(event, "payment approval")
    except Exception as exc:
        raise PaymentError(f"payment approval response signature does not verify: {exc}") from exc


def request_expired(expires_at: int, *, now: int | None = None) -> bool:
    clock = int(time.time() if now is None else now)
    return int(expires_at) <= clock
