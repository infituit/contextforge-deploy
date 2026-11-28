#!/usr/bin/env python3
"""Create the bounded ContextForge admin tool bundle; never reconcile drift."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class BootstrapError(Exception):
    """Safe, credential-free operator error."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise BootstrapError("HTTP redirect refused; configure the canonical URL")


def field(record, snake):
    camel = re.sub(r"_([a-z])", lambda m: m[1].upper(), snake)
    return record.get(snake, record.get(camel))


def resource_id(record):
    value = record.get("id")
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9-]+", value):
        raise BootstrapError("Response has an invalid resource ID")
    return value


class API:
    def __init__(self, url, token, team_id=None, allow_http=False):
        parsed = urlsplit(url)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise BootstrapError(
                "CONTEXTFORGE_URL must be an HTTP(S) origin without credentials"
            )
        if (
            not allow_http
            and parsed.scheme == "http"
            and parsed.hostname
            not in (
                "127.0.0.1",
                "localhost",
                "::1",
            )
        ):
            raise BootstrapError(
                "Remote HTTP requires explicit --allow-http; prefer HTTPS or a local SSH tunnel"
            )
        self.url = url.rstrip("/")
        self.token = token
        self.team_id = team_id
        self.opener = build_opener(NoRedirect())

    def request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = Request(
            self.url + path,
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with self.opener.open(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            # Never echo response bodies: they may contain submitted credentials.
            raise BootstrapError(
                f"{method} request failed: HTTP {error.code}"
            ) from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise BootstrapError(
                f"{method} request failed: network or JSON response error"
            ) from None

    def list_all(self, kind):
        result, seen, cursor = [], set(), None
        while True:
            query = {
                "include_pagination": "true",
                "include_inactive": "true",
                "limit": 100,
            }
            if cursor:
                query["cursor"] = cursor
            page = self.request("GET", "/" + kind + "?" + urlencode(query))
            if (
                not isinstance(page, dict)
                or not isinstance(page.get(kind), list)
                or "nextCursor" not in page
            ):
                raise BootstrapError("List response lacks explicit pagination metadata")
            result.extend(page[kind])
            cursor = page["nextCursor"]
            if cursor is None:
                return result
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise BootstrapError("List response has an invalid or repeated cursor")
            seen.add(cursor)


def find(records, name):
    matches = [r for r in records if isinstance(r, dict) and r.get("name") == name]
    if len(matches) > 1:
        raise BootstrapError("Multiple exact-name matches; resolve ambiguity manually")
    return matches[0] if matches else None


def tool_spec(definition, internal_url):
    return {
        "name": definition["name"],
        "url": internal_url + definition["path"],
        "description": "ContextForge "
        + definition["name"].removeprefix("contextforge-admin-")
        + " operation.",
        "integration_type": "REST",
        "request_type": definition["request_type"],
        "input_schema": definition["input_schema"],
        "visibility": "private",
    }


def check_tool(record, spec):
    for key, value in spec.items():
        if field(record, key) != value:
            raise BootstrapError(
                f"Existing tool differs in {key}; no overwrite performed"
            )
    auth = record.get("auth") or {}
    if field(auth, "auth_type") != "bearer" or record.get("enabled") is not True:
        raise BootstrapError("Existing tool authentication or enabled state differs")
    # These fields could change invocation semantics despite an identical basic schema.
    for key in (
        "gateway_id",
        "headers",
        "base_url",
        "path_template",
        "query_mapping",
        "header_mapping",
        "plugin_chain_pre",
        "plugin_chain_post",
        "jsonpath_filter",
        "tool_validation_policy",
    ):
        if field(record, key):
            raise BootstrapError(
                f"Existing tool has unexpected {key}; no overwrite performed"
            )
    resource_id(record)


def check_server(record, spec, ids):
    if any(field(record, key) != value for key, value in spec.items()):
        raise BootstrapError(
            "Existing server configuration differs; no overwrite performed"
        )
    associated = field(record, "associated_tool_ids")
    if (
        not isinstance(associated, list)
        or set(associated) != set(ids)
        or record.get("enabled") is not True
    ):
        raise BootstrapError(
            "Existing server tool IDs or enabled state differ; no overwrite performed"
        )
    for key in (
        "associated_resources",
        "associated_prompts",
        "associated_a2a_agents",
        "instructions",
        "oauth_enabled",
    ):
        if field(record, key):
            raise BootstrapError(
                f"Existing server has unexpected {key}; no overwrite performed"
            )
    resource_id(record)


def bootstrap(api, definitions):
    if definitions.get("definition_version") != 1 or len(definitions["tools"]) != 11:
        raise BootstrapError("Unsupported management definition bundle")
    tools = api.list_all("tools")
    servers = api.list_all("servers")
    planned = []
    # Preflight all existing resources before the first write.
    for definition in definitions["tools"]:
        spec = tool_spec(definition, definitions["internal_url"])
        if api.team_id:
            spec["team_id"] = api.team_id
        existing = find(tools, spec["name"])
        if existing:
            existing = api.request("GET", "/tools/" + resource_id(existing))
            check_tool(existing, spec)
        planned.append((spec, existing))
    server_spec = dict(definitions["server"])
    if api.team_id:
        server_spec["team_id"] = api.team_id
    server = find(servers, server_spec["name"])
    if server:
        if not all(existing for _, existing in planned):
            raise BootstrapError(
                "Existing server cannot match an incomplete tool bundle"
            )
        server = api.request("GET", "/servers/" + resource_id(server))
        check_server(server, server_spec, [resource_id(r) for _, r in planned])
    ids = []
    for spec, existing in planned:
        if not existing:
            body = {"tool": dict(spec, auth_type="bearer", auth_token=api.token)}
            if api.team_id:
                body["team_id"] = api.team_id
            created = api.request("POST", "/tools", body)
            existing = api.request("GET", "/tools/" + resource_id(created))
            check_tool(existing, spec)
        ids.append(resource_id(existing))
    if not server:
        # v1.1.1 associates entities in register_server before its single commit.
        body = {
            "server": dict(server_spec, associated_tools=ids),
            "visibility": "private",
        }
        if api.team_id:
            body["team_id"] = api.team_id
        server = api.request("POST", "/servers", body)
        server_id = resource_id(server)
        server = api.request("GET", "/servers/" + server_id)
        check_server(server, server_spec, ids)
    return api.url + "/servers/" + resource_id(server) + "/mcp/"


def read_token(path):
    try:
        source = Path(path).expanduser()
        mode = source.stat().st_mode
        if not stat.S_ISREG(mode) or mode & 0o077:
            raise BootstrapError(
                "Token file must be a regular file with mode 0600 or stricter"
            )
        token = source.read_text().strip()
    except (OSError, UnicodeError):
        raise BootstrapError("Cannot read token file") from None
    if not token or any(c.isspace() for c in token):
        raise BootstrapError(
            "Token file must contain only a nonempty token, without Bearer prefix"
        )
    return token


def main():
    parser = argparse.ArgumentParser(
        description="Bootstrap the private ContextForge admin tool bundle (v1.1.1)."
    )
    parser.epilog = "Environment: CONTEXTFORGE_TOKEN_FILE (required, mode 0600); CONTEXTFORGE_URL (default http://127.0.0.1:4444). Explicit invocation creates missing resources; never overwrites drift."
    parser.add_argument(
        "--allow-http",
        action="store_true",
        help="Allow cleartext HTTP to a trusted non-loopback host (exposes bearer token to the network).",
    )
    args = parser.parse_args()
    try:
        path = os.environ.get("CONTEXTFORGE_TOKEN_FILE")
        if not path:
            raise BootstrapError("CONTEXTFORGE_TOKEN_FILE is required")
        api = API(
            os.environ.get("CONTEXTFORGE_URL", "http://127.0.0.1:4444"),
            read_token(path),
            os.environ.get("CONTEXTFORGE_TEAM_ID") or None,
            allow_http=args.allow_http,
        )
        definitions = json.loads(
            Path(__file__).with_name("definitions.v1.json").read_text()
        )
        endpoint = bootstrap(api, definitions)
        print("Management bundle configuration verified: " + endpoint)
        print(
            "Stored bearer token equality and end-to-end MCP calls were not verified."
        )
        return 0
    except BootstrapError as error:
        print("Bootstrap stopped: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
