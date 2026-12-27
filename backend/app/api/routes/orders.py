"""Checkout and order HTTP endpoints."""

from typing import Annotated
from fastapi import APIRouter, HTTPException, Query
from app.api.dependencies import User
from app.schemas import models
from app.domains.commerce import order_repository as orders
from app.domains.commerce import coupons
from app.domains.commerce import checkout


router = APIRouter()


@router.post("/api/v1/checkout/review")
def review(data: models.Quote, user: User):
    return checkout.review(user["user_id"], data.address_id, data.coupon_code)


@router.post("/api/v1/checkout/confirm")
def confirm(data: models.Confirm, user: User):
    return checkout.confirm(user["user_id"], data.token)


@router.get("/api/v1/orders")
def list_orders(
    user: User,
    status: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    return orders.list_orders(user["user_id"], status, limit, offset)


@router.get("/api/v1/orders/{order_id}")
def order(order_id: int, user: User):
    result = orders.get_order(user["user_id"], order_id)
    if result is None:
        raise HTTPException(404, "Order not found.")
    return result


@router.post("/api/v1/orders/{order_id}/cancel")
def cancel(order_id: int, user: User):
    return orders.cancel_order(user["user_id"], order_id)


@router.get("/api/v1/coupons", response_model=list[models.CouponOffer])
def available_coupons():
    return coupons.available_coupons()
