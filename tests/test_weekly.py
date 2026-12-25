"""Weekly planning, classification and guard regression tests."""

import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from custom_components.patchmon.api import PatchMonClient, PatchMonError
from custom_components.patchmon.engine import (
    Planner,
    automation_enabled,
    effective_plan,
)
from custom_components.patchmon.schedule import next_start, weekly_plan

HOST = "1e82d972-2159-475a-bb7d-1b2f57294d27"
OTHER = "878a73d9-05c5-4273-9889-a02d3d244139"
NOW = datetime(2026, 12, 25, 21, 54, tzinfo=UTC)  # Friday 22:54 CET
START = datetime(2026, 12, 25, 22, tzinfo=UTC)


def plan(days=(0, 4), mode="window", clock="23:00"):
    return {
        "policy_id": "policy",
        "fixed_time": clock,
        **weekly_plan(days, "Europe/Berlin", mode),
    }


class CalendarTests(unittest.TestCase):
    def test_friday_and_monday(self):
        self.assertEqual(next_start(plan(), NOW), START)
        self.assertEqual(
            next_start(plan(), START),
            datetime(2026, 12, 28, 22, tzinfo=UTC),
        )

    def test_spring_gap_is_skipped(self):
        self.assertEqual(
            next_start(plan((6,), clock="02:30"), datetime(2026, 3, 29, tzinfo=UTC)),
            datetime(2026, 4, 5, 0, 30, tzinfo=UTC),
        )

    def test_fall_ambiguity_is_skipped(self):
        self.assertEqual(
            next_start(plan((6,), clock="02:30"), datetime(2026, 10, 25, tzinfo=UTC)),
            datetime(2026, 11, 1, 1, 30, tzinfo=UTC),
        )

    def test_invalid_configuration(self):
        for days, zone, mode in [
            ([], "Europe/Berlin", "window"),
            ([True], "Europe/Berlin", "window"),
            ([7], "Europe/Berlin", "window"),
            ([0], "Not/AZone", "window"),
            ([0], "Europe/Berlin", "bad"),
        ]:
            with self.subTest(days=days, zone=zone, mode=mode):
                with self.assertRaises(PatchMonError):
                    weekly_plan(days, zone, mode)


class PlannerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.host = {
            "id": HOST,
            "effectiveStatus": "active",
            "os_type": "Debian GNU/Linux",
            "isStale": False,
            "updatesCount": 4,
            "securityUpdatesCount": 1,
            "last_update": NOW.isoformat(),
        }
        self.api = AsyncMock()
        self.api.hosts.return_value = {HOST: self.host}
        self.api.active_runs.return_value = []
        self.api.security_packages.return_value = ["openssl"]
        self.preview = {
            "policy_id": "policy",
            "patch_delay_type": "fixed_time",
            "run_at_iso": START.isoformat(),
        }
        self.result = {"queued": True, "patch_run_id": "run", "run_at": START.isoformat()}
        self.run = {"status": "completed", "completed_at": START.isoformat()}
        self.writes = []
        self.saved = []

        async def request(method, path, body=None):
            if path.startswith("/patching/preview-run"):
                return self.preview
            if path == "/patching/trigger":
                self.writes.append(deepcopy(body))
                return self.result
            if path == "/patching/runs/run":
                return self.run
            raise AssertionError((method, path))

        async def save(state):
            self.saved.append(deepcopy(state))

        self.api.request.side_effect = request
        self.planner = Planner(
            self.api, "entry", {HOST: {"enabled": False, "weekly_enabled": True, "weekly_plan": plan()}}, save
        )
        self.item = self.planner.state[HOST]
        self.clock = patch("custom_components.patchmon.engine.datetime", wraps=datetime)
        clock = self.clock.start()
        self.addCleanup(self.clock.stop)
        clock.now.return_value = NOW

    async def test_weekly_mixed_updates_in_window(self):
        await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.writes[0]["patch_type"], "patch_all")
        self.assertNotIn("schedule_override", self.writes[0])
        self.assertEqual(self.saved[0][HOST]["guard"]["state"], "submitting")

    async def test_excluded_day_no_write(self):
        self.item["weekly_plan"] = plan((0,))
        self.assertIsNone(await self.planner.queue(HOST, automatic=True))
        self.assertEqual(self.writes, [])

    async def test_mismatch_refuses_trigger(self):
        self.preview["run_at_iso"] = (START + timedelta(hours=1)).isoformat()
        with self.assertRaisesRegex(PatchMonError, "preview differs"):
            await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.writes, [])

    async def test_security_immediate_outside_weekly_plan(self):
        self.item["weekly_plan"] = plan((0,), "immediate")
        self.result["run_at"] = NOW.isoformat()
        await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.writes[0]["patch_type"], "patch_package")
        self.assertEqual(self.writes[0]["package_names"], ["openssl"])
        self.assertEqual(self.writes[0]["schedule_override"], "immediate")
        with self.assertRaisesRegex(PatchMonError, "already submitted"):
            await self.planner.queue(HOST, automatic=True)

    async def test_security_completion_with_regular_updates_pending(self):
        self.item["weekly_plan"] = plan((0,), "immediate")
        self.result["run_at"] = NOW.isoformat()
        await self.planner.queue(HOST, automatic=True)
        self.host.update(securityUpdatesCount=0, updatesCount=3,
                         last_update=(START + timedelta(minutes=1)).isoformat())
        await self.planner.observe({HOST: self.host}, [])
        self.assertNotIn("guard", self.item)
        self.assertIsNone(await self.planner.queue(HOST, automatic=True))
        self.assertEqual(len(self.writes), 1)

    async def test_security_response_in_future_stays_guarded(self):
        self.item["weekly_plan"] = plan((0,), "immediate")
        with self.assertRaisesRegex(PatchMonError, "not scheduled immediately"):
            await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.item["guard"]["state"], "uncertain")

    async def test_unknown_classification_no_write(self):
        self.item["weekly_plan"] = plan(mode="immediate")
        self.host.pop("securityUpdatesCount")
        with self.assertRaisesRegex(PatchMonError, "classification"):
            await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.writes, [])

    async def test_existing_run_blocks_immediate_exception(self):
        self.item["weekly_plan"] = plan(mode="immediate")
        self.api.active_runs.return_value = [{"host_id": HOST, "status": "scheduled"}]
        with self.assertRaisesRegex(PatchMonError, "already active"):
            await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.writes, [])

    async def test_actual_start_mismatch_stays_guarded(self):
        self.result["run_at"] = (START + timedelta(hours=1)).isoformat()
        with self.assertRaisesRegex(PatchMonError, "Queued run differs"):
            await self.planner.queue(HOST, automatic=True)
        self.assertEqual(self.item["guard"]["state"], "uncertain")
        self.assertEqual(len(self.writes), 1)

    async def test_failed_clean_report_is_reconciled_without_rearm(self):
        await self.planner.queue(HOST, automatic=True)
        self.run["status"] = "failed"
        self.host.update(updatesCount=0, last_update=(START + timedelta(minutes=1)).isoformat())
        await self.planner.observe({HOST: self.host}, [])
        self.assertTrue(self.item["reconciled"])
        self.assertEqual(self.item["last_status"], "failed")
        self.assertIn("guard", self.item)

    async def test_legacy_plan_unchanged(self):
        self.item["plan"] = {"policy_id": "policy", "fixed_time": "23:00"}
        await self.planner.queue(HOST)
        self.assertEqual(self.writes[0]["patch_type"], "patch_all")

    async def test_weekly_enabled_is_safe_for_legacy_downgrade(self):
        await self.planner.set_enabled(HOST, True)
        persisted = self.saved[-1][HOST]
        self.assertTrue(automation_enabled(persisted))
        self.assertFalse(persisted["enabled"])
        self.assertNotIn("plan", persisted)
        self.assertEqual(effective_plan(persisted)["weekdays"], [0, 4])

    async def test_inline_beta_plan_migration_disables_legacy_and_weekly(self):
        old = {HOST: {"enabled": True, "plan": plan(), "guard": {"state": "uncertain"}}}
        restored = Planner(self.api, "entry", old, self.planner.save)
        item = restored.state[HOST]
        self.assertTrue(restored.migrated)
        self.assertFalse(automation_enabled(item))
        self.assertNotIn("plan", item)
        self.assertEqual(item["guard"]["state"], "uncertain")

    async def test_daily_plan_configured_after_downgrade_wins(self):
        old = {HOST: {"enabled": True, "weekly_enabled": True, "weekly_plan": plan(),
                      "plan": {"policy_id": "daily", "fixed_time": "03:00"}}}
        restored = Planner(self.api, "entry", old, self.planner.save)
        item = restored.state[HOST]
        self.assertTrue(restored.migrated)
        self.assertNotIn("weekly_plan", item)
        self.assertTrue(automation_enabled(item))
        self.assertEqual(effective_plan(item)["policy_id"], "daily")

    async def test_disabled_automation_never_submits(self):
        self.item["weekly_enabled"] = False
        self.assertIsNone(await self.planner.queue(HOST, automatic=True))
        self.assertEqual(self.writes, [])


class SecurityInventoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = PatchMonClient(None, "https://patchmon.test", "ha", "test")
        self.response = {
            "pagination": {"total": 1, "pages": 1},
            "packages": [{
                "name": "openssl",
                "packageHosts": [{
                    "hostId": HOST, "needsUpdate": True,
                    "isSecurityUpdate": True, "patchable": True,
                    "availableVersion": "3.0.18",
                }],
            }],
        }
        self.client.request = AsyncMock(return_value=self.response)

    async def test_exact_host_scoped_targets(self):
        self.assertEqual(await self.client.security_packages(HOST, 1), ["openssl"])
        self.assertIn(f"host={HOST}", self.client.request.call_args.args[1])

    async def test_wrong_host_or_classification_rejected(self):
        ref = self.response["packages"][0]["packageHosts"][0]
        for change in (
            {"hostId": OTHER}, {"isSecurityUpdate": False},
            {"patchable": False}, {"needsUpdate": False},
        ):
            old = dict(ref)
            ref.update(change)
            with self.assertRaises(PatchMonError):
                await self.client.security_packages(HOST, 1)
            ref.clear()
            ref.update(old)

    async def test_incomplete_count_rejected(self):
        with self.assertRaises(PatchMonError):
            await self.client.security_packages(HOST, 2)
        with self.assertRaises(PatchMonError):
            await self.client.security_packages(HOST, 101)


if __name__ == "__main__":
    unittest.main()
