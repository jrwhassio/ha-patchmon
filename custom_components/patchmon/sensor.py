"""Update counts, inventory timestamp and patch planning status."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.util import dt as dt_util

from .entity import PatchMonEntity, add_hosts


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
        guard = self.item.get("guard", {})
        if self.key == "next_patch":
            value = self._active().get("scheduled_at")
            return dt_util.parse_datetime(value) if value else None
        if self.item.get("error"):
            return "Fehler – prüfen"
        return (
            self._active().get("status")
            or self.item.get("last_status")
            or ("Rückmeldung ausstehend" if guard else "Bereit")
        )

    @property
    def extra_state_attributes(self):
        attributes = super().extra_state_attributes
        if self.key == "patch_status":
            attributes.update(
                plan=self.item.get("plan"),
                guard=self.item.get("guard"),
                error=self.item.get("error"),
            )
        return attributes
