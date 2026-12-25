"""Real Chromium smoke test of native device controls in an isolated HA frontend."""

import asyncio
import json
import os
import socket
import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from homeassistant import loader
from homeassistant.auth.const import GROUP_ID_ADMIN
from homeassistant.bootstrap import async_from_config_dict
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from test_homeassistant import HOST, add_entry

pytestmark = pytest.mark.skipif(
    os.environ.get("PATCHMON_BROWSER_TEST") != "1",
    reason="Browser job requires Chromium and the Home Assistant frontend",
)


async def test_device_page_in_chromium(tmp_path):
    from homeassistant.components.http.config import async_get_and_load_store
    from playwright.async_api import async_playwright, expect

    # Only the disposable lab binds to loopback; no production host is contacted.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    storage = tmp_path / ".storage"
    storage.mkdir()
    (storage / "onboarding").write_text(json.dumps({
        "version": 4,
        "minor_version": 1,
        "key": "onboarding",
        "data": {"done": ["user", "core_config", "analytics", "integration"]},
    }), encoding="utf-8")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    config = {
        "homeassistant": {
            "name": "PatchMon UI Test",
            "latitude": 0.0,
            "longitude": 0.0,
            "elevation": 0,
            "unit_system": "metric",
            "time_zone": "Europe/Berlin",
            "currency": "EUR",
            "country": "DE",
            "language": "en",
        },
        "http": {"server_host": "127.0.0.1", "server_port": port},
        "frontend": {},
    }
    api = AsyncMock()
    api.url = "https://patchmon.test"
    api.hosts.return_value = {HOST: {
        "id": HOST, "friendly_name": "Paperless", "hostname": "paperless",
        "os_type": "Debian GNU/Linux", "agent_version": "2.1.8",
        "updatesCount": 4, "securityUpdatesCount": 1,
        "effectiveStatus": "active", "isStale": False,
        "last_update": datetime.now(UTC).isoformat(), "needs_reboot": False,
    }}
    api.active_runs.return_value = []
    api.policies.return_value = []
    try:
        assert await async_from_config_dict(config, hass) is hass
        assert "frontend" in hass.config.components
        owner = await hass.auth.async_create_user("UI Test", group_ids=[GROUP_ID_ADMIN])
        token = await hass.auth.async_create_refresh_token(owner, client_id=url + "/")
        access = hass.auth.async_create_access_token(token)
        entry = await add_entry(hass, api)
        await hass.async_start()
        await hass.async_block_till_done()
        # HA 2026.12 stages its HTTP YAML migration as a trial. Confirm only the
        # disposable loopback listener in the lab before opening the device page.
        http_store = await async_get_and_load_store(hass)
        if http_store.pending is not None:
            await http_store.async_promote_pending()
        device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
        planner = entry.runtime_data.planner

        async def until(predicate):
            for _ in range(100):
                if predicate():
                    return
                await asyncio.sleep(0.1)
            assert predicate(), "Timed out waiting for a real UI action to reach the planner"

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            ctx = await browser.new_context(
                viewport={"width": 1440, "height": 1100},
                locale="en-US",
                storage_state={"cookies": [], "origins": [{
                    "origin": url,
                    "localStorage": [{"name": "hassTokens", "value": json.dumps({
                        "access_token": access,
                        "refresh_token": token.token,
                        "expires_in": 1800,
                        "expires": int(time.time() * 1000) + 1800000,
                        "hassUrl": url,
                        "clientId": url + "/",
                    })}],
                }]},
            )
            page = await ctx.new_page()
            page.on("pageerror", lambda error: print(f"Frontend JavaScript error: {error}"))
            page.on("response", lambda response: print(
                f"Frontend HTTP {response.status}: {response.url.split(chr(63))[0]}"
            ) if response.status >= 400 and response.url.startswith(url) else None)
            try:
                await page.goto(f"{url}/config/devices/device/{device.id}", timeout=90000)
                device_page = page.locator("ha-config-device-page")
                await expect(device_page).to_be_visible(timeout=45000)
                # The actual HA standard frontend, not a mock HTML representation.
                monday = device_page.locator("hui-toggle-entity-row").filter(
                    has_text="Wochenplan Montag (Entwurf)"
                )
                friday = device_page.locator("hui-toggle-entity-row").filter(
                    has_text="Wochenplan Freitag (Entwurf)"
                )
                await expect(monday).to_be_visible(timeout=90000)
                await expect(friday).to_be_visible()
                assert await device_page.locator("hui-select-entity-row").count() >= 2
                assert await device_page.locator("hui-text-entity-row").count() >= 2
                print("Chromium: actual HA device page and native plan controls visible")
                await monday.locator("ha-switch").click()
                await until(lambda: planner.host_state(HOST).get("draft", {}).get("weekdays") == [0])
                await friday.locator("ha-switch").click()
                await until(lambda: planner.host_state(HOST).get("draft", {}).get("weekdays") == [0, 4])
                api.request.assert_not_called()
                assert not planner.host_state(HOST)["enabled"]
                api.request.side_effect = [{"id": "browser-policy"}, {"id": "assignment"}]
                apply_button = device_page.locator("hui-button-entity-row").filter(
                    has_text="Patchplan übernehmen"
                ).locator("ha-button")
                await apply_button.click()
                await until(lambda: bool(planner.host_state(HOST).get("weekly_plan")))
                assert planner.host_state(HOST)["weekly_plan"]["weekdays"] == [0, 4]
                assert not planner.host_state(HOST)["weekly_enabled"]
                assert all(c.args[1] != "/patching/trigger" for c in api.request.call_args_list)
                # The native sensor row combines the label and state in its text.
                status_row = device_page.get_by_role("listitem").filter(has_text="Planstatus")
                await expect(status_row.filter(has_text="Übernommen")).to_be_visible(timeout=10000)
                print("Chromium: native weekday controls and apply button verified")
            finally:
                print(f"Browser final path: {page.url.split(chr(63))[0]}")
                await page.screenshot(path="patchmon-browser-test.png", full_page=True)
                await browser.close()
    finally:
        await hass.async_stop()
        await hass.async_block_till_done()
