"""Server-stored sessions: opaque tokens, fixed expiry, credential revocation."""
import hashlib
import secrets
import time
from contextlib import closing
from fastapi import HTTPException, Request
from app.repositories import database
from app.services import authentication

COOKIE = "shopwise_session"
SESSION_SECONDS = 12 * 60 * 60

def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def credential_version(row) -> str:
    # Registration, password change and reset each generate a new random salt.
    # Use that public, per-credential identifier, not a hash of credential data.
    # The prefix intentionally invalidates sessions/codes from the older scheme.
    return "salt-v1:" + bytes(row["password_salt"]).hex()

def credential_row(conn, email):
    return conn.execute("SELECT password_salt FROM accounts WHERE email=?", (email,)).fetchone()

def rate_limit(scope: str, maximum: int, duration: int = 600) -> None:
    now = int(time.time())
    key = digest(scope)
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT window_start,attempts FROM v2_rate_limits WHERE scope=?", (key,)).fetchone()
        if row and now < row["window_start"]+duration:
            if row["attempts"] >= maximum:
                raise HTTPException(429, "Too many requests. Try again later.")
            conn.execute("UPDATE v2_rate_limits SET attempts=attempts+1 WHERE scope=?", (key,))
        else:
            conn.execute("INSERT INTO v2_rate_limits VALUES(?,?,1) ON CONFLICT(scope) DO UPDATE SET window_start=excluded.window_start,attempts=1", (key,now))
        # Purge old buckets periodically, without affecting any current 10-minute window.
        if secrets.randbelow(100)==0:
            conn.execute("DELETE FROM v2_rate_limits WHERE window_start<?", (now-86400,))
        conn.commit()

def login(email: str, password: str) -> tuple[str, dict]:
    email = email.strip().lower()
    with closing(database.connect_readonly(database.get_account_database_path())) as conn:
        before = credential_row(conn,email)
    account = authentication.authenticate_account(email,password,db_path=database.get_account_database_path(),shopping_db_path=database.DB_PATH)
    if not account or before is None:
        raise HTTPException(401,"Invalid email or password.")
    token = secrets.token_urlsafe(32)
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.execute("BEGIN IMMEDIATE")
        after = credential_row(conn,email)
        if after is None or credential_version(after)!=credential_version(before):
            raise HTTPException(401,"Credentials changed. Sign in again.")
        now=int(time.time())
        conn.execute("DELETE FROM v2_sessions WHERE expires_at<=?",(now,))
        conn.execute("INSERT INTO v2_sessions VALUES(?,?,?,?)",(digest(token),email,credential_version(after),now+SESSION_SECONDS))
        conn.commit()
    return token, account

def revoke(token: str | None) -> None:
    if token and len(token)<=128:
        with closing(database.connect_writable(database.get_account_database_path())) as conn:
            conn.execute("DELETE FROM v2_sessions WHERE token_hash=?",(digest(token),))
            conn.commit()

def principal(request: Request) -> dict:
    token = request.cookies.get(COOKIE)
    if not token or len(token)>128:
        raise HTTPException(401,"Sign in required.")
    with closing(database.connect_readonly(database.get_account_database_path())) as conn:
        row=conn.execute("SELECT * FROM v2_sessions WHERE token_hash=? AND expires_at>?",(digest(token),int(time.time()))).fetchone()
        credentials=credential_row(conn,row["email"]) if row else None
    if not row or not credentials or row["credential_version"]!=credential_version(credentials):
        raise HTTPException(401,"Session expired. Sign in again.")
    account=authentication.get_account_profile(row["email"],db_path=database.get_account_database_path(),shopping_db_path=database.DB_PATH)
    if not account:
        raise HTTPException(401,"Account unavailable.")
    return account
