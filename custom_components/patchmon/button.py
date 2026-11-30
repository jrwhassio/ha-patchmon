"""Create a patch run, refresh inventory or explicitly rearm after an error."""

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError

from .api import PatchMonError
from .entity import PatchMonEntity, add_hosts


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry,
        async_add_entities,
        lambda c, h: [
            PatchMonButton(c, h, k) for k in ("create_patch", "refresh", "reset_guard")
        ],
    )


class PatchMonButton(PatchMonEntity, ButtonEntity):
    def __init__(self, coordinator, host_id, key):
        super().__init__(coordinator, host_id, key)
        self.key = key
        self._attr_name = {
            "create_patch": "Patchauftrag erstellen",
            "refresh": "Aktualisieren",
            "reset_guard": "Auftragssperre zurücksetzen",
        }[key]
        self._attr_icon = {
            "create_patch": "mdi:calendar-plus",
            "refresh": "mdi:refresh",
            "reset_guard": "mdi:lock-reset",
        }[key]
        if key == "reset_guard":
            self._attr_entity_registry_enabled_default = False

    async def async_press(self):
        try:
            if self.key == "create_patch":
                await self.coordinator.planner.queue(self.host_id)
            elif self.key == "reset_guard":
                await self.coordinator.planner.reset_guard(self.host_id)
            await self.coordinator.async_request_refresh()
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err
