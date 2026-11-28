import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("installation", ROOT / "install/docker-compose/install.py")
installation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installation)


class InstallTest(unittest.TestCase):
    def test_prepare_private_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            target = Path(tmp) / "instance"
            installation.prepare(target, "admin@example.com", "test-one")
            text = (target / ".env").read_text()
            self.assertIn("PLATFORM_ADMIN_EMAIL=admin@example.com", text)
            self.assertIn("COMPOSE_PROJECT_NAME=test-one", text)
            self.assertEqual(os.stat(target / ".env").st_mode & 0o777, 0o600)
            self.assertNotIn("AUTH_ENCRYPTION_SECRET=\n", text)
            self.assertTrue((target / "compose.yaml").is_file())
            with self.assertRaises(ValueError):
                installation.prepare(target, "other@example.com", "test-one")
            self.assertEqual((target / ".env").read_text(), text)

    def test_environments_have_independent_secrets(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            paths = [Path(tmp) / "one", Path(tmp) / "two"]
            for path in paths:
                installation.prepare(path, "admin@example.com", path.name)

            def values(path):
                return dict(
                    line.split("=", 1)
                    for line in (path / ".env").read_text().splitlines()
                    if line and not line.startswith("#")
                )

            one, two = map(values, paths)
            for key in (
                "JWT_SECRET_KEY",
                "AUTH_ENCRYPTION_SECRET",
                "PLATFORM_ADMIN_PASSWORD",
            ):
                self.assertNotEqual(one[key], two[key])
            self.assertNotEqual(
                one["COMPOSE_PROJECT_NAME"], two["COMPOSE_PROJECT_NAME"]
            )

    def test_rejects_injected_values(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            for email, project in [
                ("a@b\nKEY=bad", "valid"),
                ("a@b", "bad/project"),
                ("a${SECRET}@b", "valid"),
            ]:
                with self.assertRaises(ValueError):
                    installation.prepare(Path(tmp) / "instance", email, project)

    def test_start_order_and_no_destructive_commands(self):
        with patch.object(installation, "compose") as command:
            installation.start("/some/runtime")
        calls = [call.args[1:] for call in command.call_args_list]
        self.assertEqual(calls[0], ("config", "--quiet"))
        self.assertEqual(calls[1], ("pull",))
        self.assertEqual(calls[-1], ("ps",))
        self.assertIn("--wait", calls[-2])
        self.assertNotIn("down", str(calls))
        self.assertNotIn("rmtree", str(calls))


if __name__ == "__main__":
    unittest.main()
