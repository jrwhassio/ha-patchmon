"""Stateful safety and API-contract tests; no real servers are patched."""

import asyncio
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from custom_components.patchmon.api import NotFoundError, PatchMonError
from custom_components.patchmon.engine import Planner

HOST = "1e82d972-2159-475a-bb7d-1b2f57294d27"
POLICY = "878a73d9-05c5-4273-9889-a02d3d244139"
RUN = "d537a710-10ab-4bb6-b815-8f7f5c4930b4"


@pytest.fixture
def context():
    host = {
        "id": HOST,
        "friendly_name": "Paperless",
        "os_type": "Debian GNU/Linux",
        "updatesCount": 4,
        "securityUpdatesCount": 1,
        "effectiveStatus": "active",
        "isStale": False,
        "last_update": datetime.now(UTC).isoformat(),
    }
    api = AsyncMock()
    api.hosts.return_value = {HOST: host}
    api.active_runs.return_value = []
    api.policies.return_value = []
    preview = {
        "policy_id": POLICY,
        "patch_delay_type": "fixed_time",
        "run_at_iso": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
    }
    result = {"queued": True, "patch_run_id": RUN, "run_at": preview["run_at_iso"]}

    async def request(method, path, body=None):
        if path == f"/patching/preview-run?host_id={HOST}":
            return preview
        if path == "/patching/trigger":
            return result
        if path == "/patching/policies":
            return {"id": POLICY, **body}
        if path.endswith("/assignments"):
            return [] if method == "GET" else {"id": "assignment"}
        if path == f"/patching/runs/{RUN}":
            return {
                "status": "completed",
                "completed_at": (datetime.now(UTC) - timedelta(minutes=2)).isoformat(),
            }
        raise AssertionError((method, path, body))

    api.request.side_effect = request
    saved = []

    async def save(state):
        saved.append(deepcopy(state))

    planner = Planner(
        api,
        "entry",
        {
            HOST: {
                "enabled": False,
                "plan": {"policy_id": POLICY, "fixed_time": "03:00"},
            }
        },
        save,
    )
    return planner, api, host, preview, saved


async def test_creates_policy_and_assigns_host(context):
    planner, api, *_ = context
    result = await planner.configure(HOST, fixed_time="03:00")
    assert result["policy_id"] == POLICY
    calls = api.request.call_args_list
    assert calls[0].args[2]["patch_delay_type"] == "fixed_time"
    assert calls[0].args[2]["fixed_time_utc"] == "03:00"
    assert calls[1].args[2] == {"target_type": "host", "target_id": HOST}


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"fixed_time": "25:00"},
        {"fixed_time": "3:00"},
        {"delay_minutes": 0},
        {"delay_minutes": True},
        {"fixed_time": "03:00", "delay_minutes": 5},
    ],
)
async def test_invalid_schedule_never_writes(context, kwargs):
    planner, api, *_ = context
    with pytest.raises(PatchMonError):
        await planner.configure(HOST, **kwargs)
    api.request.assert_not_called()


async def test_delayed_policy(context):
    planner, api, *_ = context
    await planner.configure(HOST, delay_minutes=45)
    assert api.request.call_args_list[0].args[2]["delay_minutes"] == 45


async def test_does_not_replace_foreign_direct_policy(context):
    planner, api, *_ = context
    api.policies.return_value = [{"id": POLICY, "name": "Someone else's policy"}]
    api.request.side_effect = None
    api.request.return_value = [{"target_type": "host", "target_id": HOST}]
    with pytest.raises(PatchMonError, match="another direct"):
        await planner.configure(HOST, fixed_time="03:00")
    assert all(c.args[0] == "GET" for c in api.request.call_args_list)


async def test_does_not_modify_shared_owned_policy(context):
    planner, api, *_ = context
    api.policies.return_value = [{"id": POLICY, "name": f"Home Assistant entry {HOST}"}]
    api.request.side_effect = None
    api.request.return_value = [{"target_type": "host_group", "target_id": "group"}]
    with pytest.raises(PatchMonError, match="shared"):
        await planner.configure(HOST, fixed_time="03:00")


async def test_existing_owned_policy_is_updated_without_duplicate_assignment(context):
    planner, api, *_ = context
    api.policies.return_value = [{"id": POLICY, "name": f"Home Assistant entry {HOST}"}]

    async def request(method, path, body=None):
        if method == "GET":
            return [{"target_type": "host", "target_id": HOST}]
        return {"id": POLICY, **body}

    api.request.side_effect = request
    await planner.configure(HOST, fixed_time="04:30")
    assert [c.args[0] for c in api.request.call_args_list] == ["GET", "PUT"]


async def test_write_ahead_guard_and_duplicate_rejection(context):
    planner, api, host, preview, saved = context
    await planner.queue(HOST)
    assert saved[0][HOST]["guard"]["state"] == "submitting"
    assert saved[-1][HOST]["guard"]["run_id"] == RUN
    with pytest.raises(PatchMonError, match="already submitted"):
        await planner.queue(HOST)
    assert (
        sum(c.args[1] == "/patching/trigger" for c in api.request.call_args_list) == 1
    )


async def test_concurrent_requests_create_only_one_run(context):
    planner, api, *_ = context
    results = await asyncio.gather(
        planner.queue(HOST), planner.queue(HOST), return_exceptions=True
    )
    assert sum(isinstance(r, dict) for r in results) == 1
    assert (
        sum(c.args[1] == "/patching/trigger" for c in api.request.call_args_list) == 1
    )


async def test_timeout_guard_survives_restart(context):
    planner, api, host, preview, saved = context
    original = api.request.side_effect

    async def request(method, path, body=None):
        if path == "/patching/trigger":
            raise PatchMonError("connection timed out")
        return await original(method, path, body)

    api.request.side_effect = request
    with pytest.raises(PatchMonError, match="timed out"):
        await planner.queue(HOST)
    restored = Planner(api, "entry", deepcopy(saved[-1]), planner.save)
    with pytest.raises(PatchMonError, match="already submitted"):
        await restored.queue(HOST)
    assert restored.state[HOST]["guard"]["state"] == "uncertain"


async def test_failed_storage_prevents_trigger(context):
    planner, api, *_ = context
    planner.save = AsyncMock(side_effect=OSError("disk full"))
    with pytest.raises(OSError):
        await planner.queue(HOST)
    assert not any(c.args[1] == "/patching/trigger" for c in api.request.call_args_list)


@pytest.mark.parametrize(
    "change",
    [
        {"effectiveStatus": "inactive"},
        {"isStale": True},
        {"host_id_mismatch": True},
        {"updatesCount": 0},
        {"os_type": "Windows"},
    ],
)
async def test_unsuitable_host_is_not_patched(context, change):
    planner, api, host, *_ = context
    host.update(change)
    with pytest.raises(PatchMonError):
        await planner.queue(HOST)
    api.request.assert_not_called()


async def test_active_run_prevents_new_trigger(context):
    planner, api, *_ = context
    api.active_runs.return_value = [{"host_id": HOST, "status": "scheduled"}]
    with pytest.raises(PatchMonError, match="already active"):
        await planner.queue(HOST)
    api.request.assert_not_called()


@pytest.mark.parametrize(
    "change",
    [
        {"policy_id": "foreign"},
        {"patch_delay_type": "immediate"},
        {"run_at_iso": "bad"},
        {"run_at_iso": datetime.now(UTC).isoformat()},
    ],
)
async def test_invalid_or_immediate_preview_is_blocked(context, change):
    planner, api, host, preview, *_ = context
    preview.update(change)
    with pytest.raises(PatchMonError):
        await planner.queue(HOST)
    assert not any(c.args[1] == "/patching/trigger" for c in api.request.call_args_list)


async def test_success_rearms_only_on_new_clean_report(context):
    planner, api, host, *_ = context
    await planner.queue(HOST)
    await planner.observe({HOST: host}, [])
    assert planner.state[HOST]["guard"]
    host["updatesCount"] = 0
    host["last_update"] = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    await planner.observe({HOST: host}, [])
    assert planner.state[HOST]["guard"]
    host["last_update"] = datetime.now(UTC).isoformat()
    await planner.observe({HOST: host}, [])
    assert "guard" not in planner.state[HOST]


async def test_failed_run_does_not_rearm(context):
    planner, api, host, *_ = context
    await planner.queue(HOST)
    host["updatesCount"] = 0
    api.request.side_effect = None
    api.request.return_value = {
        "status": "failed",
        "completed_at": (datetime.now(UTC) - timedelta(minutes=2)).isoformat(),
    }
    await planner.observe({HOST: host}, [])
    assert planner.state[HOST]["guard"]
    assert planner.state[HOST]["last_status"] == "failed"


async def test_reset_blocked_for_active_run(context):
    planner, api, *_ = context
    api.active_runs.return_value = [{"host_id": HOST}]
    with pytest.raises(PatchMonError, match="still active"):
        await planner.reset_guard(HOST)


async def test_automation_opt_in_is_persistent(context):
    planner, api, host, preview, saved = context
    assert not planner.state[HOST]["enabled"]
    await planner.set_enabled(HOST, True)
    assert saved[-1][HOST]["enabled"]


async def test_missing_run_preserves_guard_and_observes_other_hosts(context):
    planner, api, host, _, saved = context
    await planner.queue(HOST)
    guard = deepcopy(planner.state[HOST]["guard"])
    other = "ecb7cbf3-52a2-45cb-981b-229e5bf27705"
    planner.state[other] = {"guard": {"state": "submitted", "run_id": "other"}}
    original = api.request.side_effect

    async def request(method, path, body=None):
        if path == f"/patching/runs/{RUN}":
            raise NotFoundError("404")
        return await original(method, f"/patching/runs/{RUN}", body)

    api.request.side_effect = request
    host["updatesCount"] = 0
    await planner.observe({HOST: host, other: dict(host)}, [])
    assert saved[-1][HOST]["guard"] == guard
    assert saved[-1][HOST]["last_status"] == "not_found"
    assert "404" in saved[-1][HOST]["error"]
    assert "guard" not in saved[-1][other]
    restored = Planner(api, "entry", deepcopy(saved[-1]), planner.save)
    with pytest.raises(PatchMonError, match="already submitted"):
        await restored.queue(HOST)


async def test_other_run_errors_still_propagate(context):
    planner, api, host, *_ = context
    await planner.queue(HOST)
    api.request.side_effect = PatchMonError("server error")
    with pytest.raises(PatchMonError, match="server error"):
        await planner.observe({HOST: host}, [])
    assert planner.state[HOST]["guard"]
