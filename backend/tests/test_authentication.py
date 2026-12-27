import hashlib
import os
import re
import sqlite3
import smtplib
import unittest
from contextlib import closing, contextmanager
from email.utils import getaddresses
from pathlib import Path
from tempfile import gettempdir
from unittest.mock import patch
from uuid import uuid4

from app.services.authentication import (
    PASSWORD_ITERATIONS,
    authenticate_account,
    normalize_email,
    register_account,
    request_password_reset_otp,
    verify_otp_and_reset_password,
)
from app.services import login_protection
from app.services.email_delivery import (
    EmailDeliveryError,
    PROJECT_ROOT,
    _smtp_settings,
    send_password_reset_otp,
)
from app.repositories.schema import validate_account_schema
from tests.database_fixture import create_shopwise_databases

EXPECTED_COLUMNS = {
    "email",
    "full_name",
    "password_salt",
    "password_hash",
    "recovery_code_hash",
    "created_at",
}


class AccountAuthenticationTests(unittest.TestCase):
    def test_smtp_settings_prioritize_environment_and_clean_values(self) -> None:
        env_values = {
            "SMTP_HOST": '  "smtp.example.com"  ',
            "SMTP_PORT": " '587' ",
            "SMTP_USERNAME": " 'user@example.com' ",
            "SMTP_PASSWORD": ' "test-password" ',
            "SMTP_FROM_EMAIL": " 'Shopwise <no-reply@example.com>' ",
            "SMTP_USE_TLS": " 'true' ",
        }
        dotenv_values = {
            "SMTP_HOST": "dotenv.example.com",
            "SMTP_PORT": "465",
            "SMTP_USERNAME": "dotenv-user",
            "SMTP_PASSWORD": "dotenv-password",
            "SMTP_FROM_EMAIL": "dotenv@example.com",
            "SMTP_USE_TLS": "false",
        }
        with (
            patch.dict(os.environ, env_values),
            patch("app.services.email_delivery.load_dotenv") as load_dotenv,
        ):
            load_dotenv.side_effect = lambda _path, override=False: (
                os.environ.update(dotenv_values) if override else None
            )
            settings = _smtp_settings()

        load_dotenv.assert_called_once_with(PROJECT_ROOT / ".env", override=False)
        self.assertEqual(
            settings,
            (
                "smtp.example.com",
                587,
                "user@example.com",
                "test-password",
                "Shopwise <no-reply@example.com>",
                True,
            ),
        )

    def test_registration_and_otp_reset_enforce_eight_character_minimum(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        with self.assertRaisesRegex(
            ValueError, "Password must be between 8 and 1024 characters."
        ):
            register_account(
                "short-password@example.com",
                "1234567",
                "Short Password",
                db_path=account_db,
                shopping_db_path=shopping_db,
            )

        email = "reset-length@example.com"
        register_account(
            email,
            "old-password",
            "Reset Length",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            request_password_reset_otp(email, db_path=account_db)
            otp = re.search(
                r"(?m)^(\d{6})$",
                smtp.send_message.call_args.args[0].get_content(),
            ).group(1)

        with self.assertRaisesRegex(
            ValueError, "Password must be between 8 and 1024 characters."
        ):
            verify_otp_and_reset_password(
                email,
                otp,
                "1234567",
                db_path=account_db,
            )

    @contextmanager
    def _smtp_patches(self):
        with (
            patch(
                "app.services.email_delivery._smtp_settings",
                return_value=(
                    "smtp.example.com",
                    587,
                    "shopwise",
                    "test-password",
                    "no-reply@example.com",
                    True,
                ),
            ) as settings_patch,
            patch("app.services.email_delivery.smtplib.SMTP") as smtp_patch,
        ):
            yield settings_patch, smtp_patch

    def test_registration_creates_account_and_shopping_identity(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        registered = register_account(
            " New@Example.com ",
            "correct-horse",
            " New Shopper ",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        self.assertEqual(registered["email"], "new@example.com")
        self.assertEqual(registered["full_name"], "New Shopper")
        self.assertTrue(registered["user_id"].startswith("USR-"))
        self.assertNotIn("recovery_code", registered)

        with self.assertRaises(TypeError):
            register_account(
                "another@example.com",
                "correct-horse",
                "New Shopper",
                db_path=account_db,
                shopping_db_path=shopping_db,
                user_id="USR-B",
            )

        connection = sqlite3.connect(account_db)
        connection.row_factory = sqlite3.Row
        try:
            account = connection.execute(
                """
                SELECT email, full_name, password_salt, password_hash,
                       recovery_code_hash
                FROM accounts
                """
            ).fetchone()
            mapping = connection.execute(
                "SELECT account_email, user_id FROM identity_mappings"
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(account["email"], "new@example.com")
        self.assertEqual(account["full_name"], "New Shopper")
        self.assertIsNone(account["recovery_code_hash"])
        self.assertEqual(
            account["password_hash"],
            hashlib.pbkdf2_hmac(
                "sha256",
                b"correct-horse",
                account["password_salt"],
                PASSWORD_ITERATIONS,
            ),
        )
        self.assertEqual(mapping["account_email"], "new@example.com")
        self.assertEqual(mapping["user_id"], registered["user_id"])

        connection = sqlite3.connect(shopping_db)
        connection.row_factory = sqlite3.Row
        try:
            user = connection.execute(
                "SELECT user_id, full_name, email, is_active FROM users WHERE user_id = ?",
                (registered["user_id"],),
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(user["full_name"], "New Shopper")
        self.assertEqual(user["email"], "new@example.com")
        self.assertEqual(user["is_active"], 1)

        authenticated = authenticate_account(
            "NEW@example.com",
            "correct-horse",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        self.assertEqual(authenticated["email"], registered["email"])
        self.assertEqual(authenticated["user_id"], registered["user_id"])
        with self.assertRaisesRegex(ValueError, "already in use"):
            register_account(
                "NEW@example.com",
                "correct-horse",
                "Another Shopper",
                db_path=account_db,
                shopping_db_path=shopping_db,
            )
        with self.assertRaisesRegex(ValueError, "already in use"):
            register_account(
                "demo@example.com",
                "correct-horse",
                "Existing Shopper",
                db_path=account_db,
                shopping_db_path=shopping_db,
            )

    def test_password_reset_otp_is_sent_hashed_and_unknown_email_is_generic(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        email = "otp-owner@example.com"
        register_account(
            email,
            "old-password",
            "OTP Owner",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)

        with self._smtp_patches() as patches:
            smtp_factory = patches[1]
            smtp = smtp_factory.return_value.__enter__.return_value
            response = request_password_reset_otp(email, db_path=account_db)
            self.assertEqual(
                response,
                "If an account exists for this email, a 6-digit verification code has been sent.",
            )
            sent_message = smtp.send_message.call_args.args[0]
            otp = re.search(r"(?m)^(\d{6})$", sent_message.get_content()).group(1)
            smtp.starttls.assert_called_once()
            self.assertEqual(
                [method_call[0] for method_call in smtp.method_calls],
                ["ehlo", "starttls", "ehlo", "login", "send_message"],
            )
            smtp.login.assert_called_once_with("shopwise", "test-password")
            self.assertEqual(sent_message["Subject"], "Your Shopwise password reset code")
            smtp.send_message.reset_mock()
            unknown_response = request_password_reset_otp(
                "unknown@example.com",
                db_path=account_db,
            )
            self.assertEqual(unknown_response, response)
            smtp.send_message.assert_not_called()

        with closing(sqlite3.connect(account_db)) as connection:
            connection.row_factory = sqlite3.Row
            stored = connection.execute(
                """
                SELECT otp_hash, expires_at, attempts, used
                FROM password_reset_otps WHERE email = ?
                """,
                (email,),
            ).fetchone()
        self.assertRegex(stored["otp_hash"], r"^[0-9a-f]{32}:[0-9a-f]{64}$")
        self.assertNotIn(otp, stored["otp_hash"])
        self.assertEqual(stored["attempts"], 0)
        self.assertEqual(stored["used"], 0)

    def test_password_reset_requests_are_rate_limited(self) -> None:
        _shopping_db, account_db = create_shopwise_databases(self)
        email = "request-limit@example.com"
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            for _ in range(login_protection.MAX_FAILURES):
                request_password_reset_otp(email, db_path=account_db)
            with self.assertRaisesRegex(ValueError, "Too many verification code requests"):
                request_password_reset_otp(email, db_path=account_db)
            smtp.send_message.assert_not_called()

    def test_email_reset_otp_updates_password_and_supports_sign_in(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        email = "reset-owner@example.com"
        register_account(
            email,
            "old-password",
            "Reset Owner",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            request_password_reset_otp(email, db_path=account_db)
            sent_message = smtp.send_message.call_args.args[0]
            otp = re.search(r"(?m)^(\d{6})$", sent_message.get_content()).group(1)

        verify_otp_and_reset_password(
            email,
            otp,
            "new-password",
            db_path=account_db,
        )
        self.assertIsNone(
            authenticate_account(
                email,
                "old-password",
                db_path=account_db,
                shopping_db_path=shopping_db,
            )
        )
        self.assertEqual(
            authenticate_account(
                email,
                "new-password",
                db_path=account_db,
                shopping_db_path=shopping_db,
            )["email"],
            email,
        )

    def test_expired_otp_is_rejected(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        email = "expired-owner@example.com"
        register_account(
            email,
            "old-password",
            "Expired Owner",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            request_password_reset_otp(email, db_path=account_db)
            otp = re.search(
                r"(?m)^(\d{6})$",
                smtp.send_message.call_args.args[0].get_content(),
            ).group(1)
        with closing(sqlite3.connect(account_db)) as connection:
            connection.execute(
                """
                UPDATE password_reset_otps
                SET expires_at = '2000-01-01T00:00:00+00:00'
                WHERE email = ?
                """,
                (email,),
            )
            connection.commit()

        with self.assertRaisesRegex(ValueError, "Invalid or expired"):
            verify_otp_and_reset_password(
                email,
                otp,
                "new-password",
                db_path=account_db,
            )

    def test_five_wrong_otp_attempts_invalidate_code(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        email = "locked-owner@example.com"
        register_account(
            email,
            "old-password",
            "Locked Owner",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            request_password_reset_otp(email, db_path=account_db)
            otp = re.search(
                r"(?m)^(\d{6})$",
                smtp.send_message.call_args.args[0].get_content(),
            ).group(1)
        for _ in range(5):
            with self.assertRaisesRegex(ValueError, "Invalid or expired"):
                verify_otp_and_reset_password(
                    email,
                    "000000" if otp != "000000" else "000001",
                    "new-password",
                    db_path=account_db,
                )

        with closing(sqlite3.connect(account_db)) as connection:
            row = connection.execute(
                """
                SELECT attempts, used FROM password_reset_otps WHERE email = ?
                """,
                (email,),
            ).fetchone()
        self.assertEqual(row, (5, 1))
        with self.assertRaisesRegex(ValueError, "Invalid or expired"):
            verify_otp_and_reset_password(
                email,
                otp,
                "new-password",
                db_path=account_db,
            )

    def test_reset_request_reports_missing_smtp_configuration(self) -> None:
        with (
            patch(
                "app.services.email_delivery._smtp_settings",
                side_effect=EmailDeliveryError(
                    "Email delivery is not configured."
                ),
            ),
            self.assertRaisesRegex(
                EmailDeliveryError, "Email delivery is not configured"
            ),
        ):
            request_password_reset_otp("someone@example.com")

    def test_smtp_failure_log_includes_safe_error_details_without_password(self) -> None:
        shopping_db, account_db = create_shopwise_databases(self)
        email = "smtp-error@example.com"
        register_account(
            email,
            "old-password",
            "SMTP Error User",
            db_path=account_db,
            shopping_db_path=shopping_db,
        )
        login_protection.clear_login_failures(email)
        self.addCleanup(login_protection.clear_login_failures, email)
        with self._smtp_patches() as patches:
            smtp = patches[1].return_value.__enter__.return_value
            smtp.login.side_effect = smtplib.SMTPAuthenticationError(
                535,
                b"5.7.8 Authentication rejected test-password",
            )
            with self.assertLogs("app.authentication", level="WARNING") as captured:
                request_password_reset_otp(email, db_path=account_db)

        log_entry = "\n".join(captured.output)
        self.assertIn("exception_type=SMTPAuthenticationError", log_entry)
        self.assertIn("smtp_code=535", log_entry)
        self.assertIn("Authentication rejected [redacted]", log_entry)
        self.assertNotIn("test-password", log_entry)

    def test_smtp_port_465_uses_implicit_tls(self) -> None:
        with (
            patch(
                "app.services.email_delivery._smtp_settings",
                return_value=(
                    "smtp.example.com",
                    465,
                    "shopwise",
                    "test-password",
                    "no-reply@example.com",
                    True,
                ),
            ),
            patch("app.services.email_delivery.smtplib.SMTP") as smtp,
            patch("app.services.email_delivery.smtplib.SMTP_SSL") as smtp_ssl,
        ):
            send_password_reset_otp("customer@example.com", "123456")

        smtp.assert_not_called()
        smtp_ssl.assert_called_once()
        smtp_ssl.return_value.__enter__.return_value.starttls.assert_not_called()
        smtp_ssl.return_value.__enter__.return_value.login.assert_called_once_with(
            "shopwise",
            "test-password",
        )

    def test_smtp_formats_sender_address_and_rejects_invalid_sender(self) -> None:
        with self._smtp_patches() as patches:
            settings_patch, smtp_factory = patches
            settings_patch.return_value = (
                "smtp.example.com",
                587,
                "shopwise",
                "test-password",
                " Shopwise <no-reply@example.com> ",
                True,
            )
            smtp = smtp_factory.return_value.__enter__.return_value

            send_password_reset_otp("customer@example.com", "123456")

            sent_message = smtp.send_message.call_args.args[0]
            self.assertEqual(sent_message["From"], "Shopwise <no-reply@example.com>")
            self.assertEqual(
                getaddresses([sent_message["From"]]),
                [("Shopwise", "no-reply@example.com")],
            )

            settings_patch.return_value = (
                "smtp.example.com",
                587,
                "shopwise",
                "test-password",
                "not-an-address",
                True,
            )
            with self.assertRaisesRegex(EmailDeliveryError, "valid email address"):
                send_password_reset_otp("customer@example.com", "123456")

            self.assertEqual(smtp_factory.call_count, 1)

    def test_rejects_invalid_registration_input(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account("not-an-email", "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account("shopper@@example.com", "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account("shopper@example", "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account("shopper@-example.com", "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account("shopper name@example.com", "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(
            ValueError, "Password must be between 8 and 1024 characters."
        ):
            register_account("new@example.com", "short", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "Enter your name"):
            register_account("new@example.com", "correct-horse", " ")

    def test_email_normalization_and_validation(self) -> None:
        self.assertEqual(normalize_email("  SHOPPER@Example.COM  "), "shopper@example.com")
        self.assertEqual(normalize_email("first.last+tag@example.co.uk"), "first.last+tag@example.co.uk")

        invalid_emails = (
            None,
            123,
            "",
            "@example.com",
            "shopper@",
            "shopper@@example.com",
            "shopper@example",
            "shopper name@example.com",
            "shopper@exam ple.com",
            "shopper@-example.com",
            "shopper@example-.com",
            "shopper@.example.com",
            ".shopper@example.com",
            "shopper..name@example.com",
        )
        for email in invalid_emails:
            with self.subTest(email=email):
                self.assertIsNone(normalize_email(email))

    def test_email_validation_rejects_long_and_repeated_character_input(self) -> None:
        unusually_long = "a" * 300 + "@example.com"
        repeated_malicious_input = "a@" + ("x" * 10000) + ".com"

        self.assertIsNone(normalize_email(unusually_long))
        self.assertIsNone(normalize_email(repeated_malicious_input))
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account(unusually_long, "correct-horse", "Demo Shopper")
        with self.assertRaisesRegex(ValueError, "valid email"):
            register_account(repeated_malicious_input, "correct-horse", "Demo Shopper")

    def test_account_schema_validation_uses_an_isolated_database(self) -> None:
        _shopping_db, account_db = create_shopwise_databases(self)
        with patch("app.repositories.schema._account_database_path", return_value=account_db):
            validate_account_schema()
        connection = sqlite3.connect(account_db)
        try:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(accounts)")
            }
        finally:
            connection.close()
        self.assertEqual(columns, EXPECTED_COLUMNS)

    def test_authentication_does_not_create_a_missing_database(self) -> None:
        missing_database = Path(gettempdir()) / f"{uuid4().hex}.sqlite3"
        with self.assertRaises(FileNotFoundError):
            authenticate_account(
                "shopper@example.com",
                "correct-horse",
                missing_database,
            )
        self.assertFalse(missing_database.exists())


if __name__ == "__main__":
    unittest.main()
