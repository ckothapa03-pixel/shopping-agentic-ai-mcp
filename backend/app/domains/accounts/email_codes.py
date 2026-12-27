"""Purpose-bound, expiring, single-use email codes. No email addresses enumerated."""
import secrets
import time
from contextlib import closing
from fastapi import HTTPException
from app.core import sessions
from app.core import database
from app.domains.accounts import authentication as auth
from app.domains.accounts import email_delivery as delivery


def verified(email):
    with closing(database.connect_readonly(database.get_account_database_path())) as conn:
        return conn.execute("SELECT 1 FROM v3_verified_emails WHERE email=?", (email,)).fetchone() is not None


def request_code(raw_email, purpose):
    email = auth.normalize_email(raw_email)
    if not email:
        raise ValueError("Enter a valid email address.")
    delivery.validate_smtp_configuration()
    otp = f"{secrets.randbelow(1000000):06d}"
    otp_hash = auth._hash_otp(otp)
    generic = "If the account is eligible, a sign-in code will be sent. New accounts must verify their email first."
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = sessions.credential_row(conn, email)
        is_verified = conn.execute("SELECT 1 FROM v3_verified_emails WHERE email=?", (email,)).fetchone()
        if not row or (purpose == "login" and not is_verified):
            return generic
        if purpose == "verify" and is_verified:
            return "Your email is already verified."
        conn.execute("DELETE FROM v3_email_codes WHERE expires_at<=?", (int(time.time()),))
        conn.execute("""INSERT INTO v3_email_codes VALUES(?,?,?,?,?,0,0)
            ON CONFLICT(email,purpose) DO UPDATE SET otp_hash=excluded.otp_hash,
            credential_version=excluded.credential_version, expires_at=excluded.expires_at, attempts=0, used=0""",
            (email,purpose,otp_hash,sessions.credential_version(row),int(time.time())+600))
        conn.commit()
    try:
        delivery.send_account_otp(email,otp,purpose)
    except delivery.EmailDeliveryError:
        with closing(database.connect_writable(database.get_account_database_path())) as conn:
            conn.execute("DELETE FROM v3_email_codes WHERE email=? AND purpose=? AND otp_hash=?", (email,purpose,otp_hash))
            conn.commit()
        # Avoid disclosing that a login address exists through per-recipient SMTP failures.
        if purpose == "verify":
            raise
        return generic
    return generic if purpose == "login" else "Verification code sent. Check your email."


def confirm(raw_email, purpose, code):
    email = auth.normalize_email(raw_email)
    account = auth.get_account_profile(email,db_path=database.get_account_database_path(),shopping_db_path=database.DB_PATH) if email else None
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    success = False
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM v3_email_codes WHERE email=? AND purpose=?", (email,purpose)).fetchone()
        credentials = sessions.credential_row(conn,email)
        match = auth._verify_otp(code,row["otp_hash"] if row else None)
        eligible = bool(account and row and credentials and not row["used"] and row["attempts"]<5
            and row["expires_at"]>now and row["credential_version"]==sessions.credential_version(credentials))
        if eligible:
            conn.execute("UPDATE v3_email_codes SET attempts=attempts+1 WHERE email=? AND purpose=?", (email,purpose))
            if match:
                conn.execute("UPDATE v3_email_codes SET used=1 WHERE email=? AND purpose=?", (email,purpose))
                if purpose == "verify":
                    conn.execute("INSERT OR IGNORE INTO v3_verified_emails VALUES(?,?)", (email,now))
                    success=True
                elif conn.execute("SELECT 1 FROM v3_verified_emails WHERE email=?", (email,)).fetchone():
                    conn.execute("DELETE FROM v2_sessions WHERE expires_at<=?",(now,))
                    conn.execute("INSERT INTO v2_sessions VALUES(?,?,?,?)",(sessions.digest(token),email,sessions.credential_version(credentials),now+sessions.SESSION_SECONDS))
                    success=True
        conn.commit()
    if not success:
        raise HTTPException(400,"Invalid, expired or already used code. Request a new code.")
    return token,account
