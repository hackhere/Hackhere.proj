"""M9: paying, webhooks, late payments, cancellation refunds and the jobs, with the
mock provider; and the Razorpay adapter against a fake Razorpay."""

import asyncio
import json
from datetime import date
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.core.documents import MemoryDocuments
from app.features.notifications.repository import MemoryNotifications
from app.features.room_booking import repository as store
from app.integrations.payments.gateway import GatewayError, hmac_hex
from app.integrations.payments.mock import MockGateway
from app.integrations.payments.razorpay import RazorpayGateway
from app.workers.jobs import run_jobs
from tests.conftest import Clock, account, make_booking

BOOKINGS = "/api/v1/bookings"


def booked(client: TestClient, me: dict[str, str], **changes: Any) -> Any:
    """A booking awaiting payment: the cliff's Sea Double, 20 to 23 December."""
    body = {
        "hotelId": "htl_cliff",
        "roomId": "rm_cliff_double",
        "checkIn": "2026-12-20",
        "checkOut": "2026-12-23",
        "rooms": 1,
        "guests": 2,
    } | changes
    quote = client.post("/api/v1/quotes", json=body, headers=me).json()["quote"]
    response = client.post(
        BOOKINGS, json={"quoteId": quote["id"]}, headers=me | {"Idempotency-Key": quote["id"]}
    )
    assert response.status_code == 201, response.text
    return response.json()["booking"]


def start(client: TestClient, me: dict[str, str], booking_id: str) -> Any:
    response = client.post(f"{BOOKINGS}/{booking_id}/payment", headers=me)
    assert response.status_code == 200, response.text
    return response.json()["payment"]


def pay(client: TestClient, order_id: str, capture: bool = True) -> Any:
    response = client.post(f"/api/v1/dev/payments/{order_id}/pay", params={"capture": capture})
    assert response.status_code == 200, response.text
    return response.json()


def verify(client: TestClient, me: dict[str, str], booking_id: str, paid: Any) -> Any:
    return client.post(f"{BOOKINGS}/{booking_id}/payment/verify", json=paid, headers=me)


def paid_booking(client: TestClient, me: dict[str, str], **changes: Any) -> Any:
    booking = booked(client, me, **changes)
    payment = start(client, me, booking["id"])
    response = verify(client, me, booking["id"], pay(client, payment["orderId"]))
    assert response.status_code == 200, response.text
    return response.json()["booking"]


def titles(notifications: MemoryNotifications, uid: str) -> list[str]:
    return [n.title for n in asyncio.run(notifications.list_for(uid))]


def night(docs: MemoryDocuments, day: str) -> Any:
    return asyncio.run(docs.get(f"hotels/htl_cliff/rooms/rm_cliff_double/nights/{day}"))


def test_paying_confirms_the_booking(
    client: TestClient, docs: MemoryDocuments, notifications: MemoryNotifications
) -> None:
    uid, me = account(client)
    booking = booked(client, me)
    payment = start(client, me, booking["id"])
    assert payment == {
        "provider": "mock",
        "keyId": "rzp_test_mock",
        "orderId": payment["orderId"],
        "amountPaise": 3_000_000,  # ₹10,000 x 3 nights, in paise for checkout
        "currency": "INR",
        "bookingId": booking["id"],
        "payBy": booking["payBy"],
        "prefill": {"name": "Asha Raman", "email": "asha@example.com", "contact": "+919876543210"},
    }
    # Starting again reuses the order.
    assert start(client, me, booking["id"])["orderId"] == payment["orderId"]
    assert night(docs, "2026-12-20")["held"] == 1

    paid = pay(client, payment["orderId"])
    response = verify(client, me, booking["id"], paid)
    confirmed = response.json()["booking"]
    assert confirmed["status"] == "upcoming" and "payBy" not in confirmed
    assert (night(docs, "2026-12-20")["held"], night(docs, "2026-12-20")["booked"]) == (0, 1)

    # Verifying again changes nothing and doesn't notify twice.
    assert verify(client, me, booking["id"], paid).json()["booking"]["status"] == "upcoming"
    assert titles(notifications, uid) == ["Booking confirmed", "Welcome to Travel Verse"]
    [listed] = client.get(BOOKINGS, headers=me).json()["bookings"]
    assert (listed["id"], listed["status"], listed["totalPrice"]) == (
        booking["id"],
        "upcoming",
        30000,
    )
    assert (
        client.post(f"{BOOKINGS}/{booking['id']}/payment", headers=me).json()["error"]["code"]
        == "already_paid"
    )


def test_forged_or_mismatched_payments_are_refused(client: TestClient) -> None:
    _, me = account(client)
    booking = booked(client, me)
    payment = start(client, me, booking["id"])
    paid = pay(client, payment["orderId"])

    forged = paid | {"razorpaySignature": "0" * 64}
    assert verify(client, me, booking["id"], forged).json()["error"]["code"] == "payment_invalid"
    other_order = paid | {"razorpayOrderId": "order_other"}
    response = verify(client, me, booking["id"], other_order)
    assert response.json()["error"]["code"] == "payment_invalid"
    status = client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]["status"]
    assert status == "pendingPayment"


def test_a_wrong_amount_never_confirms(client: TestClient, gateway: MockGateway) -> None:
    _, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    payment_id, signature = gateway.pay(order_id, amount_paise=100)
    response = verify(
        client,
        me,
        booking["id"],
        {
            "razorpayOrderId": order_id,
            "razorpayPaymentId": payment_id,
            "razorpaySignature": signature,
        },
    )
    assert response.json()["error"]["code"] == "payment_invalid"


def test_authorized_payments_are_captured(client: TestClient, gateway: MockGateway) -> None:
    _, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    paid = pay(client, order_id, capture=False)
    assert verify(client, me, booking["id"], paid).json()["booking"]["status"] == "upcoming"
    assert gateway.payments[paid["razorpayPaymentId"]].status == "captured"


def test_payment_window(client: TestClient, clock: Clock) -> None:
    _, me = account(client)
    booking = booked(client, me)
    clock.advance(minutes=16)
    response = client.post(f"{BOOKINGS}/{booking['id']}/payment", headers=me)
    assert (response.status_code, response.json()["error"]["code"]) == (
        409,
        "payment_window_closed",
    )
    assert (
        client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]["status"]
        == "expired"
    )


# Webhooks


def webhook(client: TestClient, gateway: MockGateway, event: dict[str, Any], **headers: str) -> Any:
    body = json.dumps(event).encode()
    return client.post(
        "/api/v1/payments/webhook",
        content=body,
        headers={"X-Razorpay-Signature": gateway.sign_webhook(body)} | headers,
    )


def captured(order_id: str, payment_id: str, amount: int) -> dict[str, Any]:
    return {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": payment_id,
                    "order_id": order_id,
                    "amount": amount,
                    "currency": "INR",
                    "status": "captured",
                }
            }
        },
    }


def test_the_webhook_confirms_when_the_app_never_reports(
    client: TestClient, gateway: MockGateway, notifications: MemoryNotifications
) -> None:
    uid, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    payment_id, _ = gateway.pay(order_id)
    event = captured(order_id, payment_id, 3_000_000)

    assert webhook(client, gateway, event, **{"X-Razorpay-Event-Id": "evt_1"}).status_code == 200
    assert webhook(client, gateway, event, **{"X-Razorpay-Event-Id": "evt_1"}).status_code == 200
    assert webhook(client, gateway, event, **{"X-Razorpay-Event-Id": "evt_2"}).status_code == 200
    status = client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]["status"]
    assert status == "upcoming"
    assert titles(notifications, uid).count("Booking confirmed") == 1

    bad = client.post(
        "/api/v1/payments/webhook", content=b"{}", headers={"X-Razorpay-Signature": "nope"}
    )
    assert (bad.status_code, bad.json()["error"]["code"]) == (400, "invalid_signature")


def test_jobs_confirm_payments_nobody_reported(
    client: TestClient,
    docs: MemoryDocuments,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    clock: Clock,
) -> None:
    _, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    gateway.pay(order_id)
    report = asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    assert report.confirmed == 1
    status = client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]["status"]
    assert status == "upcoming"


def test_holds_outlive_a_provider_outage(
    client: TestClient,
    docs: MemoryDocuments,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    clock: Clock,
) -> None:
    _, me = account(client)
    booking = booked(client, me)
    start(client, me, booking["id"])
    gateway.down = True
    clock.advance(minutes=20)
    assert asyncio.run(run_jobs(docs, gateway, notifications, clock.now)).expired == 0
    clock.advance(hours=1)
    assert asyncio.run(run_jobs(docs, gateway, notifications, clock.now)).expired == 1


# Late payments


def test_late_payment_takes_the_rooms_again_if_free(
    client: TestClient,
    docs: MemoryDocuments,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    clock: Clock,
) -> None:
    _, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    clock.advance(minutes=16)
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))  # the hold ends
    assert night(docs, "2026-12-20")["held"] == 0

    paid = pay(client, order_id)  # checkout finishes late
    confirmed = verify(client, me, booking["id"], paid).json()["booking"]
    assert confirmed["status"] == "upcoming"
    assert night(docs, "2026-12-20")["booked"] == 1


def test_late_payment_for_a_room_gone_is_refunded(
    client: TestClient,
    docs: MemoryDocuments,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    clock: Clock,
) -> None:
    uid, me = account(client)
    booking = booked(
        client, me, roomId="rm_cliff_villa", checkIn="2026-12-14", checkOut="2026-12-15"
    )
    order_id = start(client, me, booking["id"])["orderId"]
    clock.advance(minutes=16)
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    _, other = account(client, "ravi@example.com", "9000000001")
    booked(client, other, roomId="rm_cliff_villa", checkIn="2026-12-14", checkOut="2026-12-15")

    late = verify(client, me, booking["id"], pay(client, order_id)).json()["booking"]
    assert (late["status"], late["refundStatus"], late["refundAmount"]) == (
        "cancelled",
        "refunded",
        15000,
    )
    assert titles(notifications, uid)[:2] == ["Refund sent", "Booking not completed"]
    assert len(gateway.refunds) == 1


def test_a_second_payment_is_refunded(client: TestClient, gateway: MockGateway) -> None:
    _, me = account(client)
    booking = booked(client, me)
    order_id = start(client, me, booking["id"])["orderId"]
    verify(client, me, booking["id"], pay(client, order_id))
    second = pay(client, order_id)  # paid again from another device
    assert verify(client, me, booking["id"], second).json()["booking"]["status"] == "upcoming"
    [refund] = gateway.refunds.values()
    assert refund.payment_id == second["razorpayPaymentId"]
    verify(client, me, booking["id"], second)  # and only once
    assert len(gateway.refunds) == 1


# Cancelling a paid booking


def test_free_cancellation_refunds_everything(
    client: TestClient, docs: MemoryDocuments, notifications: MemoryNotifications
) -> None:
    uid, me = account(client)
    booking = paid_booking(client, me)
    preview = client.get(f"{BOOKINGS}/{booking['id']}/cancellation", headers=me).json()
    assert preview == {"cancellation": {"allowed": True, "refundAmount": 30000, "penalty": 0}}

    cancelled = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me).json()["booking"]
    assert (cancelled["status"], cancelled["refundStatus"], cancelled["refundAmount"]) == (
        "cancelled",
        "refunded",
        30000,
    )
    assert night(docs, "2026-12-20")["booked"] == 0
    assert titles(notifications, uid)[:2] == ["Refund sent", "Booking cancelled"]
    again = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "cannot_cancel")


def test_late_cancellation_keeps_one_night(client: TestClient, clock: Clock) -> None:
    _, me = account(client)
    booking = paid_booking(client, me)
    # Check-in is 20 December at 14:00 in India; 47 hours before is inside 48.
    clock.now = clock.now.replace(day=18, hour=11, minute=30)  # 17:00 in India
    preview = client.get(f"{BOOKINGS}/{booking['id']}/cancellation", headers=me).json()
    assert preview["cancellation"]["refundAmount"] == 20000
    assert preview["cancellation"]["penalty"] == 10000

    clock.now = clock.now.replace(day=20, hour=9)  # 14:30 in India: the stay has begun
    preview = client.get(f"{BOOKINGS}/{booking['id']}/cancellation", headers=me).json()
    assert preview["cancellation"]["allowed"] is False
    response = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "cannot_cancel")


def test_non_refundable_cancels_without_refund(client: TestClient, gateway: MockGateway) -> None:
    _, me = account(client)
    booking = paid_booking(
        client, me, roomId="rm_cliff_villa", checkIn="2026-12-14", checkOut="2026-12-15"
    )
    cancelled = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me).json()["booking"]
    assert (cancelled["status"], cancelled["refundStatus"], cancelled["refundAmount"]) == (
        "cancelled",
        "none",
        0,
    )
    assert gateway.refunds == {}


def test_refunds_survive_an_outage_and_finish_by_webhook(
    client: TestClient,
    docs: MemoryDocuments,
    gateway: MockGateway,
    notifications: MemoryNotifications,
    clock: Clock,
) -> None:
    _, me = account(client)
    booking = paid_booking(client, me)
    gateway.down = True
    cancelled = client.post(f"{BOOKINGS}/{booking['id']}/cancel", headers=me).json()["booking"]
    assert cancelled["refundStatus"] == "processing"

    # Back up, the provider takes a while: the jobs send the refund once.
    gateway.down, gateway.refund_status = False, "pending"
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    asyncio.run(run_jobs(docs, gateway, notifications, clock.now))
    [refund] = gateway.refunds.values()
    record = asyncio.run(store.get_booking(docs, booking["id"]))
    assert record is not None and record.refund_id == refund.id

    event = {
        "event": "refund.processed",
        "payload": {
            "refund": {
                "entity": {
                    "id": refund.id,
                    "payment_id": refund.payment_id,
                    "amount": refund.amount_paise,
                    "status": "processed",
                    "receipt": refund.receipt,
                }
            }
        },
    }
    assert webhook(client, gateway, event).status_code == 200
    done = client.get(f"{BOOKINGS}/{booking['id']}", headers=me).json()["booking"]
    assert (done["refundStatus"], done["refundAmount"]) == ("refunded", 30000)


async def test_refunds_never_exceed_the_payment(docs: MemoryDocuments) -> None:
    record = make_booking("u1", "b1", date(2026, 12, 20), date(2026, 12, 21), paid_paise=100)
    await store.save_booking(docs, record)
    try:
        await store.update_booking(docs, "b1", refunded_paise=200)
    except ValueError:
        pass
    else:
        raise AssertionError("refund over the payment was accepted")
    try:
        await store.cancel_paid(docs, "b1", refund_paise=200, now=record.created_at, note="x")
    except ValueError:
        pass
    else:
        raise AssertionError("refund over the payment was accepted")


# Endpoints that must stay closed


def test_jobs_endpoint_needs_its_token(client: TestClient) -> None:
    assert client.post("/api/v1/internal/jobs/run").status_code == 404
    assert (
        client.post("/api/v1/internal/jobs/run", headers={"X-Jobs-Token": "x"}).status_code == 404
    )


def test_mock_pay_only_knows_real_orders(client: TestClient) -> None:
    assert client.post("/api/v1/dev/payments/order_nope/pay").status_code == 404


# The Razorpay adapter, against a fake Razorpay


async def test_razorpay_adapter() -> None:
    seen: list[httpx.Request] = []

    def fake(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/v1/orders":
            body = json.loads(request.content)
            return httpx.Response(200, json={"id": "order_1", **body})
        if request.url.path == "/v1/payments/pay_1":
            return httpx.Response(
                200,
                json={
                    "id": "pay_1",
                    "order_id": "order_1",
                    "amount": 500,
                    "currency": "INR",
                    "status": "captured",
                },
            )
        if request.url.path == "/v1/payments/pay_1/refund":
            return httpx.Response(
                200,
                json={
                    "id": "rfnd_1",
                    "payment_id": "pay_1",
                    "amount": 500,
                    "status": "processed",
                    "receipt": "r",
                },
            )
        return httpx.Response(400, json={"error": {"description": "bad"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as http:
        gateway = RazorpayGateway("rzp_test_key", "secret", "hook-secret", http=http)
        order = await gateway.create_order(500, receipt="bkg_1", notes={"booking_id": "bkg_1"})
        assert (order.id, order.amount_paise, order.currency) == ("order_1", 500, "INR")
        sent = json.loads(seen[0].content)
        assert sent == {
            "amount": 500,
            "currency": "INR",
            "receipt": "bkg_1",
            "notes": {"booking_id": "bkg_1"},
        }
        assert seen[0].headers["authorization"].startswith("Basic ")
        payment = await gateway.fetch_payment("pay_1")
        assert (payment.order_id, payment.status) == ("order_1", "captured")
        refund = await gateway.refund("pay_1", 500, receipt="r", notes={})
        assert refund.status == "processed"
        try:
            await gateway.fetch_refund("rfnd_x")
        except GatewayError:
            pass
        else:
            raise AssertionError("an error answer was accepted")

    # Signatures: HMAC-SHA256 of "order|payment" with the key secret; webhooks over the
    # raw body with the webhook secret.
    good = hmac_hex("secret", b"order_1|pay_1")
    assert gateway.checkout_signature_ok("order_1", "pay_1", good)
    assert not gateway.checkout_signature_ok("order_1", "pay_2", good)
    assert gateway.webhook_signature_ok(b'{"a":1}', hmac_hex("hook-secret", b'{"a":1}'))
    assert not gateway.webhook_signature_ok(b'{"a":2}', hmac_hex("hook-secret", b'{"a":1}'))
