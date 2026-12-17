"""Tests for the isolated demo database seeder."""

from contextlib import redirect_stderr
import io
import os
import unittest
from unittest.mock import patch

from app.db.bootstrap import ensure_demo_databases
from app.db import schema
from app.shopping.authentication import authenticate_account
from app.shopping.login_protection import clear_login_failures
from scripts.seed_demo_data import DEMO_EMAIL, DEMO_PASSWORD, main, seed_demo_data
from tests.database_fixture import isolated_database_path


class SeedDemoDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.shopping_path = isolated_database_path(self, suffix="-shopping.db")
        self.account_path = isolated_database_path(self, suffix="-accounts.sqlite3")
        seed_demo_data(
            self.shopping_path,
            self.account_path,
            force=True,
        )
        clear_login_failures(DEMO_EMAIL)
        self.addCleanup(clear_login_failures, DEMO_EMAIL)

    def test_seeded_databases_validate_and_demo_account_authenticates(self) -> None:
        with (
            patch.object(schema, "DB_PATH", self.shopping_path),
            patch.dict(os.environ, {"SHOPPING_AUTH_DB": str(self.account_path)}),
        ):
            schema.validate_shopping_schema()
            schema.validate_account_schema()

        account = authenticate_account(
            DEMO_EMAIL,
            DEMO_PASSWORD,
            db_path=self.account_path,
            shopping_db_path=self.shopping_path,
        )
        self.assertIsNotNone(account)
        self.assertEqual(account["email"], DEMO_EMAIL)
        self.assertEqual(account["user_id"], "USR-DEMO")
        self.assertIsNone(
            authenticate_account(
                DEMO_EMAIL,
                "incorrect-demo-password",
                db_path=self.account_path,
                shopping_db_path=self.shopping_path,
            )
        )

    def test_existing_database_files_are_not_overwritten_without_force(self) -> None:
        with self.assertRaisesRegex(FileExistsError, r"Refusing to overwrite.*--force"):
            seed_demo_data(self.shopping_path, self.account_path)

        stderr = io.StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "SHOPWISE_DB_PATH": str(self.shopping_path),
                    "SHOPPING_AUTH_DB": str(self.account_path),
                },
            ),
            redirect_stderr(stderr),
        ):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("Refusing to overwrite", stderr.getvalue())
        self.assertIn("--force", stderr.getvalue())

    def test_startup_seeds_missing_databases_without_overwriting_existing_files(self) -> None:
        shopping_path = isolated_database_path(self, suffix="-bootstrap-shopping.db")
        account_path = isolated_database_path(self, suffix="-bootstrap-accounts.sqlite3")
        shopping_path.unlink()
        account_path.unlink()

        ensure_demo_databases(shopping_path, account_path)
        self.assertTrue(shopping_path.is_file())
        self.assertTrue(account_path.is_file())

        shopping_before = shopping_path.read_bytes()
        account_path.unlink()
        ensure_demo_databases(shopping_path, account_path)
        self.assertEqual(shopping_path.read_bytes(), shopping_before)
        self.assertTrue(account_path.is_file())

        account_before = account_path.read_bytes()
        shopping_path.unlink()
        ensure_demo_databases(shopping_path, account_path)
        self.assertEqual(account_path.read_bytes(), account_before)
        self.assertTrue(shopping_path.is_file())
