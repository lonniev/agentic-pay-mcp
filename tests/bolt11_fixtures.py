"""Mint real BOLT11 invoices for tests.

The broker's decode path is ``tollbooth.bolt11.decode``. These helpers sign
invoices the same way a Lightning node would, so rejection tests exercise
the SDK decoder rather than a stub.
"""

from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass

from coincurve import PrivateKey
from pynostr.bech32 import Encoding, bech32_encode, convertbits  # type: ignore[import-untyped]
from tollbooth.bolt11 import _to_bytes


@dataclass(frozen=True)
class MintedInvoice:
    bolt11: str
    preimage: str
    payment_hash: str
    amount_sats: int
    description: str
    expires_at: int
    payee_pubkey: str


def mint_invoice(
    *,
    amount_sats: int = 250,
    description: str = "agentic-pay test",
    expiry_seconds: int = 3600,
    created_at: int | None = None,
    amountless: bool = False,
    preimage: bytes | None = None,
) -> MintedInvoice:
    priv = PrivateKey()
    preimage_bytes = preimage if preimage is not None else os.urandom(32)
    payment_hash = hashlib.sha256(preimage_bytes).digest()
    created = int(time.time() if created_at is None else created_at)

    if amountless:
        hrp = "lnbc"
    else:
        # nano-bitcoin units: 1 n = 100 msat = 0.1 sat. Use sats * 10 nano.
        hrp = f"lnbc{amount_sats * 10}n"

    ph_groups = convertbits(list(payment_hash), 8, 5, True)
    desc_groups = convertbits(list(description.encode("utf-8")), 8, 5, True)
    exp_groups = _int_groups(expiry_seconds)

    fields: list[int] = []
    fields += _tagged(1, ph_groups)
    fields += _tagged(13, desc_groups)
    fields += _tagged(6, exp_groups)

    data_without_sig = _int_to_groups(created, 7) + fields
    msg = hrp.encode("utf-8") + _to_bytes(data_without_sig)
    sig = priv.sign_recoverable(hashlib.sha256(msg).digest(), hasher=None)
    sig_groups = convertbits(list(sig), 8, 5, True)
    invoice = bech32_encode(hrp, data_without_sig + sig_groups, Encoding.BECH32)
    return MintedInvoice(
        bolt11=invoice,
        preimage=preimage_bytes.hex(),
        payment_hash=payment_hash.hex(),
        amount_sats=0 if amountless else amount_sats,
        description=description,
        expires_at=created + expiry_seconds,
        payee_pubkey=priv.public_key.format(compressed=True).hex(),
    )


def _tagged(tag: int, groups: list[int]) -> list[int]:
    length = len(groups)
    return [tag, (length >> 5) & 31, length & 31, *groups]


def _int_groups(value: int) -> list[int]:
    if value == 0:
        return [0]
    out: list[int] = []
    while value:
        out.append(value & 31)
        value >>= 5
    return list(reversed(out))


def _int_to_groups(value: int, n: int) -> list[int]:
    return [(value >> (5 * i)) & 31 for i in range(n - 1, -1, -1)]
