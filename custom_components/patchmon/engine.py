"""Planning logic independent of HA, tested against the v2.1.8 API contract."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from .api import NotFoundError, PatchMonError
from .plan_editor import (
    TIME_PATTERN,
    draft_settings,
    edit_settings,
    plan_arguments,
)
from .schedule import next_start, weekly_plan


def valid_host(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError) as err:
        raise PatchMonError("A valid PatchMon host UUID is required") from err


def eligible(host):
    return (
        host.get("effectiveStatus") == "active"
        and not host.get("isStale", True)
        and not host.get("host_id_mismatch", False)
        and host.get("os_type", "")
        .lower()
        .startswith(("debian", "ubuntu", "raspbian", "raspberry pi os", "freebsd"))
        and isinstance(host.get("updatesCount"), int)
        and host["updatesCount"] > 0
    )


def effective_plan(item):
    """Legacy plan wins if an older version deliberately configured one."""
    return item.get("plan") or item.get("weekly_plan") or {}


def automation_enabled(item):
    if item.get("draft") or item.get("plan_needs_review"):
        return False
    if item.get("weekly_plan") and not item.get("plan"):
        return bool(item.get("weekly_enabled"))
    return bool(item.get("enabled"))


class Planner:
    """Persistent per-host opt-in and write-ahead guard prevent repeated patching."""

    def __init__(self, api, entry_id, state, save):
        self.api, self.entry_id = api, entry_id
        self.state, self.save = state, save
        self.lock = asyncio.Lock()
        self.migrated = False
        for item in self.state.values():
            # 0.1.1 cannot interpret weekly plans. Keep the legacy fields
            # disabled/absent so a downgrade cannot queue a daily patch.
            if item.get("plan", {}).get("weekdays"):
                item["weekly_plan"] = item.pop("plan")
                item["weekly_enabled"] = False
                item["enabled"] = False
                self.migrated = True
            elif item.get("weekly_plan") and item.get("plan"):
                # The older version has configured a new daily plan.
                item.pop("weekly_plan", None)
                item.pop("weekly_enabled", None)
                self.migrated = True
            elif item.get("weekly_plan") and item.get("enabled"):
                item["enabled"] = False
                item["weekly_enabled"] = False
                self.migrated = True
            if (item.get("draft") or item.get("plan_needs_review")) and (
                item.get("enabled") or item.get("weekly_enabled")
            ):
                item["enabled"] = False
                item["weekly_enabled"] = False
                self.migrated = True

    def host_state(self, host_id):
        return self.state.setdefault(host_id, {"enabled": False})

    async def set_enabled(self, host_id, enabled):
        async with self.lock:
            item = self.host_state(host_id)
            if enabled and (item.get("draft") or item.get("plan_needs_review")):
                raise PatchMonError("Planänderung zuerst übernehmen oder verwerfen")
            if enabled and not effective_plan(item):
                raise PatchMonError("Zuerst einen Patchplan übernehmen")
            if item.get("weekly_plan") and not item.get("plan"):
                item["enabled"] = False
                item["weekly_enabled"] = enabled
            else:
                item["enabled"] = enabled
            try:
                await self.save(self.state)
            except Exception:
                # Failed opt-in cannot be permitted to run from memory.
                item["enabled"] = False
                item["weekly_enabled"] = False
                raise

    async def reset_guard(self, host_id):
        async with self.lock:
            if any(r.get("host_id") == host_id for r in await self.api.active_runs()):
                raise PatchMonError(
                    "A patch run is still active; guard cannot be reset"
                )
            item = self.host_state(host_id)
            item.pop("guard", None)
            item.pop("error", None)
            item.pop("last_status", None)
            item.pop("reconciled", None)
            await self.save(self.state)

    async def stage_plan(self, host_id, field, value, default_timezone):
        """Edit persistent local settings; never write a policy or trigger a job."""
        host_id = valid_host(host_id)
        async with self.lock:
            item = self.host_state(host_id)
            current = draft_settings(item, effective_plan(item), default_timezone)
            updated = edit_settings(current, field, value)
            if updated == current and (item.get("draft") or effective_plan(item)):
                return
            item["draft"] = updated
            item["enabled"] = False
            item["weekly_enabled"] = False
            item.pop("draft_error", None)
            await self.save(self.state)

    async def discard_draft(self, host_id):
        """Discard local edits without re-enabling automatic patching."""
        async with self.lock:
            item = self.host_state(valid_host(host_id))
            item.pop("draft", None)
            item.pop("draft_error", None)
            await self.save(self.state)

    async def apply_draft(self, host_id, default_timezone):
        host_id = valid_host(host_id)
        async with self.lock:
            item = self.host_state(host_id)
            if not item.get("draft") and not item.get("plan_needs_review"):
                raise PatchMonError("Keine ausstehenden Planänderungen")
            try:
                args = plan_arguments(
                    draft_settings(item, effective_plan(item), default_timezone)
                )
                return await self._configure_locked(
                    host_id, **args, allow_weekly_reset=True,
                )
            except PatchMonError as err:
                item["draft_error"] = str(err)
                await self.save(self.state)
                raise

    async def configure(
        self, host_id, *, fixed_time=None, delay_minutes=None,
        weekdays=None, timezone=None, security_mode="window",
    ):
        """Keep legacy actions available, with the same safe apply semantics."""
        async with self.lock:
            return await self._configure_locked(
                host_id, fixed_time=fixed_time, delay_minutes=delay_minutes,
                weekdays=weekdays, timezone=timezone, security_mode=security_mode,
            )

    async def _configure_locked(
        self, host_id, *, fixed_time=None, delay_minutes=None,
        weekdays=None, timezone=None, security_mode="window",
        allow_weekly_reset=False,
    ):
        host_id = valid_host(host_id)
        if (fixed_time is None) == (delay_minutes is None):
            raise PatchMonError("Choose exactly one: fixed_time or delay_minutes")
        if fixed_time is not None and not re.fullmatch(TIME_PATTERN, fixed_time):
            raise PatchMonError("Time must be HH:MM (00:00–23:59)")
        if delay_minutes is not None and (
            isinstance(delay_minutes, bool)
            or not isinstance(delay_minutes, int)
            or not 1 <= delay_minutes <= 10080
        ):
            raise PatchMonError("Delay must be 1–10080 minutes")
        weekly = None
        if weekdays is not None:
            if fixed_time is None:
                raise PatchMonError("Weekly planning requires a fixed start time")
            weekly = weekly_plan(weekdays, timezone, security_mode)
        elif timezone is not None or security_mode != "window":
            raise PatchMonError("Security timing requires a weekly plan")
        item = self.host_state(host_id)
        if weekly is None and item.get("weekly_plan") and not allow_weekly_reset:
            raise PatchMonError("Use configure_weekly or the device editor to change a weekly plan")
        if any(r.get("host_id") == host_id for r in await self.api.active_runs()):
            raise PatchMonError("Aktiver/geplanter Patchauftrag: Planänderung später übernehmen")
        # A partial remote policy write must never permit a subsequent unreviewed
        # run against a potentially changed policy. Persist BEFORE the first write.
        item["enabled"] = False
        item["weekly_enabled"] = False
        item["plan_needs_review"] = True
        await self.save(self.state)
        if host_id not in await self.api.hosts():
            raise PatchMonError("Host not found")
        # Never alter a policy shared by hosts or overwrite another direct assignment.
        name = f"Home Assistant {self.entry_id} {host_id}"
        policies = await self.api.policies()
        owned = [p for p in policies if p.get("name") == name]
        if len(owned) > 1:
            raise PatchMonError(
                "Duplicate HA policies found; resolve them in PatchMon"
            )
        assignments = {}
        for policy in policies:
            rows = await self.api.request(
                "GET", f"/patching/policies/{policy['id']}/assignments"
            )
            if not isinstance(rows, list):
                raise PatchMonError("Unexpected assignments response")
            assignments[policy["id"]] = rows
            if policy not in owned and any(
                a.get("target_type") == "host" and a.get("target_id") == host_id
                for a in rows
            ):
                raise PatchMonError(
                    "Host already has another direct policy. Remove that assignment in PatchMon first."
                )
        if owned and any(
            a.get("target_type") != "host" or a.get("target_id") != host_id
            for a in assignments[owned[0]["id"]]
        ):
            raise PatchMonError(
                "HA policy is shared; refusing to change its schedule"
            )
        body = {
            "name": name,
            "description": "Managed by Home Assistant. Start time only; no hard end time.",
            "patch_delay_type": "fixed_time"
            if fixed_time is not None
            else "delayed",
            "fixed_time_utc": fixed_time,
            "delay_minutes": delay_minutes,
        }
        policy = await self.api.request(
            "PUT" if owned else "POST",
            f"/patching/policies/{owned[0]['id']}"
            if owned
            else "/patching/policies",
            body,
        )
        if not isinstance(policy, dict) or not policy.get("id"):
            raise PatchMonError("Invalid policy write response; check PatchMon")
        policy_id = policy["id"]
        if not any(
            a.get("target_type") == "host" and a.get("target_id") == host_id
            for a in assignments.get(policy_id, [])
        ):
            await self.api.request(
                "POST",
                f"/patching/policies/{policy_id}/assignments",
                {"target_type": "host", "target_id": host_id},
            )
        plan = {
            "policy_id": policy_id,
            "fixed_time": fixed_time,
            "delay_minutes": delay_minutes,
            **(weekly or {}),
        }
        if weekly:
            item.pop("plan", None)
            item["weekly_plan"] = plan
            item["weekly_enabled"] = False
            item["enabled"] = False
        else:
            item["plan"] = plan
            item.pop("weekly_plan", None)
            item.pop("weekly_enabled", None)
        if not item.get("guard"):
            item.pop("error", None)
        pending = item.pop("draft", None)
        item.pop("draft_error", None)
        item.pop("plan_needs_review", None)
        try:
            await self.save(self.state)
        except Exception:
            item["plan_needs_review"] = True
            if pending is not None:
                item["draft"] = pending
            raise
        return dict(plan)


    async def queue(self, host_id, *, automatic=False):
        host_id = valid_host(host_id)
        async with self.lock:
            item = self.host_state(host_id)
            if item.get("draft") or item.get("plan_needs_review"):
                if automatic:
                    return None
                raise PatchMonError("Planänderung zuerst übernehmen oder verwerfen")
            if item.get("guard"):
                raise PatchMonError(
                    "This update cycle was already submitted or has an uncertain result. Check PatchMon and reset the guard to retry."
                )
            host = (await self.api.hosts()).get(host_id)
            if not host or not eligible(host):
                raise PatchMonError(
                    "Host must be supported, active, current, conflict-free and have updates"
                )
            active = await self.api.active_runs()
            if any(r.get("host_id") == host_id for r in active):
                raise PatchMonError(
                    "A patch run is already active or scheduled on this host"
                )
            plan = effective_plan(item)
            if not plan:
                raise PatchMonError("Configure a PatchMon schedule for this host first")
            weekly = bool(plan.get("weekdays"))
            security = plan.get("security_mode") == "immediate" and weekly
            count = host.get("securityUpdatesCount")
            if security and (type(count) is not int or not 0 <= count <= host["updatesCount"]):
                raise PatchMonError("Security classification unknown; check inventory")
            immediate = security and count > 0
            body = {
                "host_id": host_id,
                "patch_type": "patch_all",
                "dry_run": False,
                "pending_approval": False,
            }
            expected = None
            if immediate:
                if not host.get("os_type", "").lower().startswith(
                    ("debian", "ubuntu", "raspbian", "raspberry pi os")
                ):
                    raise PatchMonError("Selective security patching is limited to APT hosts")
                names = await self.api.security_packages(host_id, count)
                body.update(
                    patch_type="patch_package", package_names=names,
                    schedule_override="immediate",
                )
                # Require the inventory to remain current through target selection.
                current = (await self.api.hosts()).get(host_id, {})
                if (
                    not eligible(current)
                    or current.get("last_update") != host.get("last_update")
                    or current.get("securityUpdatesCount") != count
                    or current.get("updatesCount") != host["updatesCount"]
                ):
                    raise PatchMonError("Inventory changed during security target selection")
            if weekly and not immediate:
                now = datetime.now(UTC)
                expected = next_start(plan, now)
                # Queue close to the window so a scheduled all-update run does
                # not block security exceptions for days. HA polls every 5 min.
                if expected - now > timedelta(minutes=10):
                    if automatic:
                        return None
                    raise PatchMonError("Next weekly start is not yet within the 10-minute planning lead")
            preview = await self.api.request(
                "GET", f"/patching/preview-run?host_id={host_id}"
            )
            if preview.get("policy_id") != plan["policy_id"] or preview.get(
                "patch_delay_type"
            ) not in ("fixed_time", "delayed"):
                raise PatchMonError(
                    "The effective policy differs from the HA plan; refusing an immediate patch"
                )
            try:
                run_at = datetime.fromisoformat(preview["run_at_iso"])
                if run_at.tzinfo is None or (not immediate and run_at < datetime.now(UTC) + timedelta(
                    seconds=30
                )):
                    raise ValueError
            except (KeyError, ValueError, TypeError) as err:
                raise PatchMonError(
                    "Schedule is too close or invalid. Try again after the start-time boundary."
                ) from err
            if weekly and preview.get("patch_delay_type") != "fixed_time":
                raise PatchMonError("Weekly plan requires a fixed-time PatchMon policy")
            if expected is not None and run_at != expected:
                raise PatchMonError("PatchMon preview differs from weekly start; check timezone and policy")
            if automatic and not automation_enabled(item):
                return None
            # Recheck for other active runs after preview/target selection.
            if any(r.get("host_id") == host_id for r in await self.api.active_runs()):
                raise PatchMonError("A patch run is already active or scheduled on this host")
            # Persist BEFORE sending the non-idempotent trigger, including on timeout/restart.
            item["guard"] = {
                "state": "submitting",
                "submitted_at": datetime.now(UTC).isoformat(),
                "report_at": host.get("last_update"),
                "patch_type": body["patch_type"],
            }
            await self.save(self.state)
            try:
                result = await self.api.request(
                    "POST",
                    "/patching/trigger",
                    body,
                )
                if (
                    not isinstance(result, dict)
                    or not result.get("patch_run_id")
                    or not result.get("queued")
                ):
                    raise PatchMonError(
                        "Unexpected patch response; verify PatchMon before retrying"
                    )
                item["guard"].update(
                    state="submitted",
                    run_id=result["patch_run_id"],
                    run_at=result.get("run_at"),
                )
                if expected is not None or immediate:
                    try:
                        actual = datetime.fromisoformat(result["run_at"])
                        if actual.tzinfo is None:
                            raise ValueError("Missing timezone")
                    except (KeyError, ValueError, TypeError) as err:
                        raise PatchMonError("Queued run has no valid start; check PatchMon") from err
                    if expected is not None and actual != expected:
                        raise PatchMonError("Queued run differs from weekly start; check PatchMon")
                    if immediate and abs(actual - datetime.now(UTC)) > timedelta(minutes=1):
                        raise PatchMonError("Security run was not scheduled immediately; check PatchMon")
                item.pop("error", None)
                item.pop("last_status", None)
                item.pop("reconciled", None)
            except PatchMonError as err:
                item["guard"]["state"] = "uncertain"
                item["error"] = str(err)
                raise
            finally:
                await self.save(self.state)
            return result

    async def observe(self, hosts, runs):
        """Rearm only after a NEW clean report following a successful completed run."""
        async with self.lock:
            active_ids = {r.get("host_id") for r in runs}
            for host_id, host in hosts.items():
                item = self.host_state(host_id)
                guard = item.get("guard")
                if (
                    not guard
                    or guard.get("state") != "submitted"
                    or host_id in active_ids
                ):
                    continue
                item.pop("reconciled", None)
                try:
                    run = await self.api.request(
                        "GET", f"/patching/runs/{guard['run_id']}"
                    )
                except NotFoundError:
                    # A missing/invisible historical run must not block monitoring.
                    # Keep the guard: a 404 never proves that patching did not occur.
                    item["last_status"] = "not_found"
                    item["error"] = (
                        "Gespeicherter Patchauftrag nicht gefunden (404). "
                        "Auftragssperre bleibt bestehen; in PatchMon prüfen."
                    )
                    continue
                item["last_status"] = run.get("status", "unknown")
                key = (
                    "securityUpdatesCount"
                    if guard.get("patch_type") == "patch_package"
                    else "updatesCount"
                )
                if host.get(key) != 0 or host.get("isStale", True):
                    continue
                try:
                    report = datetime.fromisoformat(host["last_update"])
                    ended = datetime.fromisoformat(run["completed_at"])
                    fresh = report > ended
                except (KeyError, ValueError, TypeError):
                    fresh = False
                if fresh and run.get("status") == "completed":
                    item.pop("guard", None)
                    item.pop("error", None)
                elif fresh and run.get("status") == "failed":
                    item["reconciled"] = True
            await self.save(self.state)
