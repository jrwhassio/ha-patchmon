"""Common device identity and dynamic host discovery."""

from homeassistant.core import callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class PatchMonEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, host_id, key):
        super().__init__(coordinator)
        self.host_id = host_id
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{host_id}_{key}"

    @property
    def host(self):
        return self.coordinator.data["hosts"].get(self.host_id, {})

    @property
    def item(self):
        return self.coordinator.planner.host_state(self.host_id)

    @property
    def available(self):
        return super().available and self.host_id in self.coordinator.data.get(
            "hosts", {}
        )

    @property
    def device_info(self):
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self.coordinator.entry.entry_id}_{self.host_id}")},
            name=self.host.get("friendly_name")
            or self.host.get("hostname")
            or self.host_id,
            manufacturer="PatchMon",
            model=self.host.get("os_type"),
            sw_version=self.host.get("agent_version"),
            configuration_url=self.coordinator.api.url + "/hosts/" + self.host_id,
        )

    @property
    def extra_state_attributes(self):
        return {
            "host_id": self.host_id,
            "config_entry_id": self.coordinator.entry.entry_id,
        }


def add_hosts(entry, async_add_entities, factory):
    coordinator = entry.runtime_data
    known = set()

    @callback
    def discover():
        new = set(coordinator.data["hosts"]) - known
        known.update(new)
        async_add_entities(
            [
                entity
                for host_id in sorted(new)
                for entity in factory(coordinator, host_id)
            ]
        )

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))
