"""Authenticated HTTP endpoints for room availability and bookings."""

from fastapi import APIRouter

router = APIRouter(prefix="/bookings")
