"""A stand-in payment provider for local runs and tests. No money moves.

It behaves like Razorpay where the backend can tell: orders, payments that are
captured, refunds, and the same signature rules (HMAC-SHA256). The app's debug build
"pays" through `POST /api/v1/dev/payments/{orderId}/pay`, which only exists with this
mock. The server refuses to start with it when APP_ENV=production.
"""

import secrets

from app.integrations.payments.gateway import (
    GatewayError,
    GatewayOrder,
    GatewayPayment,
    GatewayRefund,
    hmac_hex,
    signature_matches,
)


class MockGateway:
    name = "mock"
    key_id = "rzp_test_mock"

    def __init__(self, webhook_secret: str = "mock-webhook-secret") -> None:
        self._secret = secrets.token_hex(16)
        self.webhook_secret = webhook_secret
        self.orders: dict[str, GatewayOrder] = {}
        self.payments: dict[str, GatewayPayment] = {}
        self.refunds: dict[str, GatewayRefund] = {}
        self.refund_status = "processed"  # tests set "pending" or "failed"
        self.down = False  # tests set it to act out an outage

    def _check(self) -> None:
        if self.down:
            raise GatewayError("mock gateway is down")

    async def create_order(
        self, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayOrder:
        self._check()
        order = GatewayOrder(f"order_mock{secrets.token_hex(6)}", amount_paise, "INR")
        self.orders[order.id] = order
        return order

    def pay(
        self, order_id: str, *, capture: bool = True, amount_paise: int | None = None
    ) -> tuple[str, str]:
        """What checkout gives the app on success: a payment ID and its signature."""
        order = self.orders.get(order_id)
        if order is None:
            raise KeyError(order_id)
        payment = GatewayPayment(
            id=f"pay_mock{secrets.token_hex(6)}",
            order_id=order_id,
            amount_paise=order.amount_paise if amount_paise is None else amount_paise,
            currency="INR",
            status="captured" if capture else "authorized",
        )
        self.payments[payment.id] = payment
        return payment.id, hmac_hex(self._secret, f"{order_id}|{payment.id}".encode())

    async def fetch_payment(self, payment_id: str) -> GatewayPayment:
        self._check()
        if payment_id not in self.payments:
            raise GatewayError("no such payment")
        return self.payments[payment_id]

    async def order_payments(self, order_id: str) -> list[GatewayPayment]:
        self._check()
        return [p for p in self.payments.values() if p.order_id == order_id]

    async def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment:
        self._check()
        payment = self.payments[payment_id]
        captured = GatewayPayment(
            payment.id, payment.order_id, payment.amount_paise, payment.currency, "captured"
        )
        self.payments[payment_id] = captured
        return captured

    async def refund(
        self, payment_id: str, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayRefund:
        self._check()
        payment = self.payments[payment_id]
        already = sum(r.amount_paise for r in self.refunds.values() if r.payment_id == payment_id)
        if already + amount_paise > payment.amount_paise:
            raise GatewayError("refund exceeds payment")
        refund = GatewayRefund(
            f"rfnd_mock{secrets.token_hex(6)}",
            payment_id,
            amount_paise,
            self.refund_status,
            receipt,
        )
        self.refunds[refund.id] = refund
        return refund

    async def payment_refunds(self, payment_id: str) -> list[GatewayRefund]:
        self._check()
        return [r for r in self.refunds.values() if r.payment_id == payment_id]

    async def fetch_refund(self, refund_id: str) -> GatewayRefund:
        self._check()
        return self.refunds[refund_id]

    def checkout_signature_ok(self, order_id: str, payment_id: str, signature: str) -> bool:
        return signature_matches(self._secret, f"{order_id}|{payment_id}".encode(), signature)

    def webhook_signature_ok(self, body: bytes, signature: str) -> bool:
        return signature_matches(self.webhook_secret, body, signature)

    def sign_webhook(self, body: bytes) -> str:
        return hmac_hex(self.webhook_secret, body)
