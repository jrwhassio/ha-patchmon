"""PatchMon 2.1.8 HTTP API. Mutating requests are never retried after timeouts."""

from __future__ import annotations

import asyncio
from urllib.parse import urlsplit, urlunsplit

import aiohttp


class PatchMonError(Exception):
    """An API or planning error safe to display to the user."""


class NotFoundError(PatchMonError):
    """The requested resource was not found (HTTP 404)."""


class AuthenticationError(PatchMonError):
    """Invalid credentials or interactive authentication required."""


class PermissionError(PatchMonError):
    """Missing permissions or licensed modules."""


def normalize_url(value: str) -> str:
    parts = urlsplit(value.strip())
    if (
        parts.scheme not in ("http", "https")
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Use an http(s) URL without credentials, query or fragment")
    path = parts.path.rstrip("/")
    path = path.removesuffix("/api/v1")
    return urlunsplit((parts.scheme, parts.netloc, path, "", "")).rstrip("/")


class PatchMonClient:
    """Use a dedicated local PatchMon user; scoped integration keys are read-only."""

    def __init__(self, session, url, username, password, verify_ssl=True):
        self.session = session
        self.url = normalize_url(url)
        self.username = username
        self.password = password
        self.verify_ssl = verify_ssl
        self.token = None
        self.auth_lock = asyncio.Lock()

    async def _http(self, method, path, body=None, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            async with self.session.request(
                method,
                self.url + "/api/v1" + path,
                json=body,
                headers=headers,
                ssl=self.verify_ssl,
                timeout=aiohttp.ClientTimeout(total=30),
                allow_redirects=False,
            ) as response:
                if response.status == 401:
                    raise AuthenticationError("PatchMon authentication rejected (401)")
                if response.status == 403:
                    raise PermissionError(
                        "PatchMon: permission or module missing (403)"
                    )
                if response.status == 404:
                    raise NotFoundError("PatchMon resource not found (404)")
                if response.status >= 400 or 300 <= response.status < 400:
                    raise PatchMonError(
                        f"PatchMon HTTP {response.status}; check the server"
                    )
                if response.status == 204:
                    return None
                try:
                    return await response.json()
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise PatchMonError("PatchMon returned invalid JSON") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PatchMonError(
                "PatchMon connection failed; a submitted write may have succeeded. Check PatchMon before retrying."
            ) from err

    async def login(self, rejected_token=None):
        async with self.auth_lock:
            if self.token and self.token != rejected_token:
                return
            result = await self._http(
                "POST",
                "/auth/login",
                {"username": self.username, "password": self.password},
            )
            if not isinstance(result, dict) or not result.get("token"):
                raise AuthenticationError(
                    "Local login required; SSO and interactive two-factor login are not supported"
                )
            self.token = result["token"]

    async def request(self, method, path, body=None):
        if not self.token:
            await self.login()
        used_token = self.token
        try:
            return await self._http(method, path, body, used_token)
        except AuthenticationError:
            # A 401 is emitted by authentication middleware BEFORE the handler.
            # Reauthenticate once. Never retry other failures or uncertain writes.
            await self.login(rejected_token=used_token)
            return await self._http(method, path, body, self.token)

    async def hosts(self):
        hosts, offset = [], 0
        while True:
            result = await self.request(
                "GET",
                f"/dashboard/hosts?limit=100&offset={offset}&sort=friendly_name&order=asc",
            )
            if (
                not isinstance(result, dict)
                or not isinstance(result.get("items"), list)
                or not isinstance(result.get("total"), int)
            ):
                raise PatchMonError(
                    "Unexpected PatchMon hosts response (2.1.8 API required)"
                )
            page = result["items"]
            if not page and offset < result["total"]:
                raise PatchMonError("Incomplete host inventory")
            for host in page:
                if (
                    not isinstance(host, dict)
                    or not host.get("id")
                    or not isinstance(host.get("updatesCount"), int)
                ):
                    raise PatchMonError(
                        "Invalid host inventory; refusing to infer update counts"
                    )
            hosts.extend(page)
            offset += len(page)
            if offset >= result["total"]:
                return {h["id"]: h for h in hosts}
            if offset > 100000:
                raise PatchMonError("Host pagination did not terminate")

    async def active_runs(self):
        result = await self.request("GET", "/patching/runs/active")
        if not isinstance(result, dict) or not isinstance(result.get("runs"), list):
            raise PatchMonError("Unexpected active runs response")
        return result["runs"]

    async def policies(self):
        result = await self.request("GET", "/patching/policies")
        if not isinstance(result, list):
            raise PatchMonError("Unexpected policies response")
        return result

    async def validate(self):
        await self.login()
        await self.hosts()
        await self.active_runs()
        await self.policies()
