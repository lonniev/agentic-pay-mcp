"""Server-side BOLT11 decoding for payment approval.

Amount, payment hash, payee, and expiry always come from
``tollbooth.bolt11.decode``. The short description is read from the invoice
``d`` tag after that decode has already verified the checksum.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from tollbooth.bolt11 import Bolt11Error, Invoice, decode

from agentic_pay_mcp.errors import PaymentError

# BOLT11 tagged-field type for the short description.
_TAG_DESCRIPTION = 13
_TIMESTAMP_GROUPS = 7
_SIGNATURE_GROUPS = 104


@dataclass(frozen=True, slots=True)
class DecodedInvoice:
    """Invoice fields the broker is willing to persist and show a patron."""

    bolt11: str
    payment_hash: str
    amount_sats: int
    amount_msat: int
    description: str
    payee_pubkey: str
    expires_at: int
    created_at: int
    network: str


def decode_invoice(bolt11: str, *, now: int | None = None) -> DecodedInvoice:
    """Decode ``bolt11`` on the server and refuse invoices nobody should pay.

    Raises:
        PaymentError: empty, invalid, amountless, zero-amount, sub-satoshi,
            or already expired.
    """
    if not isinstance(bolt11, str) or not bolt11.strip():
        raise PaymentError("bolt11 is required")

    text = bolt11.strip()
    try:
        invoice = decode(text)
    except Bolt11Error as exc:
        raise PaymentError(f"invalid BOLT11 invoice: {exc}") from exc

    if invoice.amount_msat is None:
        raise PaymentError("invoice names no amount; amountless invoices are refused")
    if invoice.amount_msat <= 0:
        raise PaymentError("invoice amount is zero; zero-amount invoices are refused")
    if invoice.amount_msat % 1000:
        raise PaymentError("invoice amount is not a whole number of satoshis")

    clock = int(time.time() if now is None else now)
    if invoice.expires_at <= clock:
        raise PaymentError("invoice has already expired")

    amount_sats = invoice.amount_msat // 1000
    return DecodedInvoice(
        bolt11=_normalize_bolt11(text),
        payment_hash=invoice.payment_hash,
        amount_sats=amount_sats,
        amount_msat=invoice.amount_msat,
        description=_short_description(text),
        payee_pubkey=invoice.payee,
        expires_at=invoice.expires_at,
        created_at=invoice.created_at,
        network=invoice.network,
    )


def invoice_expiry(invoice: Invoice) -> int:
    """Return the unix expiry of an already-decoded SDK invoice."""
    return invoice.expires_at


def _normalize_bolt11(text: str) -> str:
    stripped = text.strip()
    if stripped[:10].lower() == "lightning:":
        return stripped[10:]
    return stripped


def _short_description(bolt11: str) -> str:
    """Read the BOLT11 ``d`` tag. Checksum failures never reach here."""
    from pynostr.bech32 import Encoding, bech32_decode  # type: ignore[import-untyped]

    text = _normalize_bolt11(bolt11)
    hrp, data, spec = bech32_decode(text)
    if hrp is None or data is None or spec != Encoding.BECH32:
        return ""
    if len(data) < _TIMESTAMP_GROUPS + _SIGNATURE_GROUPS:
        return ""
    fields = data[_TIMESTAMP_GROUPS:-_SIGNATURE_GROUPS]
    pos = 0
    while pos + 3 <= len(fields):
        tag = fields[pos]
        length = (fields[pos + 1] << 5) | fields[pos + 2]
        start = pos + 3
        end = start + length
        if end > len(fields):
            return ""
        body = fields[start:end]
        pos = end
        if tag != _TAG_DESCRIPTION:
            continue
        raw = _groups_to_bytes(body)
        try:
            return raw.decode("utf-8").rstrip("\x00")
        except UnicodeDecodeError:
            return ""
    return ""


def _groups_to_bytes(groups: list[int]) -> bytes:
    acc, bits, out = 0, 0, bytearray()
    for group in groups:
        acc = (acc << 5) | group
        bits += 5
        while bits >= 8:
            bits -= 8
            out.append((acc >> bits) & 0xFF)
    return bytes(out)
