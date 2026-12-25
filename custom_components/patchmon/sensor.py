"""Update counts, inventory timestamp and patch planning status."""

from datetime import UTC, datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.util import dt as dt_util

from .api import PatchMonError
from .engine import effective_plan
from .entity import PatchMonEntity, add_hosts
from .schedule import next_start


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry,
        async_add_entities,
        lambda c, h: [
            PatchMonSensor(c, h, k)
            for k in (
                "updates",
                "security_updates",
                "last_report",
                "patch_status",
                "next_patch",
                "plan_status",
            )
        ],
    )


class PatchMonSensor(PatchMonEntity, SensorEntity):
    def __init__(self, coordinator, host_id, key):
        super().__init__(coordinator, host_id, key)
        self.key = key
        self._attr_name = {
            "updates": "Updates",
            "security_updates": "Sicherheitsupdates",
            "last_report": "Letzte Meldung",
            "patch_status": "Patchstatus",
            "next_patch": "Geplanter Patchstart",
            "plan_status": "Planstatus",
        }[key]
        if key in ("last_report", "next_patch"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key in ("updates", "security_updates"):
            self._attr_native_unit_of_measurement = "Pakete"
            self._attr_state_class = SensorStateClass.MEASUREMENT

    def _active(self):
        return next(
            (
                r
                for r in self.coordinator.data["runs"]
                if r.get("host_id") == self.host_id
            ),
            {},
        )

    @property
    def native_value(self):
        if self.key == "updates":
            return self.host.get("updatesCount")
        if self.key == "security_updates":
            return self.host.get("securityUpdatesCount")
        if self.key == "last_report":
            return dt_util.parse_datetime(self.host.get("last_update", ""))
        if self.key == "plan_status":
            if self.item.get("plan_needs_review"):
                return "Plan prüfen und erneut übernehmen"
            if self.item.get("draft_error"):
                return "Entwurf fehlerhaft – prüfen"
            if self.item.get("draft"):
                return "Entwurf – Übernahme erforderlich"
            if effective_plan(self.item):
                return "Übernommen"
            return "Kein Plan"
        guard = self.item.get("guard", {})
        if self.key == "next_patch":
            value = self._active().get("scheduled_at")
            if value:
                return dt_util.parse_datetime(value)
            if self.item.get("plan_needs_review"):
                return None
            plan = effective_plan(self.item)
            if plan.get("weekdays"):
                try:
                    return next_start(plan, datetime.now(UTC))
                except (PatchMonError, ValueError, KeyError):
                    return None
            return None
        if self._active().get("status"):
            return self._active()["status"]
        if self.item.get("reconciled"):
            return "Bereinigt - Freigabe prüfen"
        if guard and guard.get("state") in ("submitting", "uncertain"):
            return "Unklar - gesperrt"
        if self.item.get("error"):
            return "Fehler – prüfen"
        if guard:
            return self.item.get("last_status") or "Rückmeldung ausstehend"
        return "Bereit"

    @property
    def extra_state_attributes(self):
        attributes = super().extra_state_attributes
        if self.key == "plan_status":
            attributes.update(
                applied_plan=effective_plan(self.item) or None,
                draft=self.item.get("draft"),
                error=self.item.get("draft_error"),
                plan_needs_review=bool(self.item.get("plan_needs_review")),
            )
        if self.key == "patch_status":
            attributes.update(
                plan=effective_plan(self.item) or None,
                guard=self.item.get("guard"),
                error=self.item.get("error"),
                historical_status=self.item.get("last_status"),
                reconciled=bool(self.item.get("reconciled")),
                guard_reason=(
                    self.item.get("guard", {}).get("state")
                    if self.item.get("guard") else None
                ),
                plan_timezone=effective_plan(self.item).get("timezone"),
                current_updates=self.host.get("updatesCount"),
                current_security_updates=self.host.get("securityUpdatesCount"),
            )
        return attributes
