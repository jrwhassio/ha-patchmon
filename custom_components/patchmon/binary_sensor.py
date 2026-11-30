"""Host connectivity, updates and reboot requirement."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .entity import PatchMonEntity, add_hosts


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry,
        async_add_entities,
        lambda c, h: [
            PatchMonBinarySensor(c, h, k)
            for k in ("online", "updates_available", "needs_reboot")
        ],
    )


class PatchMonBinarySensor(PatchMonEntity, BinarySensorEntity):
    def __init__(self, coordinator, host_id, key):
        super().__init__(coordinator, host_id, key)
        self.key = key
        self._attr_name = {
            "online": "Erreichbar",
            "updates_available": "Updates verfügbar",
            "needs_reboot": "Neustart erforderlich",
        }[key]
        self._attr_device_class = (
            BinarySensorDeviceClass.CONNECTIVITY
            if key == "online"
            else BinarySensorDeviceClass.PROBLEM
            if key == "needs_reboot"
            else BinarySensorDeviceClass.UPDATE
        )

    @property
    def is_on(self):
        if self.key == "online":
            return self.host.get("effectiveStatus") == "active" and not self.host.get(
                "isStale", True
            )
        if self.key == "updates_available":
            value = self.host.get("updatesCount")
            return value > 0 if value is not None else None
        return self.host.get("needs_reboot")
