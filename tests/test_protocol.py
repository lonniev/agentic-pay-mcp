"""Preimage hashing, response parsing, and signer verification."""

from __future__ import annotations

import hashlib

import pytest
from pynostr.key import PrivateKey

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.protocol import (
    parse_response_payload,
    preimage_matches,
    require_matching_preimage,
    verify_signed_reply,
)
from tests.helpers import new_patron, sign_response


def test_preimage_matches_valid_pair():
    preimage = "11" * 32
    payment_hash = hashlib.sha256(bytes.fromhex(preimage)).hexdigest()
    assert preimage_matches(preimage, payment_hash) is True
    assert require_matching_preimage(preimage.upper(), payment_hash) == preimage


def test_preimage_rejects_tampered_bytes():
    preimage = "11" * 32
    payment_hash = hashlib.sha256(bytes.fromhex(preimage)).hexdigest()
    tampered = "22" * 32
    assert preimage_matches(tampered, payment_hash) is False
    with pytest.raises(PaymentError, match="does not match"):
        require_matching_preimage(tampered, payment_hash)


def test_preimage_rejects_short_or_non_hex():
    with pytest.raises(PaymentError, match="64 hex"):
        require_matching_preimage("abcd", "00" * 32)
    with pytest.raises(PaymentError, match="required"):
        require_matching_preimage("", "00" * 32)


def test_parse_response_requires_kind_and_decision():
    with pytest.raises(PaymentError, match="kind"):
        parse_response_payload({"kind": "approval", "version": 1, "request_id": "r", "decision": "denied"})
    with pytest.raises(PaymentError, match="decision"):
        parse_response_payload({
            "kind": "payment_approval_response",
            "version": 1,
            "request_id": "r",
            "decision": "maybe",
        })


def test_signed_reply_from_patron_verifies():
    key, npub = new_patron()
    reply = sign_response(
        key, request_id="req-1", decision="denied", payment_hash="ab" * 32,
    )
    parsed = verify_signed_reply(reply, npub)
    assert parsed.decision == "denied"
    assert parsed.request_id == "req-1"


def test_signed_reply_from_another_key_is_rejected():
    key, _npub = new_patron()
    _other, other_npub = new_patron()
    reply = sign_response(
        key, request_id="req-1", decision="denied", payment_hash="ab" * 32,
    )
    with pytest.raises(PaymentError, match="not signed by this patron"):
        verify_signed_reply(reply, other_npub)


def test_tampered_signed_event_is_rejected():
    key, npub = new_patron()
    reply = sign_response(
        key, request_id="req-1", decision="approved", payment_hash="ab" * 32, preimage="11" * 32,
    )
    reply.event["content"] = "tampered"
    with pytest.raises(PaymentError, match="signature does not verify"):
        verify_signed_reply(reply, npub)


def test_approved_response_requires_preimage():
    with pytest.raises(PaymentError, match="preimage"):
        parse_response_payload({
            "kind": "payment_approval_response",
            "version": 1,
            "request_id": "req-1",
            "decision": "approved",
            "preimage": "",
            "payment_hash": "ab" * 32,
            "paid_at": 1,
        })


def test_stranger_cannot_impersonate_by_claiming_the_patron_npub():
    patron_key, patron_npub = new_patron()
    stranger = PrivateKey()
    reply = sign_response(
        stranger, request_id="req-1", decision="denied", payment_hash="ab" * 32,
    )
    # Even if a collector labelled the reply with the patron npub, the seal
    # pubkey would not match.
    forged = type(reply)(payload=reply.payload, signer_npub=patron_npub, event=reply.event)
    with pytest.raises(PaymentError, match="not signed by this patron"):
        verify_signed_reply(forged, patron_npub)
    # The real patron key still works.
    good = sign_response(
        patron_key, request_id="req-1", decision="denied", payment_hash="ab" * 32,
    )
    assert verify_signed_reply(good, patron_npub).decision == "denied"
