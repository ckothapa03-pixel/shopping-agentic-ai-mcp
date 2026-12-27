"""Owner-scoped conversational API. No private shopping tools or autonomous writes."""
import asyncio
import json
import logging
import os
import secrets
import time
from contextlib import closing
from fastapi import APIRouter, HTTPException, Request, Response
from app.schemas import models
from app.core import sessions
from app.ai.agents.gemini_config import gemini_api_key
from app.repositories import database, products

router=APIRouter(prefix="/api/v1/chat")
logger=logging.getLogger("shopwise.chat")
COOKIE="shopwise_guest_chat"
GUEST_TTL=86400
MAX_MESSAGES=16
# Bound concurrent provider operations in this single-process local launcher.
capacity=asyncio.Semaphore(3)


def chat_status():
    if not gemini_api_key():
        return {"available":False,"message":"Configure GEMINI_API_KEY in backend/.env and restart the backend."}
    try:
        from app.ai.agents.chat_runtime import _respond_with_agent
    except ImportError:
        return {"available":False,"message":"Install backend/requirements-ai.txt and restart the backend."}
    return {"available":True,"message":"AI assistant is configured. Provider availability is checked on each message."}


@router.get("/status")
def status():
    return chat_status()


def owner(request, response):
    if request.cookies.get(sessions.COOKIE):
        return "account:"+sessions.principal(request)["user_id"]
    token=request.cookies.get(COOKIE)
    if not token or len(token)!=43 or not all(c.isascii() and (c.isalnum() or c in "-_") for c in token):
        token=secrets.token_urlsafe(32)
        response.set_cookie(COOKIE,token,max_age=GUEST_TTL,httponly=True,samesite="strict",
                            secure=os.getenv("SHOPWISE_COOKIE_SECURE")=="true",path="/")
    return "guest:"+sessions.digest(token)


def load(key):
    with closing(database.connect_readonly(database.get_account_database_path())) as conn:
        row=conn.execute("SELECT * FROM v3_chats WHERE owner=?",(key,)).fetchone()
    if not row:
        return [],0
    if key.startswith("guest:") and row["updated_at"]<int(time.time())-GUEST_TTL:
        return [],row["version"]
    return json.loads(row["messages_json"]),row["version"]


def save(key,messages,version):
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.execute("BEGIN IMMEDIATE")
        prev=conn.execute("SELECT version FROM v3_chats WHERE owner=?",(key,)).fetchone()
        if (prev["version"] if prev else 0)!=version:
            raise HTTPException(409,"Conversation changed. Reopen the chat and try again.")
        conn.execute("""INSERT INTO v3_chats(owner,messages_json,updated_at,version) VALUES(?,?,?,?)
            ON CONFLICT(owner) DO UPDATE SET messages_json=excluded.messages_json,updated_at=excluded.updated_at,version=excluded.version""",
            (key,json.dumps(messages,ensure_ascii=False),int(time.time()),version+1))
        # Keep clear markers for ongoing guest requests until their cookie expires.
        conn.execute("DELETE FROM v3_chats WHERE owner LIKE 'guest:%' AND updated_at<? AND owner!=?",(int(time.time())-2*GUEST_TTL,key))
        conn.commit()


def clean_legacy_message(m):
    # Existing stored chats may contain raw catalog dumps. Preserve stored history,
    # but do not render old unverified cards or send the dumps back to Gemini.
    if m.get("role")=="assistant" and "recommendations" not in m:
        text=m.get("text","").split("Catalog results from shopping.db:",1)[0].strip()
        return {**m,"text":text or "This older result is no longer shown. Ask again for updated recommendations.","product_ids":[]}
    return m

def display(messages):
    result=[]
    for raw in messages:
        m=clean_legacy_message(raw)
        recommended=m.get("recommendations",[])
        ids=[r["product_id"] for r in recommended]
        rows={p["id"]:p for p in products.get_products_by_ids(ids)} if ids else {}
        cards=[{**rows[r["product_id"]],"reason":r["reason"]} for r in recommended if r["product_id"] in rows]
        result.append({**m,"products":cards})
    return result


@router.get("")
def history(request:Request,response:Response):
    key=owner(request,response)
    return {"messages":display(load(key)[0])}


@router.delete("")
def clear(request:Request,response:Response):
    key=owner(request,response)
    sessions.rate_limit("chat-clear:"+key,30)
    save(key,[],load(key)[1])
    return {"messages":[]}


async def answer(message,history,collector):
    from app.ai.agents.chat_runtime import _respond_with_agent
    return await _respond_with_agent(message,history,product_results=collector,user_id=None)


@router.post("/message")
async def message(data:models.ChatMessage,request:Request,response:Response):
    key=owner(request,response)
    if not chat_status()["available"]:
        raise HTTPException(503,chat_status()["message"])
    peer=request.client.host if request.client else "unknown"
    sessions.rate_limit("chat-ip:"+peer,30)
    sessions.rate_limit("chat-owner:"+key,12)
    previous,version=load(key)
    # Only plain conversation turns, never tool call remnants or account records.
    history=[{"type":"user_input" if m["role"]=="user" else "model_output",
              "content":[{"type":"text","text":m["text"]}]} for m in map(clean_legacy_message,previous[-6:])]
    collector=[]
    try:
        if capacity.locked():
            raise HTTPException(503,"Assistant is busy. Please try again shortly.")
        async with capacity:
            result=await asyncio.wait_for(answer(data.message,history,collector),timeout=120)
        if not isinstance(result,str) or not result.strip():
            raise RuntimeError("Empty assistant answer")
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Assistant request failed: %s",type(exc).__name__)
        raise HTTPException(503,"The AI service is unavailable. Check Gemini configuration, model access or quota and retry.") from None
    selections={}
    for p in collector:
        if isinstance(p,dict) and type(p.get("id")) is int and p["id"]>0 and p["id"] not in selections:
            selections[p["id"]]=str(p.get("reason") or p.get("description") or "Matches your request.")[:420]
        if len(selections)>=5:break
    ids=set(p["id"] for p in products.get_products_by_ids(list(selections))) if selections else set()
    recommendations=[{"product_id":pid,"reason":reason} for pid,reason in selections.items() if pid in ids]
    updated=(previous+[{"role":"user","text":data.message,"product_ids":[]},
                       {"role":"assistant","text":result[:1000],"product_ids":[r["product_id"] for r in recommendations],"recommendations":recommendations}])[-MAX_MESSAGES:]
    save(key,updated,version)
    return {"messages":display(updated)}
