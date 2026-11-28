"""Offline contract tests: no ContextForge service or third-party dependencies."""

import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

MODULE = Path(__file__).resolve().parents[1] / "mcp" / "management"
spec = importlib.util.spec_from_file_location(
    "management_bootstrap", MODULE / "bootstrap.py"
)
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)
DEFINITIONS = json.loads((MODULE / "definitions.v1.json").read_text())


class MockHTTP:
    def __init__(self):
        self.tools = {}
        self.servers = {}
        self.requests = []

    def open(self, request, timeout):
        body = json.loads(request.data) if request.data else None
        method = request.get_method()
        path = urlsplit(request.full_url).path
        self.requests.append((method, path, body))
        assert request.get_header("Authorization") == "Bearer offline-test-token"
        assert timeout == 30
        parts = path.strip("/").split("/")
        records = getattr(self, parts[0])
        if method == "GET" and len(parts) == 1:
            query = parse_qs(urlsplit(request.full_url).query)
            assert query["include_pagination"] == ["true"]
            assert query["include_inactive"] == ["true"]
            result = {parts[0]: list(records.values()), "nextCursor": None}
        elif method == "GET":
            result = records[parts[1]]
        elif method == "POST":
            key = "tool" if parts[0] == "tools" else "server"
            result = copy.deepcopy(body[key])
            result["id"] = parts[0] + "-" + str(len(records) + 1)
            result["enabled"] = True
            if key == "tool":
                assert result.pop("auth_type") == "bearer"
                assert result.pop("auth_token") == "offline-test-token"
                result["auth"] = {"authType": "bearer", "token": "********"}
            else:
                assert body["visibility"] == "private"
                assert len(result.pop("associated_tools")) == 11
                result["associatedToolIds"] = body["server"]["associated_tools"]
            records[result["id"]] = result
        elif method == "PUT":
            assert set(body) == {"associatedTools"}
            records[parts[1]]["associatedToolIds"] = body["associatedTools"]
            result = records[parts[1]]
        else:
            raise AssertionError("unexpected request")
        return io.BytesIO(json.dumps(result).encode())


class ManagementBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.http = MockHTTP()
        self.api = bootstrap.API("http://127.0.0.1:4444", "offline-test-token")
        self.api.opener = self.http

    def run_bundle(self):
        return bootstrap.bootstrap(self.api, DEFINITIONS)

    def test_create_readback_and_idempotent_rerun(self):
        endpoint = self.run_bundle()
        self.assertEqual(endpoint, "http://127.0.0.1:4444/servers/servers-1/mcp/")
        self.assertEqual(len(self.http.tools), 11)
        self.assertEqual(len(self.http.servers["servers-1"]["associatedToolIds"]), 11)
        self.http.requests.clear()
        self.assertEqual(self.run_bundle(), endpoint)
        self.assertTrue(all(method == "GET" for method, _, _ in self.http.requests))

    def test_every_tool_matches_expected_method_and_path(self):
        expected = {
            "health": ("GET", "/health"),
            "list-gateways": ("GET", "/gateways"),
            "get-gateway": ("GET", "/gateways/{gateway_id}"),
            "create-gateway": ("POST", "/gateways"),
            "update-gateway": ("PUT", "/gateways/{gateway_id}"),
            "list-servers": ("GET", "/servers"),
            "get-server": ("GET", "/servers/{server_id}"),
            "create-server": ("POST", "/servers"),
            "update-server": ("PUT", "/servers/{server_id}"),
            "list-tools": ("GET", "/tools"),
            "get-tool": ("GET", "/tools/{tool_id}"),
        }
        self.assertEqual(len(DEFINITIONS["tools"]), len(expected))
        for tool in DEFINITIONS["tools"]:
            self.assertEqual(
                (tool["request_type"], tool["path"]),
                expected[tool["name"].removeprefix("contextforge-admin-")],
            )
        create = next(
            t for t in DEFINITIONS["tools"] if t["name"].endswith("create-server")
        )
        self.assertEqual(
            set(create["input_schema"]["required"]), {"server", "visibility"}
        )

    def test_server_create_binds_ids_without_followup_put(self):
        self.run_bundle()
        create = next(
            body
            for method, path, body in self.http.requests
            if method == "POST" and path == "/servers"
        )
        self.assertEqual(create["server"]["associated_tools"], list(self.http.tools))
        self.assertEqual(create["server"]["visibility"], "private")
        self.assertFalse(any(method == "PUT" for method, _, _ in self.http.requests))

    def test_explicit_http_opt_in_and_team_scope(self):
        api = bootstrap.API(
            "http://trusted.invalid:4444",
            "offline-test-token",
            team_id="offline-team",
            allow_http=True,
        )
        api.opener = self.http
        bootstrap.bootstrap(api, DEFINITIONS)
        for method, _, body in self.http.requests:
            if method == "POST":
                self.assertEqual(body["team_id"], "offline-team")

    def test_help_needs_no_token_or_http(self):
        with (
            patch("sys.argv", ["bootstrap.py", "--help"]),
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            with self.assertRaises(SystemExit) as caught:
                bootstrap.main()
            self.assertEqual(caught.exception.code, 0)
            self.assertIn("--allow-http", output.getvalue())

    def test_existing_tool_drift_preflight_has_no_writes(self):
        self.run_bundle()
        for key, value in [
            ("url", "http://different.invalid"),
            ("input_schema", {}),
            ("visibility", "public"),
            ("enabled", False),
            ("headers", {"X-Test": "unexpected"}),
        ]:
            with self.subTest(field=key):
                saved = copy.deepcopy(self.http.tools)
                self.http.tools["tools-1"][key] = value
                self.http.requests.clear()
                with self.assertRaises(bootstrap.BootstrapError):
                    self.run_bundle()
                self.assertTrue(all(m == "GET" for m, _, _ in self.http.requests))
                self.http.tools = saved

    def test_existing_server_drift_is_not_replaced(self):
        self.run_bundle()
        self.http.servers["servers-1"]["associatedToolIds"] = ["unrelated-id"]
        self.http.requests.clear()
        with self.assertRaises(bootstrap.BootstrapError):
            self.run_bundle()
        self.assertTrue(all(m == "GET" for m, _, _ in self.http.requests))

    def test_duplicate_names_rejected(self):
        self.run_bundle()
        self.http.tools["duplicate"] = dict(self.http.tools["tools-1"], id="duplicate")
        with self.assertRaises(bootstrap.BootstrapError):
            self.run_bundle()

    def test_partial_tools_without_server_can_resume(self):
        self.run_bundle()
        self.http.servers.clear()
        del self.http.tools["tools-11"]
        self.http.requests.clear()
        self.run_bundle()
        self.assertEqual(
            sum(m == "POST" and p == "/tools" for m, p, _ in self.http.requests), 1
        )

    def test_pagination_is_complete_and_rejects_missing_metadata(self):
        pages = [
            {"tools": [{"name": "first"}], "nextCursor": "second"},
            {"tools": [{"name": "last"}], "nextCursor": None},
        ]
        with patch.object(self.api, "request", side_effect=pages) as request:
            self.assertEqual(len(self.api.list_all("tools")), 2)
            self.assertIn("cursor=second", request.call_args.args[1])
        for page in ([], {"tools": []}, {"tools": [], "nextCursor": "loop"}):
            with (
                self.subTest(page=page),
                patch.object(self.api, "request", return_value=page),
            ):
                with self.assertRaises(bootstrap.BootstrapError):
                    self.api.list_all("tools")

    def test_readback_drift_is_detected(self):
        original = self.http.open

        def open_with_drift(request, timeout):
            result = original(request, timeout)
            if (
                request.get_method() == "POST"
                and urlsplit(request.full_url).path == "/tools"
            ):
                self.http.tools["tools-1"]["enabled"] = False
            return result

        self.http.open = open_with_drift
        with self.assertRaises(bootstrap.BootstrapError):
            self.run_bundle()
        self.assertEqual(len(self.http.tools), 1)

    def test_errors_do_not_disclose_credentials(self):
        error = HTTPError(
            "http://localhost",
            422,
            "offline-test-token",
            {},
            io.BytesIO(b"offline-test-token"),
        )
        with patch.object(self.api.opener, "open", side_effect=error):
            with self.assertRaises(bootstrap.BootstrapError) as caught:
                self.api.request("POST", "/tools", {"auth_token": self.api.token})
        self.assertNotIn(self.api.token, str(caught.exception))
        self.assertIn("422", str(caught.exception))

    def test_token_file_and_url_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            token = Path(directory) / "token"
            token.write_text("offline-test-token\n")
            token.chmod(0o600)
            self.assertEqual(bootstrap.read_token(token), "offline-test-token")
            token.chmod(0o644)
            with self.assertRaises(bootstrap.BootstrapError):
                bootstrap.read_token(token)
            token.chmod(0o600)
            token.write_text("Bearer offline-test-token")
            with self.assertRaises(bootstrap.BootstrapError):
                bootstrap.read_token(token)
        for url in (
            "http://example.invalid",
            "https://user:pass@example.invalid",
            "https://example.invalid/path",
        ):
            with self.subTest(url=url), self.assertRaises(bootstrap.BootstrapError):
                bootstrap.API(url, "offline-test-token")
        with self.assertRaises(bootstrap.BootstrapError):
            bootstrap.NoRedirect().redirect_request(
                None, None, 302, "", {}, "https://example.invalid"
            )


if __name__ == "__main__":
    unittest.main()
