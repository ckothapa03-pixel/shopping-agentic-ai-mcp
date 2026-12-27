import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.core.config import load_local_environment
from app.ai.agents.gemini_config import gemini_api_key


class LocalConfigTests(unittest.TestCase):
    def test_migrates_without_overwriting_or_importing_secrets_in_mcp(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {}, clear=True),
        ):
            root = Path(directory)
            (root / "backend").mkdir()
            legacy = root / "backend" / ".env"
            contents = (
                b"GEMINI_API_KEY=fake-demo-key\nSMTP_PASSWORD=fake-demo-password\n"
            )
            legacy.write_bytes(contents)
            self.assertIsNone(gemini_api_key())
            self.assertEqual(load_local_environment(root), root / "deploy" / ".env")
            self.assertEqual((root / "deploy" / ".env").read_bytes(), contents)
            self.assertEqual(legacy.read_bytes(), contents)
            self.assertEqual(gemini_api_key(), "fake-demo-key")
            (root / "deploy" / ".env").write_text("GEMINI_API_KEY=new-fake-key\n")
            os.environ["GEMINI_API_KEY"] = "explicit-process-value"
            load_local_environment(root)
            self.assertEqual(gemini_api_key(), "explicit-process-value")
            self.assertEqual(
                (root / "deploy" / ".env").read_text(), "GEMINI_API_KEY=new-fake-key\n"
            )

    def test_ports_are_validated_and_process_values_win(self):
        from app.core.config import local_ports, LocalPorts

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {}, clear=True),
        ):
            root = Path(directory)
            (root / "deploy").mkdir()
            (root / "deploy" / ".env").write_text(
                "SHOPWISE_API_PORT=8100\nSHOPWISE_WEB_PORT=4300\n"
            )
            self.assertEqual(local_ports(root), LocalPorts(8100, 4300))
            os.environ["SHOPWISE_WEB_PORT"] = "4400"
            self.assertEqual(local_ports(root), LocalPorts(8100, 4400))
            os.environ["SHOPWISE_WEB_PORT"] = "8100"
            with self.assertRaises(ValueError):
                local_ports(root)
