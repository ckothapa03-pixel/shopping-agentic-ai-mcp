from typing import Annotated, Literal
import os
from fastapi import APIRouter, HTTPException, Query, Request, Response
from app.api.dependencies import User, auth_limits, accounts_path
from app.core import sessions
from app.schemas import models
from app.repositories import address_repository as addresses, database, order_repository as orders, products, user_data
from app.services import authentication as auth, checkout, email_codes, guest

router=APIRouter()


@router.get("/api/v1/cart")
def cart(user:User):
    return user_data.get_cart(user["user_id"])


@router.put("/api/v1/cart/{product_id}")
def set_cart(product_id:int,data:models.Quantity,user:User):
    user_data.set_cart_quantity(user["user_id"],product_id,data.quantity)
    return cart(user)


@router.delete("/api/v1/cart/{product_id}")
def remove_cart(product_id:int,user:User):
    user_data.remove_cart_item(user["user_id"],product_id)
    return cart(user)


@router.delete("/api/v1/cart")
def clear_cart(user:User):
    user_data.clear_cart(user["user_id"])
    return []


@router.get("/api/v1/wishlist")
def wishlist(user:User):
    return user_data.get_wishlist(user["user_id"])


@router.put("/api/v1/wishlist/{product_id}")
def set_wishlist(product_id:int,data:models.Wishlist,user:User):
    if products.get_product_details(product_id) is None:
        raise HTTPException(404,"Product not found.")
    user_data.set_wishlist(user["user_id"],product_id,data.saved)
    return wishlist(user)


@router.post("/api/v1/cart/merge")
def guest_merge(user:User,data:models.GuestMerge):
    return guest.merge(user["user_id"],data)

