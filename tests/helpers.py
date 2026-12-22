"""Shared test identities and signed Courier replies."""

from __future__ import annotations

import json
import time
from typing import Any

from pynostr.event import Event
from pynostr.key import PrivateKey

from agentic_pay_mcp.protocol import RESPONSE_KIND, SignedCourierReply


def new_patron() -> tuple[PrivateKey, str]:
    key = PrivateKey()
    return key, key.public_key.bech32()


def sign_response(
    key: PrivateKey,
    *,
    request_id: str,
    decision: str,
    payment_hash: str,
    preimage: str = "",
    paid_at: int | None = None,
    error: str | None = None,
) -> SignedCourierReply:
    payload = {
        "kind": RESPONSE_KIND,
        "version": 1,
        "request_id": request_id,
        "decision": decision,
        "preimage": preimage,
        "payment_hash": payment_hash,
        "paid_at": int(time.time() if paid_at is None else paid_at),
        "error": error,
    }
    event = Event(
        content=json.dumps(payload, separators=(",", ":"), sort_keys=True),
        pubkey=key.public_key.hex(),
        created_at=int(time.time()),
        kind=13,
        tags=[],
    )
    event.sign(key.hex())
    data: dict[str, Any] = event.to_dict()
    return SignedCourierReply(
        payload=payload,
        signer_npub=key.public_key.bech32(),
        event=data,
    )
