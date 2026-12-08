"""Razorpay, through its REST API (https://razorpay.com/docs/api/).

Needs RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET and RAZORPAY_WEBHOOK_SECRET. Test-mode keys
take no real money. Not yet tried against Razorpay itself: the tests use a fake server.
"""

from typing import Any

import httpx

from app.integrations.payments.gateway import (
    GatewayError,
    GatewayOrder,
    GatewayPayment,
    GatewayRefund,
    signature_matches,
)

API = "https://api.razorpay.com/v1"
TIMEOUT_SECONDS = 15.0


def _payment(data: dict[str, Any]) -> GatewayPayment:
    return GatewayPayment(
        id=data["id"],
        order_id=data.get("order_id"),
        amount_paise=int(data["amount"]),
        currency=data.get("currency", "INR"),
        status=data["status"],
    )


def _refund(data: dict[str, Any]) -> GatewayRefund:
    return GatewayRefund(
        id=data["id"],
        payment_id=data["payment_id"],
        amount_paise=int(data["amount"]),
        status=data["status"],
        receipt=data.get("receipt"),
    )


class RazorpayGateway:
    name = "razorpay"

    def __init__(
        self,
        key_id: str,
        key_secret: str,
        webhook_secret: str,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self.key_id = key_id
        self._secret = key_secret
        self._webhook_secret = webhook_secret
        self._http = http or httpx.AsyncClient(timeout=TIMEOUT_SECONDS)

    async def _call(self, method: str, path: str, json: dict[str, Any] | None = None) -> Any:
        try:
            response = await self._http.request(
                method, API + path, json=json, auth=(self.key_id, self._secret)
            )
        except httpx.HTTPError as exc:
            raise GatewayError(f"Razorpay unreachable: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            # The body names the problem; it never holds card details.
            raise GatewayError(f"Razorpay {response.status_code}: {response.text[:300]}")
        return response.json()

    async def create_order(
        self, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayOrder:
        data = await self._call(
            "POST",
            "/orders",
            {"amount": amount_paise, "currency": "INR", "receipt": receipt, "notes": notes},
        )
        return GatewayOrder(data["id"], int(data["amount"]), data["currency"])

    async def fetch_payment(self, payment_id: str) -> GatewayPayment:
        return _payment(await self._call("GET", f"/payments/{payment_id}"))

    async def order_payments(self, order_id: str) -> list[GatewayPayment]:
        data = await self._call("GET", f"/orders/{order_id}/payments")
        return [_payment(item) for item in data.get("items", [])]

    async def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment:
        data = await self._call(
            "POST", f"/payments/{payment_id}/capture", {"amount": amount_paise, "currency": "INR"}
        )
        return _payment(data)

    async def refund(
        self, payment_id: str, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayRefund:
        data = await self._call(
            "POST",
            f"/payments/{payment_id}/refund",
            {"amount": amount_paise, "receipt": receipt, "notes": notes},
        )
        return _refund(data)

    async def payment_refunds(self, payment_id: str) -> list[GatewayRefund]:
        data = await self._call("GET", f"/payments/{payment_id}/refunds")
        return [_refund(item) for item in data.get("items", [])]

    async def fetch_refund(self, refund_id: str) -> GatewayRefund:
        return _refund(await self._call("GET", f"/refunds/{refund_id}"))

    def checkout_signature_ok(self, order_id: str, payment_id: str, signature: str) -> bool:
        return signature_matches(self._secret, f"{order_id}|{payment_id}".encode(), signature)

    def webhook_signature_ok(self, body: bytes, signature: str) -> bool:
        return signature_matches(self._webhook_secret, body, signature)
