import hashlib
import hmac
import logging
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator, TypedDict

from app.core import database
from app.domains.accounts.identity_repository import resolve_shopping_user
from app.core.database import connect_writable
from app.domains.accounts.login_protection import (
    clear_login_failures,
    login_allowed,
    record_login_failure,
)
from app.domains.accounts.email_delivery import (
    EmailDeliveryError,
    send_password_reset_otp,
    validate_smtp_configuration,
)

from app.core.config import BACKEND_ROOT

PASSWORD_ITERATIONS = 600_000
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 1024
_DUMMY_PASSWORD_SALT = b"shopwise-invalid-account-salt"
_AUTH_LOG = logging.getLogger("app.authentication")
MAX_EMAIL_LENGTH = 254
MAX_LOCAL_PART_LENGTH = 64
MAX_DOMAIN_LENGTH = 253
_OTP_INVALID_MESSAGE = "Invalid or expired verification code."
_OTP_REQUEST_MESSAGE = (
    "If an account exists for this email, a 6-digit verification code has been sent."
)
_OTP_LIFETIME = timedelta(minutes=10)
_MAX_OTP_ATTEMPTS = 5
_DUMMY_OTP_SALT = b"\x00" * 16
_DUMMY_OTP_HASH = b"\x00" * 32


class Account(TypedDict):
    email: str
    full_name: str
    user_id: str


def _database_path(db_path: Path | str | None) -> Path:
    return Path(
        db_path
        or os.environ.get("SHOPPING_AUTH_DB")
        or BACKEND_ROOT / "accounts.sqlite3"
    )


def _connect(db_path: Path | str | None) -> sqlite3.Connection:
    path = _database_path(db_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(
            f"Account database not found: {path}. Provide an existing accounts.sqlite3 database."
        )
    return connect_writable(path)


@contextmanager
def _account_connection(
    db_path: Path | str | None,
) -> Generator[sqlite3.Connection, None, None]:
    connection = _connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def normalize_email(email: object) -> str | None:
    if not isinstance(email, str):
        return None
    if len(email) > MAX_EMAIL_LENGTH:
        return None

    normalized = email.strip().lower()
    if not normalized or len(normalized) > MAX_EMAIL_LENGTH:
        return None
    if any(character.isspace() for character in normalized):
        return None
    if normalized.count("@") != 1:
        return None

    local_part, domain = normalized.split("@")
    if not local_part or not domain:
        return None
    if len(local_part) > MAX_LOCAL_PART_LENGTH:
        return None
    if local_part.startswith(".") or local_part.endswith(".") or ".." in local_part:
        return None
    if any(ord(character) < 33 or ord(character) == 127 for character in local_part):
        return None

    if len(domain) > MAX_DOMAIN_LENGTH or "." not in domain:
        return None
    domain_labels = domain.split(".")
    if any(not label for label in domain_labels):
        return None
    for label in domain_labels:
        if len(label) > 63:
            return None
        if label.startswith("-") or label.endswith("-"):
            return None
        if any(
            not (character.isascii() and (character.isalnum() or character == "-"))
            for character in label
        ):
            return None

    return normalized


def _validated_credentials(email: str, password: str) -> tuple[str, str]:
    normalized_email = normalize_email(email)
    if normalized_email is None:
        raise ValueError("Enter a valid email address.")
    if (
        not isinstance(password, str)
        or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
    ):
        raise ValueError(
            f"Password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters."
        )
    return normalized_email, password


def register_account(
    email: str,
    password: str,
    full_name: str,
    db_path: Path | str | None = None,
    shopping_db_path: Path | str | None = None,
) -> Account:
    """Create an account and a new shopping identity without linking legacy users."""
    normalized_email, validated_password = _validated_credentials(email, password)
    if not isinstance(full_name, str) or not full_name.strip():
        raise ValueError("Enter your name.")

    account_path = _database_path(db_path).resolve()
    shopping_path = Path(shopping_db_path or database.DB_PATH).resolve()
    if not shopping_path.is_file():
        raise FileNotFoundError(f"Database not found: {shopping_path}")
    if account_path == shopping_path:
        raise ValueError("Account and shopping data must use separate databases.")

    connection = _connect(account_path)
    try:
        connection.execute("ATTACH DATABASE ? AS shopping", (str(shopping_path),))
        connection.execute("BEGIN IMMEDIATE")

        duplicate_account = connection.execute(
            """
            SELECT 1 FROM accounts WHERE LOWER(email) = ?
            UNION ALL
            SELECT 1 FROM identity_mappings WHERE LOWER(account_email) = ?
            UNION ALL
            SELECT 1 FROM shopping.users WHERE LOWER(email) = ?
            LIMIT 1
            """,
            (normalized_email, normalized_email, normalized_email),
        ).fetchone()
        if duplicate_account is not None:
            raise ValueError("This email is already in use.")

        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            validated_password.encode("utf-8"),
            salt,
            PASSWORD_ITERATIONS,
        )
        user_id = f"USR-{secrets.token_hex(16).upper()}"
        normalized_name = full_name.strip()

        connection.execute(
            """
            INSERT INTO shopping.users
                (user_id, full_name, email, phone, created_at, is_active)
            VALUES (?, ?, ?, NULL, CURRENT_TIMESTAMP, 1)
            """,
            (user_id, normalized_name, normalized_email),
        )
        connection.execute(
            """
            INSERT INTO accounts
                (email, full_name, password_salt, password_hash)
            VALUES (?, ?, ?, ?)
            """,
            (
                normalized_email,
                normalized_name,
                salt,
                password_hash,
            ),
        )
        connection.execute(
            """
            INSERT INTO identity_mappings (account_email, user_id)
            VALUES (?, ?)
            """,
            (normalized_email, user_id),
        )
        connection.commit()
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()

    _AUTH_LOG.info("event=registration_succeeded")
    return {
        "email": normalized_email,
        "full_name": normalized_name,
        "user_id": user_id,
    }


def _hash_otp(otp: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        otp.encode("ascii"),
        salt,
        PASSWORD_ITERATIONS,
    )
    return f"{salt.hex()}:{digest.hex()}"


def _verify_otp(otp: object, encoded_hash: object) -> bool:
    normalized_otp = otp if isinstance(otp, str) else ""
    is_well_formed = len(normalized_otp) == 6 and all(
        character in "0123456789" for character in normalized_otp
    )

    salt = _DUMMY_OTP_SALT
    expected_hash = _DUMMY_OTP_HASH
    has_valid_hash = False
    if isinstance(encoded_hash, str):
        try:
            salt_hex, digest_hex = encoded_hash.split(":", 1)
            parsed_salt = bytes.fromhex(salt_hex)
            parsed_hash = bytes.fromhex(digest_hex)
        except ValueError:
            pass
        else:
            if len(parsed_salt) == 16 and len(parsed_hash) == 32:
                salt = parsed_salt
                expected_hash = parsed_hash
                has_valid_hash = True

    candidate_hash = hashlib.pbkdf2_hmac(
        "sha256",
        normalized_otp.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    matches = hmac.compare_digest(candidate_hash, expected_hash)
    return is_well_formed and has_valid_hash and matches


def request_password_reset_otp(email: str, db_path: Path | str | None = None) -> str:
    """Issue a time-limited reset OTP without revealing whether an account exists."""
    throttle_identifier = email.strip().lower() if isinstance(email, str) else ""
    if not login_allowed(throttle_identifier):
        raise ValueError(
            "Too many verification code requests. Please wait before trying again."
        )

    normalized_email = normalize_email(email)
    if normalized_email is None:
        record_login_failure(throttle_identifier)
        return _OTP_REQUEST_MESSAGE

    validate_smtp_configuration()
    otp = f"{secrets.randbelow(1_000_000):06d}"
    otp_id: int | None = None
    with _account_connection(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        account = connection.execute(
            "SELECT 1 FROM accounts WHERE email = ?",
            (normalized_email,),
        ).fetchone()
        if account is not None:
            connection.execute(
                "DELETE FROM password_reset_otps WHERE email = ?",
                (normalized_email,),
            )
            expires_at = (datetime.now(timezone.utc) + _OTP_LIFETIME).isoformat()
            cursor = connection.execute(
                """
                INSERT INTO password_reset_otps
                    (email, otp_hash, expires_at)
                VALUES (?, ?, ?)
                """,
                (normalized_email, _hash_otp(otp), expires_at),
            )
            otp_id = int(cursor.lastrowid)

    record_login_failure(normalized_email)
    if otp_id is not None:
        try:
            send_password_reset_otp(normalized_email, otp)
        except EmailDeliveryError as error:
            with _account_connection(db_path) as connection:
                connection.execute(
                    "UPDATE password_reset_otps SET used = 1 WHERE id = ?",
                    (otp_id,),
                )
            _AUTH_LOG.warning(
                "event=password_reset_email_delivery_failed "
                "exception_type=%s smtp_code=%s smtp_message=%s",
                error.smtp_error_class or type(error).__name__,
                error.smtp_error_code if error.smtp_error_code is not None else "none",
                error.smtp_error_message or "unavailable",
            )

    return _OTP_REQUEST_MESSAGE


def verify_otp_and_reset_password(
    email: str,
    otp_code: str,
    new_password: str,
    db_path: Path | str | None = None,
) -> None:
    """Verify an emailed OTP and atomically replace the account password."""
    if (
        not isinstance(new_password, str)
        or not MIN_PASSWORD_LENGTH <= len(new_password) <= MAX_PASSWORD_LENGTH
    ):
        raise ValueError(
            f"Password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters."
        )

    throttle_identifier = email.strip().lower() if isinstance(email, str) else ""
    if not login_allowed(throttle_identifier):
        raise ValueError(_OTP_INVALID_MESSAGE)
    normalized_email = normalize_email(email)
    if normalized_email is None:
        _verify_otp(otp_code, None)
        raise ValueError(_OTP_INVALID_MESSAGE)

    was_verified = False
    with _account_connection(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        otp_row = connection.execute(
            """
            SELECT id, otp_hash, expires_at, attempts, used
            FROM password_reset_otps
            WHERE email = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (normalized_email,),
        ).fetchone()

        if otp_row is None:
            _verify_otp(otp_code, None)
        else:
            otp_is_valid = _verify_otp(otp_code, otp_row["otp_hash"])
            expires_at = datetime.fromisoformat(otp_row["expires_at"])
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            expired = expires_at <= datetime.now(timezone.utc)
            attempts = int(otp_row["attempts"])
            if otp_row["used"] or expired or attempts >= _MAX_OTP_ATTEMPTS:
                connection.execute(
                    "UPDATE password_reset_otps SET used = 1 WHERE id = ?",
                    (otp_row["id"],),
                )
            elif otp_is_valid:
                password_salt = secrets.token_bytes(16)
                password_hash = hashlib.pbkdf2_hmac(
                    "sha256",
                    new_password.encode("utf-8"),
                    password_salt,
                    PASSWORD_ITERATIONS,
                )
                cursor = connection.execute(
                    """
                    UPDATE accounts
                    SET password_salt = ?, password_hash = ?
                    WHERE email = ?
                    """,
                    (password_salt, password_hash, normalized_email),
                )
                connection.execute(
                    "UPDATE password_reset_otps SET used = 1 WHERE id = ?",
                    (otp_row["id"],),
                )
                if cursor.rowcount == 1:
                    was_verified = True
            else:
                attempts += 1
                connection.execute(
                    """
                    UPDATE password_reset_otps
                    SET attempts = ?, used = ?
                    WHERE id = ?
                    """,
                    (attempts, int(attempts >= _MAX_OTP_ATTEMPTS), otp_row["id"]),
                )

    if not was_verified:
        _AUTH_LOG.warning("event=password_reset_failed reason=invalid_credentials")
        raise ValueError(_OTP_INVALID_MESSAGE)

    clear_login_failures(normalized_email)
    _AUTH_LOG.info("event=password_reset_succeeded")


def authenticate_account(
    email: str,
    password: str,
    db_path: Path | str | None = None,
    shopping_db_path: Path | str | None = None,
) -> Account | None:
    if not isinstance(email, str) or not isinstance(password, str):
        _AUTH_LOG.warning("event=login_failed reason=invalid_input")
        return None
    normalized_email = email.strip().lower()
    if not login_allowed(normalized_email):
        _AUTH_LOG.warning("event=login_failed reason=throttled")
        return None
    if len(password) > MAX_PASSWORD_LENGTH:
        record_login_failure(normalized_email)
        _AUTH_LOG.warning("event=login_failed reason=invalid_credentials")
        return None
    if normalize_email(normalized_email) is None:
        record_login_failure(normalized_email)
        _AUTH_LOG.warning("event=login_failed reason=invalid_credentials")
        return None

    with _account_connection(db_path) as connection:
        account = connection.execute(
            """
            SELECT email, full_name, password_salt, password_hash
            FROM accounts
            WHERE email = ?
            """,
            (normalized_email,),
        ).fetchone()

    if account is None:
        hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            _DUMMY_PASSWORD_SALT,
            PASSWORD_ITERATIONS,
        )
        record_login_failure(normalized_email)
        _AUTH_LOG.warning("event=login_failed reason=invalid_credentials")
        return None

    candidate_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        account["password_salt"],
        PASSWORD_ITERATIONS,
    )
    if not hmac.compare_digest(candidate_hash, account["password_hash"]):
        record_login_failure(normalized_email)
        _AUTH_LOG.warning("event=login_failed reason=invalid_credentials")
        return None

    shopping_user = resolve_shopping_user(
        normalized_email,
        db_path=shopping_db_path,
        account_db_path=db_path,
    )
    if shopping_user is None:
        record_login_failure(normalized_email)
        _AUTH_LOG.warning("event=login_failed reason=invalid_credentials")
        return None

    clear_login_failures(normalized_email)
    _AUTH_LOG.info("event=login_succeeded")

    return {
        "email": account["email"],
        "full_name": account["full_name"],
        "user_id": shopping_user["user_id"],
    }


def get_account_profile(
    email: str,
    db_path: Path | str | None = None,
    shopping_db_path: Path | str | None = None,
) -> Account | None:
    """Return only the account fields and canonical user ID for a profile."""
    if not isinstance(email, str):
        return None
    normalized_email = email.strip().lower()

    with _account_connection(db_path) as connection:
        account = connection.execute(
            """
            SELECT email, full_name
            FROM accounts
            WHERE email = ?
            """,
            (normalized_email,),
        ).fetchone()
    if account is None:
        return None

    shopping_user = resolve_shopping_user(
        normalized_email,
        db_path=shopping_db_path,
        account_db_path=db_path,
    )
    if shopping_user is None:
        return None

    return {
        "email": account["email"],
        "full_name": account["full_name"],
        "user_id": shopping_user["user_id"],
    }


def update_account_profile(
    email: str,
    full_name: str,
    db_path: Path | str | None = None,
    shopping_db_path: Path | str | None = None,
) -> Account:
    if not isinstance(full_name, str) or not full_name.strip():
        raise ValueError("Enter your name.")
    if not isinstance(email, str):
        raise ValueError("Enter a valid email address.")

    normalized_email = email.strip().lower()
    shopping_user = resolve_shopping_user(
        normalized_email,
        db_path=shopping_db_path,
        account_db_path=db_path,
    )
    if shopping_user is None:
        raise ValueError("This account is not linked to an active shopping profile.")

    with _account_connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE accounts
            SET full_name = ?
            WHERE email = ?
            """,
            (full_name.strip(), normalized_email),
        )
        if cursor.rowcount != 1:
            raise ValueError("Account was not found.")
    _AUTH_LOG.info("event=password_changed")

    return {
        "email": normalized_email,
        "full_name": full_name.strip(),
        "user_id": shopping_user["user_id"],
    }


def change_account_password(
    email: str,
    current_password: str,
    new_password: str,
    db_path: Path | str | None = None,
) -> None:
    if not isinstance(email, str) or not isinstance(current_password, str):
        raise ValueError("Enter your current email and password.")
    normalized_email = email.strip().lower()
    if normalize_email(normalized_email) is None:
        raise ValueError("Enter a valid email address.")
    if (
        not isinstance(new_password, str)
        or not MIN_PASSWORD_LENGTH <= len(new_password) <= MAX_PASSWORD_LENGTH
    ):
        raise ValueError(
            f"New password must be between {MIN_PASSWORD_LENGTH} and {MAX_PASSWORD_LENGTH} characters."
        )

    with _account_connection(db_path) as connection:
        account = connection.execute(
            """
            SELECT password_salt, password_hash
            FROM accounts
            WHERE email = ?
            """,
            (normalized_email,),
        ).fetchone()
        if account is None:
            raise ValueError("Current password is incorrect.")

        candidate_hash = hashlib.pbkdf2_hmac(
            "sha256",
            current_password.encode("utf-8"),
            account["password_salt"],
            PASSWORD_ITERATIONS,
        )
        if not hmac.compare_digest(candidate_hash, account["password_hash"]):
            raise ValueError("Current password is incorrect.")

        if hmac.compare_digest(candidate_hash, account["password_hash"]):
            if hmac.compare_digest(
                candidate_hash,
                hashlib.pbkdf2_hmac(
                    "sha256",
                    new_password.encode("utf-8"),
                    account["password_salt"],
                    PASSWORD_ITERATIONS,
                ),
            ):
                raise ValueError(
                    "New password must be different from the current password."
                )

        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            new_password.encode("utf-8"),
            salt,
            PASSWORD_ITERATIONS,
        )
        cursor = connection.execute(
            """
            UPDATE accounts
            SET password_salt = ?, password_hash = ?
            WHERE email = ?
            """,
            (salt, password_hash, normalized_email),
        )
        if cursor.rowcount != 1:
            raise ValueError("Account was not found.")
