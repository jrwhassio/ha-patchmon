import pytest
from aiohttp import ClientSession, web

from custom_components.patchmon.api import (
    AuthenticationError,
    NotFoundError,
    PatchMonClient,
    PatchMonError,
    PermissionError,
    normalize_url,
)


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://patchmon.test/", "https://patchmon.test"),
        ("https://x/proxy/api/v1/", "https://x/proxy"),
    ],
)
def test_normalize_url(url, expected):
    assert normalize_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "ftp://test",
        "http://user:pass@test",
        "http://test?secret=x",
        "http://test#token",
        "patchmon.local",
    ],
)
def test_invalid_url(url):
    with pytest.raises(ValueError):
        normalize_url(url)


async def test_api_pagination_and_auth(aiohttp_server):
    calls = []

    async def login(request):
        assert await request.json() == {"username": "ha", "password": "test"}
        return web.json_response({"token": "access"})

    async def hosts(request):
        assert request.headers["Authorization"] == "Bearer access"
        offset = int(request.query["offset"])
        calls.append(offset)
        return web.json_response(
            {"items": [{"id": str(offset), "updatesCount": 0}], "total": 2}
        )

    app = web.Application()
    app.router.add_post("/api/v1/auth/login", login)
    app.router.add_get("/api/v1/dashboard/hosts", hosts)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        client = PatchMonClient(session, str(server.make_url("")), "ha", "test")
        assert len(await client.hosts()) == 2
    assert calls == [0, 1]


@pytest.mark.parametrize(
    "status, error",
    [(403, PermissionError), (404, NotFoundError), (500, PatchMonError), (302, PatchMonError)],
)
async def test_write_not_retried_on_error(aiohttp_server, status, error):
    count = 0

    async def trigger(request):
        nonlocal count
        count += 1
        return web.Response(status=status)

    app = web.Application()
    app.router.add_post("/api/v1/patching/trigger", trigger)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        client = PatchMonClient(session, str(server.make_url("")), "ha", "test")
        client.token = "access"
        with pytest.raises(error):
            await client.request("POST", "/patching/trigger", {})
    assert count == 1


async def test_401_refreshes_once(aiohttp_server):
    count = 0

    async def login(request):
        return web.json_response({"token": "new"})

    async def hosts(request):
        nonlocal count
        count += 1
        if request.headers["Authorization"] != "Bearer new":
            return web.Response(status=401)
        return web.json_response({"ok": True})

    app = web.Application()
    app.router.add_post("/api/v1/auth/login", login)
    app.router.add_get("/api/v1/test", hosts)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        client = PatchMonClient(session, str(server.make_url("")), "ha", "test")
        client.token = "old"
        assert await client.request("GET", "/test") == {"ok": True}
    assert count == 2


async def test_interactive_auth_rejected(aiohttp_server):
    async def login(request):
        return web.json_response({"requiresTfa": True, "tfaTicket": "secret"})

    app = web.Application()
    app.router.add_post("/api/v1/auth/login", login)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        with pytest.raises(AuthenticationError):
            await PatchMonClient(
                session, str(server.make_url("")), "ha", "test"
            ).login()
