"""Paying for a booking (v0.5 proposal, section 1.3)."""

from datetime import datetime
from typing import Annotated

from pydantic import Field

from app.schemas.common import ApiModel


class Prefill(ApiModel):
    name: str | None = None
    email: str | None = None
    contact: str | None = None


class PaymentStart(ApiModel):
    """Everything Razorpay Checkout needs. `amountPaise` is in paise, as Razorpay
    expects: pass it straight through."""

    provider: str
    key_id: str
    order_id: str
    amount_paise: int
    currency: str
    booking_id: str
    pay_by: datetime
    prefill: Prefill


class PaymentStartResponse(ApiModel):
    payment: PaymentStart


class VerifyRequest(ApiModel):
    """The three values from Razorpay Checkout's success callback."""

    razorpay_order_id: Annotated[str, Field(min_length=1, max_length=100)]
    razorpay_payment_id: Annotated[str, Field(min_length=1, max_length=100)]
    razorpay_signature: Annotated[str, Field(min_length=1, max_length=200)]


class DevPayment(ApiModel):
    """What Razorpay Checkout would give the app; only from the mock provider."""

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
