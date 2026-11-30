"""Planning logic independent of HA, tested against the v2.1.8 API contract."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from .api import NotFoundError, PatchMonError

TIME_PATTERN = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"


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


class Planner:
    """Persistent per-host opt-in and write-ahead guard prevent repeated patching."""

    def __init__(self, api, entry_id, state, save):
        self.api, self.entry_id = api, entry_id
        self.state, self.save = state, save
        self.lock = asyncio.Lock()

    def host_state(self, host_id):
        return self.state.setdefault(host_id, {"enabled": False})

    async def set_enabled(self, host_id, enabled):
        async with self.lock:
            self.host_state(host_id)["enabled"] = enabled
            await self.save(self.state)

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
            await self.save(self.state)

    async def configure(self, host_id, *, fixed_time=None, delay_minutes=None):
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
        async with self.lock:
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
            self.host_state(host_id)["plan"] = {
                "policy_id": policy_id,
                "fixed_time": fixed_time,
                "delay_minutes": delay_minutes,
            }
            await self.save(self.state)
            return {
                "policy_id": policy_id,
                "fixed_time": fixed_time,
                "delay_minutes": delay_minutes,
            }

    async def queue(self, host_id):
        host_id = valid_host(host_id)
        async with self.lock:
            item = self.host_state(host_id)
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
            plan = item.get("plan")
            if not plan:
                raise PatchMonError("Configure a PatchMon schedule for this host first")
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
                if run_at.tzinfo is None or run_at < datetime.now(UTC) + timedelta(
                    seconds=30
                ):
                    raise ValueError
            except (KeyError, ValueError, TypeError) as err:
                raise PatchMonError(
                    "Schedule is too close or invalid. Try again after the start-time boundary."
                ) from err
            # Persist BEFORE sending the non-idempotent trigger, including on timeout/restart.
            item["guard"] = {
                "state": "submitting",
                "submitted_at": datetime.now(UTC).isoformat(),
                "report_at": host.get("last_update"),
            }
            await self.save(self.state)
            try:
                result = await self.api.request(
                    "POST",
                    "/patching/trigger",
                    {
                        "host_id": host_id,
                        "patch_type": "patch_all",
                        "dry_run": False,
                        "pending_approval": False,
                    },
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
                item.pop("error", None)
                item.pop("last_status", None)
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
                if host.get("updatesCount") != 0 or host.get("isStale", True):
                    continue
                try:
                    report = datetime.fromisoformat(host["last_update"])
                    ended = datetime.fromisoformat(run["completed_at"])
                    clean = run.get("status") == "completed" and report > ended
                except KeyError, ValueError, TypeError:
                    clean = False
                if clean:
                    item.pop("guard", None)
                    item.pop("error", None)
            await self.save(self.state)
