"""The payment provider, behind one interface: Razorpay (`razorpay.py`) for real money,
and a mock (`mock.py`) for local runs and tests, which production refuses.

Card and UPI details never reach this backend: the app pays through the provider's
checkout, and the backend checks the result with the provider itself.
"""

import hashlib
import hmac
from dataclasses import dataclass
from typing import Protocol


class GatewayError(Exception):
    """The provider couldn't be reached, or answered in a way we can't use."""


@dataclass(frozen=True)
class GatewayOrder:
    id: str
    amount_paise: int
    currency: str


@dataclass(frozen=True)
class GatewayPayment:
    id: str
    order_id: str | None
    amount_paise: int
    currency: str
    # created, authorized, captured, refunded or failed
    status: str


@dataclass(frozen=True)
class GatewayRefund:
    id: str
    payment_id: str
    amount_paise: int
    # pending, processed or failed
    status: str
    receipt: str | None = None


class PaymentGateway(Protocol):
    name: str
    key_id: str

    async def create_order(
        self, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayOrder: ...

    async def fetch_payment(self, payment_id: str) -> GatewayPayment: ...

    async def order_payments(self, order_id: str) -> list[GatewayPayment]: ...

    async def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment: ...

    async def refund(
        self, payment_id: str, amount_paise: int, receipt: str, notes: dict[str, str]
    ) -> GatewayRefund: ...

    async def payment_refunds(self, payment_id: str) -> list[GatewayRefund]: ...

    async def fetch_refund(self, refund_id: str) -> GatewayRefund: ...

    def checkout_signature_ok(self, order_id: str, payment_id: str, signature: str) -> bool:
        """The signature the app got from checkout, for this order and payment."""
        ...

    def webhook_signature_ok(self, body: bytes, signature: str) -> bool:
        """The signature on a webhook, over its raw body."""
        ...


def hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def signature_matches(secret: str, message: bytes, signature: str) -> bool:
    return hmac.compare_digest(hmac_hex(secret, message), signature.strip())
