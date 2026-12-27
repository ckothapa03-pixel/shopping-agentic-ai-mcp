"""Integration tests: isolated databases, fake email/provider, real MCP subprocess."""
import asyncio
from contextlib import ExitStack, closing
from pathlib import Path
import importlib.util
import os
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.api import chat
from app.migrations import schema
from app.core import sessions
from app.api.main import app
from app.repositories import database, schema as legacy_schema
from app.services import email_delivery, authentication as auth
from tests.database_fixture import create_shopwise_databases
from tests.test_api import HEADER,PASSWORD,ADDRESS


def ai_sdk_present():
    try:
        return importlib.util.find_spec("google.genai") is not None and importlib.util.find_spec("mcp") is not None
    except ModuleNotFoundError:
        return False

class Milestone03(unittest.TestCase):
    def setUp(self):
        self.shop,self.accounts=create_shopwise_databases(self)
        stack=ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(database,"DB_PATH",self.shop))
        stack.enter_context(patch.object(legacy_schema,"DB_PATH",self.shop))
        stack.enter_context(patch.dict(os.environ,{"SHOPWISE_DB_PATH":str(self.shop),"SHOPPING_AUTH_DB":str(self.accounts),"SHOPWISE_ENV":"development","GEMINI_API_KEY":""}))
        schema.initialize()
        self.a=stack.enter_context(TestClient(app,headers=HEADER))
        self.b=stack.enter_context(TestClient(app,headers=HEADER))
        self.email="m3@example.com"; self.other="other@example.com"
        self.sent=[]
        stack.enter_context(patch.object(email_delivery,"validate_smtp_configuration"))
        stack.enter_context(patch.object(email_delivery,"send_account_otp",side_effect=lambda e,c,p:self.sent.append((e,c,p))))
    def req(self,client,method,path,body=None,status=200):
        res=client.request(method,"/api/v1"+path,json=body)
        self.assertEqual(res.status_code,status,res.text)
        return res.json()
    def login(self,c,email):
        self.req(c,"POST","/auth/register",{"email":email,"password":PASSWORD,"full_name":"Fixture Shopper"},201)
        return self.req(c,"POST","/auth/login",{"email":email,"password":PASSWORD})
    def verify(self):
        self.req(self.a,"POST","/account/email/verification/request")
        code=self.sent[-1][1]
        self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":code})
        return code
    def test_verify_and_passwordless_login_single_use(self):
        self.login(self.a,self.email)
        self.assertFalse(self.req(self.a,"GET","/account/email/status")["verified"])
        self.req(self.b,"POST","/auth/otp/request",{"email":self.email})
        self.assertEqual(self.sent,[])
        code=self.verify()
        self.assertTrue(self.req(self.a,"GET","/account/email/status")["verified"])
        self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":code},400)
        self.req(self.a,"POST","/auth/logout")
        self.req(self.a,"POST","/auth/otp/request",{"email":self.email})
        email,code,purpose=self.sent[-1];self.assertEqual(purpose,"login")
        r=self.a.post("/api/v1/auth/otp/confirm",json={"email":email,"otp_code":code})
        self.assertEqual(r.status_code,200,r.text);self.assertIn("HttpOnly",r.headers["set-cookie"])
        self.req(self.b,"POST","/auth/otp/confirm",{"email":email,"otp_code":code},400)
        self.assertEqual(self.req(self.a,"GET","/account")["email"],email)
    def test_attempts_expiry_and_purpose(self):
        self.login(self.a,self.email)
        self.req(self.a,"POST","/account/email/verification/request")
        actual=self.sent[-1][1]
        wrong="000000" if actual!="000000" else "000001"
        self.req(self.b,"POST","/auth/otp/confirm",{"email":self.email,"otp_code":actual},400)
        for _ in range(5):
            self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":wrong},400)
        self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":actual},429)
        with closing(sqlite3.connect(self.accounts)) as conn:
            self.assertEqual(conn.execute("SELECT attempts FROM v3_email_codes").fetchone()[0],5)
            conn.execute("DELETE FROM v2_rate_limits");conn.commit()
        self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":actual},400)
        self.req(self.a,"POST","/account/email/verification/request")
        with closing(sqlite3.connect(self.accounts)) as conn:
            conn.execute("UPDATE v3_email_codes SET expires_at=0");conn.commit()
        self.req(self.a,"POST","/account/email/verification/confirm",{"otp_code":self.sent[-1][1]},400)
    def test_email_failure_and_secretless_status(self):
        self.login(self.a,self.email)
        with patch.object(email_delivery,"send_account_otp",side_effect=email_delivery.EmailDeliveryError("private error")):
            self.req(self.a,"POST","/account/email/verification/request",status=503)
        with closing(sqlite3.connect(self.accounts)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM v3_email_codes").fetchone()[0],0)
        self.assertFalse(self.req(self.a,"GET","/chat/status")["available"])
        self.req(self.a,"POST","/chat/message",{"message":"Show a mouse"},503)
    def test_guest_stock_and_idempotence(self):
        a=self.login(self.a,self.email);self.login(self.b,self.other)
        self.req(self.a,"PUT","/cart/1",{"quantity":8})
        payload={"merge_id":"test-guest-merge-identifier","items":[{"product_id":1,"quantity":5},{"product_id":9999,"quantity":1}],"wishlist":[2]}
        result=self.req(self.a,"POST","/cart/merge",payload)
        self.assertEqual(result["cart"][0]["quantity"],10);self.assertEqual(result["adjustments"],2)
        self.assertEqual(result["wishlist"][0]["id"],2)
        self.assertEqual(self.req(self.a,"POST","/cart/merge",payload)["cart"][0]["quantity"],10)
        self.req(self.b,"POST","/cart/merge",payload,409)
        self.assertEqual(self.req(self.b,"GET","/cart"),[])
        self.assertEqual(self.req(self.b,"GET","/wishlist"),[])
    def test_historical_order_snapshot(self):
        self.login(self.a,self.email)
        addr=self.req(self.a,"POST","/addresses",ADDRESS,201)
        self.req(self.a,"PUT","/cart/1",{"quantity":2})
        quote=self.req(self.a,"POST","/checkout/review",{"address_id":addr["id"]})
        oid=self.req(self.a,"POST","/checkout/confirm",{"token":quote["token"]})["order_id"]
        self.req(self.a,"PUT","/addresses/"+str(addr["id"]),{**ADDRESS,"line1":"New address"})
        with closing(sqlite3.connect(self.shop)) as conn:
            conn.execute("UPDATE products SET name='New name' WHERE id=1");conn.commit()
        order=self.req(self.a,"GET","/orders/"+str(oid))
        self.assertTrue(order["historical_snapshot"]);self.assertEqual(order["address"]["line1"],ADDRESS["line1"])
        self.assertEqual(order["items"][0]["name"],"Wireless Mouse")
    def test_chat_owner_cookie_clear_and_catalog_cards(self):
        async def fake(message,history,collector):
            collector.extend([{"id":1},{"id":999999}])
            return "Fixture result"
        with patch.object(chat,"chat_status",return_value={"available":True,"message":"test"}),patch.object(chat,"answer",side_effect=fake):
            self.req(self.a,"GET","/chat");self.req(self.b,"GET","/chat")
            result=self.req(self.a,"POST","/chat/message",{"message":"Show mice"})
            self.assertEqual(result["messages"][-1]["products"][0]["id"],1)
            self.assertEqual(len(result["messages"][-1]["products"]),1)
            self.assertEqual(self.req(self.b,"GET","/chat")["messages"],[])
            self.login(self.a,self.email)
            self.assertEqual(self.req(self.a,"GET","/chat")["messages"],[])
            self.req(self.a,"POST","/chat/message",{"message":"Account chat"})
            self.req(self.a,"POST","/auth/logout")
            self.assertEqual(self.req(self.a,"GET","/chat")["messages"][0]["text"],"Show mice")
            self.req(self.a,"DELETE","/chat")
            self.assertEqual(self.req(self.a,"GET","/chat")["messages"],[])
    @unittest.skipUnless(ai_sdk_present(),"Optional AI SDK not installed")
    def test_actual_mcp_pipeline_no_network(self):
        from app.ai.agents.chat_runtime import _respond_with_client
        class Step(SimpleNamespace):
            def model_dump(self,**kw):return vars(self)
        async def run():
            call=Step(type="function_call",name="search_products",arguments={"search_term":"mouse","max_price":1000,"in_stock":True},id="mock_call")
            create=AsyncMock(side_effect=[SimpleNamespace(steps=[call],output_text=""),SimpleNamespace(steps=[],output_text='{"message":"Matching mouse","recommendations":[{"product_id":1,"reason":"Wireless mouse matches your request."}]}')])
            client=SimpleNamespace(interactions=SimpleNamespace(create=create))
            collector=[]
            reply=await _respond_with_client(client,"Find a mouse under 1000 rupees","fake-model",[],collector,None,None,None,None)
            self.assertIn("Matching mouse",reply)
            self.assertEqual(collector[0]["id"],1)
            tools=create.call_args_list[0].kwargs["tools"]
            self.assertTrue(any(x["name"]=="search_products" for x in tools))
            self.assertFalse(any(x["name"]=="create_checkout_order" for x in tools))
            self.assertIn("Wireless Mouse",str(create.call_args_list[1].kwargs["history"] if "history" in create.call_args_list[1].kwargs else create.call_args_list[1].kwargs["input"]))
        asyncio.run(run())
