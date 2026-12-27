"""API integration tests against isolated, disposable SQLite fixtures."""
from contextlib import ExitStack, closing
from pathlib import Path
import os
import sqlite3
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from app.migrations import schema
from app.core import sessions
from app.api.main import app
from app.repositories import database
from app.repositories import schema as legacy_schema
from tests.database_fixture import create_shopwise_databases

HEADER = {"X-Shopwise-Request":"1"}
PASSWORD = "Test-password-123!"
ADDRESS = {"label":"Home","line1":"Test Lane","city":"Pune","state":"Maharashtra","pincode":"411001","is_default":True}

class CommerceAPI(unittest.TestCase):
    def setUp(self):
        self.shop,self.accounts=create_shopwise_databases(self)
        stack=ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(database,"DB_PATH",self.shop))
        stack.enter_context(patch.object(legacy_schema,"DB_PATH",self.shop))
        stack.enter_context(patch.dict(os.environ,{"SHOPWISE_DB_PATH":str(self.shop),"SHOPPING_AUTH_DB":str(self.accounts),"SHOPWISE_ENV":"development","SHOPWISE_COOKIE_SECURE":"false"}))
        schema.initialize()
        self.a=stack.enter_context(TestClient(app,headers=HEADER))
        self.b=stack.enter_context(TestClient(app,headers=HEADER))
        self.email=f"{uuid4().hex}@example.com"
        self.other=f"{uuid4().hex}@example.com"

    def sign_in(self,client,email):
        response=client.post("/api/v1/auth/register",json={"email":email,"password":PASSWORD,"full_name":"Fixture Shopper"})
        self.assertEqual(response.status_code,201,response.text)
        response=client.post("/api/v1/auth/login",json={"email":email,"password":PASSWORD})
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn("HttpOnly",response.headers["set-cookie"])
        return response.json()

    def prepare(self):
        self.sign_in(self.a,self.email)
        response=self.a.post("/api/v1/addresses",json=ADDRESS)
        self.assertEqual(response.status_code,201,response.text)
        aid=response.json()["id"]
        response=self.a.put("/api/v1/cart/1",json={"quantity":2})
        self.assertEqual(response.status_code,200,response.text)
        response=self.a.post("/api/v1/checkout/review",json={"address_id":aid})
        self.assertEqual(response.status_code,200,response.text)
        return aid,response.json()["token"]

    def test_catalog_and_health(self):
        self.assertEqual(self.a.get("/health").status_code,200)
        self.assertEqual(self.a.get("/ready").status_code,200)
        response=self.a.get("/api/v1/catalog",params={"q":"mouse","in_stock":True,"limit":1})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["items"][0]["id"],1)
        for path in ["facets","1","1/similar"]:
            self.assertEqual(self.a.get("/api/v1/catalog/"+path).status_code,200)
        self.assertEqual(self.a.post("/api/v1/catalog/compare",json={"product_ids":[1,2]}).status_code,200)
        self.assertEqual(self.a.get("/api/v1/catalog/999999").status_code,404)
        self.assertEqual(self.a.get("/api/v1/catalog?limit=0").status_code,422)

    def test_auth_cookie_logout_and_header(self):
        self.assertEqual(self.a.get("/api/v1/cart").status_code,401)
        self.sign_in(self.a,self.email)
        self.assertEqual(self.a.get("/api/v1/account").json()["email"],self.email)
        token=self.a.cookies.get(sessions.COOKIE)
        self.a.headers.pop("X-Shopwise-Request")
        self.assertEqual(self.a.put("/api/v1/cart/1",json={"quantity":2}).status_code,403)
        self.a.headers.update(HEADER)
        self.assertEqual(self.a.post("/api/v1/auth/logout").status_code,200)
        self.b.cookies.set(sessions.COOKIE,token)
        self.assertEqual(self.b.get("/api/v1/account").status_code,401)

    def test_isolation_checkout_replay_and_cancel(self):
        aid,token=self.prepare()
        self.sign_in(self.b,self.other)
        self.assertEqual(self.b.get("/api/v1/cart").json(),[])
        self.assertEqual(self.b.get("/api/v1/addresses").json(),[])
        self.assertNotEqual(self.b.post("/api/v1/checkout/review",json={"address_id":aid}).status_code,200)
        self.assertNotEqual(self.b.post("/api/v1/checkout/confirm",json={"token":token}).status_code,200)
        first=self.a.post("/api/v1/checkout/confirm",json={"token":token})
        self.assertEqual(first.status_code,200,first.text)
        order_id=first.json()["order_id"]
        self.assertEqual(self.a.get("/api/v1/cart").json(),[])
        self.assertEqual(self.a.get("/api/v1/catalog/1").json()["stock"],8)
        self.assertEqual(self.a.put("/api/v1/cart/1",json={"quantity":1}).status_code,200)
        replay=self.a.post("/api/v1/checkout/confirm",json={"token":token})
        self.assertEqual(replay.json()["order_id"],order_id)
        self.assertEqual(len(self.a.get("/api/v1/orders").json()),1)
        self.assertEqual(self.a.get("/api/v1/cart").json()[0]["quantity"],1)
        self.assertEqual(self.b.get(f"/api/v1/orders/{order_id}").status_code,404)
        self.assertEqual(self.b.post(f"/api/v1/orders/{order_id}/cancel").status_code,403)
        self.assertEqual(self.a.get(f"/api/v1/orders/{order_id}").status_code,200)
        self.assertEqual(self.a.post(f"/api/v1/orders/{order_id}/cancel").status_code,200)
        self.assertEqual(self.a.get("/api/v1/catalog/1").json()["stock"],10)
        self.assertEqual(self.a.post(f"/api/v1/orders/{order_id}/cancel").status_code,400)

    def test_stale_quote_and_payment_override(self):
        aid,token=self.prepare()
        self.assertEqual(self.a.post("/api/v1/checkout/confirm",json={"token":token,"payment_method":"UPI"}).status_code,422)
        with closing(sqlite3.connect(self.shop)) as c:
            c.execute("UPDATE products SET price=price+1 WHERE id=1")
            c.commit()
        self.assertEqual(self.a.post("/api/v1/checkout/confirm",json={"token":token}).status_code,400)
        response=self.a.post("/api/v1/checkout/review",json={"address_id":aid})
        token=response.json()["token"]
        self.assertEqual(self.a.put(f"/api/v1/addresses/{aid}",json={**ADDRESS,"line1":"Changed"}).status_code,200)
        self.assertEqual(self.a.post("/api/v1/checkout/confirm",json={"token":token}).status_code,400)
        self.assertEqual(self.a.get("/api/v1/orders").json(),[])

    def test_password_reset_and_session_revocation(self):
        self.sign_in(self.a,self.email)
        with patch("app.services.authentication.validate_smtp_configuration"), patch("app.services.authentication.send_password_reset_otp") as send:
            response=self.a.post("/api/v1/auth/password/reset/request",json={"email":self.email})
            self.assertEqual(response.status_code,200,response.text)
            otp=send.call_args.args[1]
        new="New-password-234!"
        response=self.a.post("/api/v1/auth/password/reset/confirm",json={"email":self.email,"otp_code":otp,"new_password":new})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.a.get("/api/v1/account").status_code,401)
        self.assertEqual(self.a.post("/api/v1/auth/password/reset/confirm",json={"email":self.email,"otp_code":otp,"new_password":new}).status_code,400)
        self.assertEqual(self.a.post("/api/v1/auth/login",json={"email":self.email,"password":new}).status_code,200)

    def test_password_change_revokes_other_sessions_and_rotates_version(self):
        self.sign_in(self.a,self.email)
        self.assertEqual(self.b.post("/api/v1/auth/login",json={"email":self.email,"password":PASSWORD}).status_code,200)
        with closing(sqlite3.connect(self.accounts)) as conn:
            before=conn.execute("SELECT password_salt FROM accounts WHERE email=?",(self.email,)).fetchone()[0]
            version=conn.execute("SELECT credential_version FROM v2_sessions WHERE email=?",(self.email,)).fetchone()[0]
            self.assertEqual(version,"salt-v1:"+before.hex())
        new="New-password-234!"
        response=self.a.post("/api/v1/account/password",json={"current_password":PASSWORD,"new_password":new})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.b.get("/api/v1/account").status_code,401)
        with closing(sqlite3.connect(self.accounts)) as conn:
            after=conn.execute("SELECT password_salt FROM accounts WHERE email=?",(self.email,)).fetchone()[0]
            self.assertNotEqual(before,after)
        self.assertEqual(self.b.post("/api/v1/auth/login",json={"email":self.email,"password":new}).status_code,200)
    def test_profile_wishlist_and_validation(self):
        self.sign_in(self.a,self.email)
        self.assertEqual(self.a.patch("/api/v1/account",json={"full_name":"New Name"}).status_code,200)
        self.assertEqual(self.a.get("/api/v1/account").json()["full_name"],"New Name")
        self.assertEqual(self.a.put("/api/v1/wishlist/1",json={"saved":True}).status_code,200)
        self.assertEqual(len(self.a.get("/api/v1/wishlist").json()),1)
        self.assertEqual(self.a.put("/api/v1/wishlist/1",json={"saved":False}).status_code,200)
        self.assertEqual(self.a.get("/api/v1/wishlist").json(),[])
        self.assertEqual(self.a.put("/api/v1/cart/1",json={"quantity":True}).status_code,422)
        self.assertEqual(self.a.put("/api/v1/cart/3",json={"quantity":1}).status_code,400)
        self.assertEqual(self.a.post("/api/v1/auth/login",json={"email":self.email,"password":"x"*5000}).json(),{"detail":"Invalid request parameters."})

    def test_persistent_rate_limit(self):
        email=self.email
        for _ in range(3):
            with patch("app.services.authentication.validate_smtp_configuration"):
                self.assertEqual(self.a.post("/api/v1/auth/password/reset/request",json={"email":email}).status_code,200)
        self.assertEqual(self.b.post("/api/v1/auth/password/reset/request",json={"email":email}).status_code,429)
