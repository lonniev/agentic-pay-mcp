"""BOLT11 decode and rejection cases."""

from __future__ import annotations

import time

import pytest

from agentic_pay_mcp.errors import PaymentError
from agentic_pay_mcp.invoice import decode_invoice
from tests.bolt11_fixtures import mint_invoice


def test_decode_reads_server_side_fields():
    minted = mint_invoice(amount_sats=250, description="coffee beans")
    decoded = decode_invoice(minted.bolt11)

    assert decoded.payment_hash == minted.payment_hash
    assert decoded.amount_sats == 250
    assert decoded.description == "coffee beans"
    assert decoded.payee_pubkey == minted.payee_pubkey
    assert decoded.expires_at == minted.expires_at
    assert decoded.bolt11 == minted.bolt11


def test_decode_accepts_lightning_prefix():
    minted = mint_invoice()
    decoded = decode_invoice("lightning:" + minted.bolt11)
    assert decoded.payment_hash == minted.payment_hash


def test_decode_rejects_empty():
    with pytest.raises(PaymentError, match="required"):
        decode_invoice("")


def test_decode_rejects_garbage():
    with pytest.raises(PaymentError, match="invalid BOLT11"):
        decode_invoice("not-an-invoice")


def test_decode_rejects_truncated_checksum():
    minted = mint_invoice()
    with pytest.raises(PaymentError, match="invalid BOLT11"):
        decode_invoice(minted.bolt11[:-4] + "xxxx")


def test_decode_rejects_amountless_invoice():
    minted = mint_invoice(amountless=True)
    with pytest.raises(PaymentError, match="no amount"):
        decode_invoice(minted.bolt11)


def test_decode_rejects_expired_invoice():
    minted = mint_invoice(created_at=int(time.time()) - 7200, expiry_seconds=60)
    with pytest.raises(PaymentError, match="expired"):
        decode_invoice(minted.bolt11)


def test_decode_does_not_trust_a_mutated_amount_in_the_hrp():
    """Changing the amount without re-signing breaks the checksum."""
    minted = mint_invoice(amount_sats=250)
    tampered = minted.bolt11.replace("lnbc2500n", "lnbc9990n", 1)
    with pytest.raises(PaymentError, match="invalid BOLT11"):
        decode_invoice(tampered)
