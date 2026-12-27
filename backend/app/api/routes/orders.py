from typing import Annotated, Literal
import os
from fastapi import APIRouter, HTTPException, Query, Request, Response
from app.api.dependencies import User, auth_limits, accounts_path
from app.core import sessions
from app.schemas import models
from app.repositories import address_repository as addresses, database, order_repository as orders, products, user_data
from app.services import authentication as auth, checkout, email_codes, guest

router=APIRouter()


@router.post("/api/v1/checkout/review")
def review(data:models.Quote,user:User):
    return checkout.review(user["user_id"],data.address_id,data.coupon_code)


@router.post("/api/v1/checkout/confirm")
def confirm(data:models.Confirm,user:User):
    return checkout.confirm(user["user_id"],data.token)


@router.get("/api/v1/orders")
def list_orders(user:User,status:Annotated[str|None,Query(max_length=40)]=None,
    limit:Annotated[int,Query(ge=1,le=100)]=20,offset:Annotated[int,Query(ge=0,le=100000)]=0):
    return orders.list_orders(user["user_id"],status,limit,offset)


@router.get("/api/v1/orders/{order_id}")
def order(order_id:int,user:User):
    result=orders.get_order(user["user_id"],order_id)
    if result is None:
        raise HTTPException(404,"Order not found.")
    return result


@router.post("/api/v1/orders/{order_id}/cancel")
def cancel(order_id:int,user:User):
    return orders.cancel_order(user["user_id"],order_id)

