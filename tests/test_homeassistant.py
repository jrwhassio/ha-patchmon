"""Exercise actual HA loading, entities, actions, persistence and unload."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as entity_reg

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
    assert len([e for e in entity_reg.async_entries_for_config_entry(
        entity_reg.async_get(hass), entry.entry_id
    ) if not e.disabled_by and hass.states.get(e.entity_id)]) == 26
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
    coordinator.planner.queue.assert_awaited_once_with(HOST, automatic=True)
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


async def test_missing_historical_run_reload_preserves_guard(hass, api):
    from custom_components.patchmon.api import NotFoundError

    entry = await add_entry(hass, api)
    item = entry.runtime_data.planner.host_state(HOST)
    item["guard"] = {"state": "submitted", "run_id": "missing"}
    item["enabled"] = True
    await entry.runtime_data.store.async_save(entry.runtime_data.planner.state)
    api.request.side_effect = NotFoundError("404")
    with patch("custom_components.patchmon.PatchMonClient", return_value=api):
        assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.planner.state[HOST]["guard"]["run_id"] == "missing"
    assert entry.runtime_data.planner.state[HOST]["last_status"] == "not_found"
    assert all(c.args[0] == "GET" for c in api.request.call_args_list)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_connection_failure_and_recovery(hass, api):
    entry = await add_entry(hass, api)
    hosts = api.hosts.return_value
    api.hosts.side_effect = PatchMonError("connection failed")
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert not entry.runtime_data.last_update_success
    assert all(
        s.state == "unavailable"
        for s in hass.states.async_all()
        if s.attributes.get("host_id") == HOST
    )
    api.hosts.side_effect = None
    api.hosts.return_value = hosts
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert entry.runtime_data.last_update_success
    assert any(
        s.state == "4" for s in hass.states.async_all() if s.name == "Paperless Updates"
    )
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reconfigure_credentials_keeps_device_and_entities(hass, api):
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

    entry = await add_entry(hass, api)
    before = {
        e.entity_id: e.unique_id
        for e in er.async_get(hass).entities.values()
        if e.config_entry_id == entry.entry_id
    }
    devices_before = {
        d.id
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    }
    with (
        patch(
            "custom_components.patchmon.config_flow.PatchMonClient", return_value=api
        ),
        patch("custom_components.patchmon.PatchMonClient", return_value=api),
    ):
        result = await hass.config_entries.flow.async_init(
            "patchmon",
            context={"source": "reconfigure", "entry_id": entry.entry_id},
            data={
                "url": "https://patchmon.test",
                "username": "newuser",
                "password": "newpassword",
                "verify_ssl": True,
            },
        )
        assert result["type"] == "abort", result
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["username"] == "newuser"
    assert before == {
        e.entity_id: e.unique_id
        for e in er.async_get(hass).entities.values()
        if e.config_entry_id == entry.entry_id
    }
    assert devices_before == {
        d.id
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    }
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_weekly_action_preserves_host_identity_and_disables_auto(hass, api):
    entry = await add_entry(hass, api)
    api.request.side_effect = [
        {"id": "weekly-policy"},
        {"id": "assignment"},
    ]
    planner = entry.runtime_data.planner
    planner.host_state(HOST)["plan"] = {"policy_id": "old", "fixed_time": "03:00"}
    await planner.set_enabled(HOST, True)
    response = await hass.services.async_call(
        "patchmon",
        "configure_weekly",
        {
            "config_entry_id": entry.entry_id,
            "host_id": HOST,
            "fixed_time": "23:00",
            "weekdays": [0, 4],
            "timezone": "Europe/Berlin",
            "security_mode": "immediate",
        },
        blocking=True,
        return_response=True,
    )
    assert response["weekdays"] == [0, 4]
    assert response["security_mode"] == "immediate"
    assert not planner.host_state(HOST)["enabled"]
    assert "plan" not in planner.host_state(HOST)
    assert planner.host_state(HOST)["weekly_plan"]["weekdays"] == [0, 4]
    assert len([e for e in entity_reg.async_entries_for_config_entry(
        entity_reg.async_get(hass), entry.entry_id
    ) if not e.disabled_by and hass.states.get(e.entity_id)]) == 26


async def test_immediate_security_action_creates_selective_run(hass, api):
    entry = await add_entry(hass, api)
    client = entry.runtime_data.planner
    policy_id = "weekly-policy"
    client.host_state(HOST)["weekly_plan"] = {
        "policy_id": policy_id,
        "fixed_time": "23:00",
        "weekdays": [0, 4],
        "timezone": "Europe/Berlin",
        "security_mode": "immediate",
    }
    api.security_packages.return_value = ["openssl"]

    async def request(method, path, body=None):
        if path.startswith("/patching/preview-run"):
            return {
                "policy_id": policy_id,
                "patch_delay_type": "fixed_time",
                "run_at_iso": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            }
        if path == "/patching/trigger":
            assert body["patch_type"] == "patch_package"
            assert body["package_names"] == ["openssl"]
            assert body["schedule_override"] == "immediate"
            return {
                "queued": True,
                "patch_run_id": "security-run",
                "run_at": datetime.now(UTC).isoformat(),
            }
        if path == "/patching/runs/security-run":
            return {"status": "running"}
        raise AssertionError((method, path))

    api.request.side_effect = request
    result = await hass.services.async_call(
        "patchmon",
        "create_patch",
        {"config_entry_id": entry.entry_id, "host_id": HOST},
        blocking=True,
        return_response=True,
    )
    assert result["patch_run_id"] == "security-run"
    assert client.host_state(HOST)["guard"]["patch_type"] == "patch_package"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_native_device_editor_weekly_and_reload(hass, api):
    entry = await add_entry(hass, api)
    planner = entry.runtime_data.planner

    def entity(suffix):
        return next(
            s.entity_id for s in hass.states.async_all()
            if s.name == f"Paperless {suffix}"
        )

    async def call(domain, service, suffix, **data):
        await hass.services.async_call(
            domain, service, {"entity_id": entity(suffix), **data}, blocking=True
        )
        await hass.async_block_till_done()

    def state(suffix):
        return hass.states.get(entity(suffix)).state

    assert state("Planungsart (Entwurf)") == "Wochenplan"
    assert state("Planstatus") == "Kein Plan"
    await call("text", "set_value", "Patchstart HH:MM (Entwurf)", value="23:15")
    await call("switch", "turn_on", "Wochenplan Montag (Entwurf)")
    await call("switch", "turn_on", "Wochenplan Freitag (Entwurf)")
    await call("text", "set_value", "Zeitzone Wochenplan (Entwurf)", value="Europe/Berlin")
    await call(
        "select", "select_option", "Sicherheitsupdates (Entwurf)",
        option="Sofort (nur Sicherheitspakete)",
    )
    assert state("Planstatus") == "Entwurf – Übernahme erforderlich"
    assert state("Wochenplan Montag (Entwurf)") == "on"
    assert state("Automatisch Patchauftrag erstellen") == "off"
    assert not planner.host_state(HOST).get("weekly_plan")
    api.request.assert_not_called()
    with pytest.raises(HomeAssistantError):
        await call("switch", "turn_on", "Automatisch Patchauftrag erstellen")
    with pytest.raises(HomeAssistantError):
        await call("button", "press", "Patchauftrag erstellen")
    api.request.assert_not_called()

    # Real HA config-entry reload retains the local draft and entity IDs.
    before = entity("Patchstart HH:MM (Entwurf)")
    with patch("custom_components.patchmon.PatchMonClient", return_value=api):
        assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    planner = entry.runtime_data.planner
    assert entity("Patchstart HH:MM (Entwurf)") == before
    assert state("Patchstart HH:MM (Entwurf)") == "23:15"
    assert planner.host_state(HOST)["draft"]["weekdays"] == [0, 4]
    api.request.side_effect = [{"id": "weekly-policy"}, {"id": "assignment"}]
    await call("button", "press", "Patchplan übernehmen")
    item = planner.host_state(HOST)
    assert item["weekly_plan"]["weekdays"] == [0, 4]
    assert item["weekly_plan"]["security_mode"] == "immediate"
    assert not item["enabled"] and not item["weekly_enabled"]
    assert "draft" not in item and "plan_needs_review" not in item
    assert state("Planstatus") == "Übernommen"
    assert state("Geplanter Patchstart") != "unknown"
    assert len(api.request.call_args_list) == 2
    assert all(c.args[1] != "/patching/trigger" for c in api.request.call_args_list)
    await call("switch", "turn_off", "Wochenplan Freitag (Entwurf)")
    assert state("Wochenplan Freitag (Entwurf)") == "off"
    await call("button", "press", "Entwurf verwerfen")
    assert state("Wochenplan Freitag (Entwurf)") == "on"
    assert state("Automatisch Patchauftrag erstellen") == "off"
    # Native opt-in works after explicit apply, without triggering an empty inventory.
    api.hosts.return_value[HOST].update(updatesCount=0, securityUpdatesCount=0)
    await call("switch", "turn_on", "Automatisch Patchauftrag erstellen")
    assert state("Automatisch Patchauftrag erstellen") == "on"
    await call("switch", "turn_off", "Automatisch Patchauftrag erstellen")
    assert state("Automatisch Patchauftrag erstellen") == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_native_mode_delay_and_validation(hass, api):
    entry = await add_entry(hass, api)

    def entity(suffix):
        return next(
            s.entity_id for s in hass.states.async_all()
            if s.name == f"Paperless {suffix}"
        )

    async def call(domain, service, suffix, **data):
        await hass.services.async_call(
            domain, service, {"entity_id": entity(suffix), **data}, blocking=True
        )
        await hass.async_block_till_done()

    # Empty week cannot be applied, even after explicitly saving a local draft.
    await call("text", "set_value", "Patchstart HH:MM (Entwurf)", value="22:00")
    with pytest.raises(HomeAssistantError):
        await call("button", "press", "Patchplan übernehmen")
    assert hass.states.get(entity("Planstatus")).state == "Entwurf fehlerhaft – prüfen"
    api.request.assert_not_called()
    await call("select", "select_option", "Planungsart (Entwurf)", option="Verzögerung")
    await call("number", "set_value", "Verzögerung (Entwurf)", value=45)
    assert hass.states.get(entity("Sicherheitsupdates (Entwurf)")).state == "unavailable"
    api.request.side_effect = [{"id": "delayed-policy"}, {"id": "assignment"}]
    await call("button", "press", "Patchplan übernehmen")
    item = entry.runtime_data.planner.host_state(HOST)
    assert item["plan"]["delay_minutes"] == 45
    assert not item["enabled"]
    assert item["plan"]["fixed_time"] is None
    assert await hass.config_entries.async_unload(entry.entry_id)
