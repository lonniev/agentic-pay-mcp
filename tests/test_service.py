"""Courier approval, denial, expiry, idempotency, and manual preimage flows."""

from __future__ import annotations

import pytest

from agentic_pay_mcp import service
from agentic_pay_mcp.errors import PaymentError
from tests.bolt11_fixtures import mint_invoice
from tests.helpers import new_patron, sign_response


async def test_request_payment_decodes_persists_and_dispatches(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice(amount_sats=42, description="orchard apples")

    result = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, origin_mcp="schwab-mcp", agent_note="buy",
    )

    assert result["success"] is True
    assert result["status"] == "pending"
    assert result["amount_sats"] == 42
    assert result["payment_hash"] == minted.payment_hash
    assert result["description"] == "orchard apples"
    assert result["idempotent"] is False
    assert result["approval_wait_seconds"] == 120
    assert "Do not ask the user to reply or confirm in chat" in result["next_action"]
    assert len(courier.sent) == 1
    _patron, payload = courier.sent[0]
    assert payload.dry_run is False
    assert payload.payment_hash == minted.payment_hash
    assert payload.amount_sats == 42
    assert payload.to_payload()["kind"] == "payment_approval"


async def test_request_payment_is_idempotent_for_pending_and_paid(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    first = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    second = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    assert second["idempotent"] is True
    assert second["request_id"] == first["request_id"]
    assert len(courier.sent) == 1

    courier.put_reply(
        npub,
        first["request_id"],
        sign_response(
            key,
            request_id=first["request_id"],
            decision="approved",
            payment_hash=minted.payment_hash,
            preimage=minted.preimage,
        ),
    )
    paid = await service.check_payment_status(
        store, courier, npub=npub, request_id=first["request_id"],
    )
    assert paid["status"] == "paid"
    third = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    assert third["status"] == "paid"
    assert third["preimage"] == minted.preimage
    assert len(courier.sent) == 1


async def test_policy_pause_blocks_new_requests(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=1000, max_requests_per_hour=10, paused=True,
    )
    minted = mint_invoice(amount_sats=10)
    with pytest.raises(PaymentError, match="paused"):
        await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    assert courier.sent == []


async def test_policy_max_sats_uses_decoded_amount(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=20, max_requests_per_hour=10, paused=False,
    )
    minted = mint_invoice(amount_sats=21)
    with pytest.raises(PaymentError, match="exceeds"):
        await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)


async def test_policy_hourly_cap(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=1000, max_requests_per_hour=1, paused=False,
    )
    first = mint_invoice(amount_sats=5)
    second = mint_invoice(amount_sats=5)
    await service.request_payment(store, courier, npub=npub, bolt11=first.bolt11)
    with pytest.raises(PaymentError, match="max_requests_per_hour"):
        await service.request_payment(store, courier, npub=npub, bolt11=second.bolt11)


async def test_courier_approval_records_receipt(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            key,
            request_id=opened["request_id"],
            decision="approved",
            payment_hash=minted.payment_hash,
            preimage=minted.preimage,
        ),
    )
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"],
    )
    assert status["status"] == "paid"
    assert status["preimage"] == minted.preimage
    receipts = await service.list_receipts(store, npub=npub, status="paid")
    assert receipts["total"] == 1
    assert receipts["rows"][0]["preimage"] == minted.preimage


async def test_courier_approval_with_tampered_preimage_fails(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            key,
            request_id=opened["request_id"],
            decision="approved",
            payment_hash=minted.payment_hash,
            preimage="ff" * 32,
        ),
    )
    with pytest.raises(PaymentError, match="does not match"):
        await service.check_payment_status(
            store, courier, npub=npub, request_id=opened["request_id"],
        )
    row = await store.get_request(npub, opened["request_id"])
    assert row is not None
    assert row.status == "failed"


async def test_courier_denial(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            key, request_id=opened["request_id"], decision="denied", payment_hash=minted.payment_hash,
        ),
    )
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"],
    )
    assert status["status"] == "denied"
    assert "preimage" not in status


async def test_courier_expiry_decision(store, courier, patron):
    key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            key,
            request_id=opened["request_id"],
            decision="expired",
            payment_hash=minted.payment_hash,
            error="invoice timed out",
        ),
    )
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"],
    )
    assert status["status"] == "expired"


async def test_pending_request_expires_with_invoice_ttl(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice(expiry_seconds=30)
    opened = await service.request_payment(
        store, courier, npub=npub, bolt11=minted.bolt11, now=minted.expires_at - 10,
    )
    status = await service.check_payment_status(
        store, courier, npub=npub, request_id=opened["request_id"], now=minted.expires_at + 1,
    )
    assert status["status"] == "expired"


async def test_manual_preimage_settles_pending_request(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    settled = await service.submit_manual_preimage(
        store, npub=npub, request_id=opened["request_id"], preimage=minted.preimage,
    )
    assert settled["status"] == "paid"
    assert settled["preimage"] == minted.preimage


async def test_manual_preimage_rejects_tampered_value(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    with pytest.raises(PaymentError, match="does not match"):
        await service.submit_manual_preimage(
            store, npub=npub, request_id=opened["request_id"], preimage="00" * 32,
        )
    row = await store.get_request(npub, opened["request_id"])
    assert row is not None and row.status == "pending"


async def test_cancel_pending_request(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    cancelled = await service.cancel_request(store, npub=npub, request_id=opened["request_id"])
    assert cancelled["status"] == "cancelled"
    pending = await service.list_pending_requests(store, npub=npub)
    assert pending["total"] == 0


async def test_list_pending_includes_bolt11(store, courier, patron):
    _key, npub = patron
    minted = mint_invoice()
    await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    pending = await service.list_pending_requests(store, npub=npub)
    assert pending["total"] == 1
    assert pending["rows"][0]["bolt11"] == minted.bolt11
    assert pending["rows"][0]["payment_hash"] == minted.payment_hash


async def test_list_receipts_pagination(store, courier, patron):
    _key, npub = patron
    for _ in range(3):
        minted = mint_invoice(amount_sats=3)
        await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    page = await service.list_receipts(store, npub=npub, limit=2, offset=0)
    assert page["total"] == 3
    assert len(page["rows"]) == 2
    page2 = await service.list_receipts(store, npub=npub, limit=2, offset=2)
    assert len(page2["rows"]) == 1


async def test_watch_ping_is_dry_run_and_does_not_count_against_hourly_cap(store, courier, patron):
    _key, npub = patron
    await service.set_policy(
        store, npub=npub, max_sats_per_request=1000, max_requests_per_hour=1, paused=True,
    )
    ping = await service.test_watch_ping(store, courier, npub=npub)
    assert ping["dry_run"] is True
    assert courier.sent[0][1].dry_run is True
    assert courier.sent[0][1].amount_sats == 0
    # Pause still blocks spending, and the ping did not consume the hourly slot.
    await service.set_policy(
        store, npub=npub, max_sats_per_request=1000, max_requests_per_hour=1, paused=False,
    )
    minted = mint_invoice(amount_sats=4)
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    assert opened["status"] == "pending"


async def test_reply_signed_by_another_patron_is_rejected(store, courier, patron):
    _key, npub = patron
    other_key, _other_npub = new_patron()
    minted = mint_invoice()
    opened = await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    courier.put_reply(
        npub,
        opened["request_id"],
        sign_response(
            other_key,
            request_id=opened["request_id"],
            decision="approved",
            payment_hash=minted.payment_hash,
            preimage=minted.preimage,
        ),
    )
    with pytest.raises(PaymentError, match="not signed by this patron"):
        await service.check_payment_status(
            store, courier, npub=npub, request_id=opened["request_id"],
        )


async def test_dispatch_failure_marks_request_failed(store, courier, patron):
    _key, npub = patron
    courier.fail_dispatch = True
    minted = mint_invoice()
    with pytest.raises(PaymentError, match="Secure Courier"):
        await service.request_payment(store, courier, npub=npub, bolt11=minted.bolt11)
    rows = list(store.requests.values())
    assert len(rows) == 1
    assert rows[0].status == "failed"


async def test_get_and_set_policy_round_trip(store, patron):
    _key, npub = patron
    defaults = await service.get_policy(store, npub=npub)
    assert defaults["paused"] is False
    updated = await service.set_policy(
        store, npub=npub, max_sats_per_request=50, max_requests_per_hour=3, paused=True,
    )
    assert updated["max_sats_per_request"] == 50
    assert updated["paused"] is True
    again = await service.get_policy(store, npub=npub)
    assert again["max_requests_per_hour"] == 3
