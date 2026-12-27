"""Server-owned checkout review token, atomically recorded with its order."""
from contextlib import closing
from decimal import Decimal
import json
import secrets
import time
from fastapi import HTTPException
from app.domains.commerce import address_repository
from app.domains.commerce import checkout_repository
from app.core import database
from app.domains.commerce import user_data
from app.core.money import money
from app.core.sessions import digest

def review(user_id: str, address_id: int, coupon_code: str | None) -> dict:
    address=address_repository.get_address(user_id,address_id)
    if address is None:
        raise HTTPException(404,"Delivery address not found.")
    rows=user_data.get_cart(user_id)
    if not rows:
        raise ValueError("Cart is empty.")
    snapshot=[]
    subtotal=Decimal("0.00")
    for row in rows:
        product=row["product"]
        quantity=row["quantity"]
        if product is None or quantity<1 or product["stock"]<quantity:
            raise ValueError("Cart contains unavailable stock.")
        price=money(product["price"])
        if price<0:
            raise ValueError("Cart contains an invalid price.")
        snapshot.append([row["product_id"],quantity,str(price)])
        subtotal+=price*quantity
    coupon=(coupon_code or "").strip().upper() or None
    discount=checkout_repository.calculate_coupon_discount(money(subtotal),coupon)
    total=money(subtotal-discount)
    token=secrets.token_urlsafe(32)
    expiry=int(time.time())+600
    with closing(database.get_writable_connection()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM v2_checkout_quotes WHERE expires_at<? AND order_id IS NULL",(int(time.time()),))
        conn.execute("INSERT INTO v2_checkout_quotes (token_hash,user_id,address_id,address_json,coupon_code,cart_json,total,expires_at) VALUES (?,?,?,?,?,?,?,?)",
            (digest(token),user_id,address_id,json.dumps(address,sort_keys=True),coupon,json.dumps(sorted(snapshot)),str(total),expiry))
        conn.commit()
    return {"token":token,"expires_at":expiry,"address":address,"cart":rows,"subtotal":str(money(subtotal)),
        "discount":str(discount),"shipping_fee":"0.00","total":str(total),"payment_method":"COD"}

def confirm(user_id:str,token:str)->dict:
    # The persisted token owns all order inputs; insert and consume share one transaction.
    return checkout_repository.create_order(user_id,1,quote_token=token)
