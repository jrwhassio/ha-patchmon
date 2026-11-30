"""Exercise actual HA 2026.11 loading, entities, actions, persistence and unload."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries, ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.patchmon.api import PatchMonError

HOST = "1e82d972-2159-475a-bb7d-1b2f57294d27"


@pytest.fixture
async def hass(tmp_path):
    instance = HomeAssistant(str(tmp_path))
    instance.config.time_zone = "Europe/Berlin"
    loader.async_setup(instance)
    instance.config_entries = ConfigEntries(instance, {})
    from homeassistant.bootstrap import async_load_base_functionality

    assert await async_load_base_functionality(instance)
    # The HTTP client is independently tested against a real local aiohttp server.
    # Avoid host network discovery in this restricted test container.
    with (
        patch("custom_components.patchmon.async_get_clientsession", return_value=None),
        patch(
            "custom_components.patchmon.config_flow.async_get_clientsession",
            return_value=None,
        ),
    ):
        yield instance
    await instance.async_stop()
    await instance.async_block_till_done()


@pytest.fixture
def api():
    client = AsyncMock()
    client.url = "https://patchmon.test"
    client.hosts.return_value = {
        HOST: {
            "id": HOST,
            "friendly_name": "Paperless",
            "hostname": "paperless",
            "os_type": "Debian GNU/Linux",
            "agent_version": "2.1.8",
            "updatesCount": 4,
            "securityUpdatesCount": 1,
            "effectiveStatus": "active",
            "isStale": False,
            "last_update": datetime.now(UTC).isoformat(),
            "needs_reboot": False,
        }
    }
    client.active_runs.return_value = []
    client.policies.return_value = []
    return client


async def add_entry(hass, api):
    with (
        patch(
            "custom_components.patchmon.config_flow.PatchMonClient", return_value=api
        ),
        patch("custom_components.patchmon.PatchMonClient", return_value=api),
    ):
        result = await hass.config_entries.flow.async_init(
            "patchmon",
            context={"source": "user"},
            data={
                "url": "https://patchmon.test",
                "username": "ha",
                "password": "test",
                "verify_ssl": True,
            },
        )
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.state is ConfigEntryState.LOADED
        return entry


async def test_load_entities_schedule_patch_and_reload(hass, api):
    entry = await add_entry(hass, api)
    states = hass.states.async_all()
    assert len([s for s in states if s.attributes.get("host_id") == HOST]) == 12
    update_sensor = next(
        s
        for s in states
        if s.entity_id.startswith("sensor.") and s.name == "Paperless Updates"
    )
    assert update_sensor.state == "4"
    auto_switch = next(s for s in states if s.entity_id.startswith("switch."))
    assert auto_switch.state == "off"
    api.request.assert_not_called()  # install has no patching side effects
    policy = "878a73d9-05c5-4273-9889-a02d3d244139"
    run_at = (datetime.now(UTC) + timedelta(hours=2)).isoformat()

    async def request(method, path, body=None):
        if path == "/patching/policies":
            return {"id": policy, **body}
        if path.endswith("/assignments"):
            return {"id": "assignment"}
        if path.startswith("/patching/preview-run"):
            return {
                "policy_id": policy,
                "patch_delay_type": "fixed_time",
                "run_at_iso": run_at,
            }
        if path == "/patching/trigger":
            return {"queued": True, "patch_run_id": "run", "run_at": run_at}
        if path == "/patching/runs/run":
            return {"status": "scheduled", "completed_at": ""}
        raise AssertionError((method, path))

    api.request.side_effect = request
    result = await hass.services.async_call(
        "patchmon",
        "configure_schedule",
        {"config_entry_id": entry.entry_id, "host_id": HOST, "fixed_time": "03:00"},
        blocking=True,
        return_response=True,
    )
    assert result["fixed_time"] == "03:00"
    text = next(s for s in hass.states.async_all() if s.entity_id.startswith("text."))
    assert text.state == "03:00"
    result = await hass.services.async_call(
        "patchmon",
        "create_patch",
        {"config_entry_id": entry.entry_id, "host_id": HOST},
        blocking=True,
        return_response=True,
    )
    assert result["patch_run_id"] == "run"
    assert entry.runtime_data.planner.state[HOST]["guard"]["state"] == "submitted"
    with patch("custom_components.patchmon.PatchMonClient", return_value=api):
        assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.runtime_data.planner.state[HOST]["guard"]["state"] == "submitted"
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_config_errors_are_displayed(hass, api):
    from custom_components.patchmon.api import AuthenticationError, PermissionError

    for error, expected in [
        (AuthenticationError("bad"), "invalid_auth"),
        (PermissionError("bad"), "missing_permission"),
        (PatchMonError("bad"), "cannot_connect"),
    ]:
        api.validate.side_effect = error
        with patch(
            "custom_components.patchmon.config_flow.PatchMonClient", return_value=api
        ):
            result = await hass.config_entries.flow.async_init(
                "patchmon",
                context={"source": "user"},
                data={
                    "url": "https://patchmon.test",
                    "username": "ha",
                    "password": "test",
                    "verify_ssl": True,
                },
            )
        assert result["errors"] == {"base": expected}


async def test_automatic_planning_opt_in(hass, api):
    entry = await add_entry(hass, api)
    coordinator = entry.runtime_data
    coordinator.planner.state[HOST]["plan"] = {
        "policy_id": "policy",
        "fixed_time": "03:00",
    }
    coordinator.planner.queue = AsyncMock(return_value={})
    await coordinator.async_refresh()
    coordinator.planner.queue.assert_not_called()
    await coordinator.planner.set_enabled(HOST, True)
    await coordinator.async_refresh()
    coordinator.planner.queue.assert_awaited_once_with(HOST)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_new_hosts_discovered_and_removed_hosts_unavailable(hass, api):
    entry = await add_entry(hass, api)
    second = "d537a710-10ab-4bb6-b815-8f7f5c4930b4"
    api.hosts.return_value[second] = {
        **api.hosts.return_value[HOST],
        "id": second,
        "friendly_name": "OMV",
    }
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert any(s.name == "OMV Updates" for s in hass.states.async_all())
    del api.hosts.return_value[HOST]
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert all(
        s.state == "unavailable"
        for s in hass.states.async_all()
        if s.attributes.get("host_id") == HOST
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
