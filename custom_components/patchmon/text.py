"""Configure a daily start time directly on the server device page."""

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory

from .api import PatchMonError
from .engine import TIME_PATTERN, effective_plan
from .entity import PatchMonEntity, add_hosts


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(entry, async_add_entities, lambda c, h: [PatchMonTime(c, h)])


class PatchMonTime(PatchMonEntity, TextEntity):
    _attr_name = "Patchstart HH:MM (PatchMon-Zeitzone)"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min = 5
    _attr_native_max = 5
    _attr_pattern = TIME_PATTERN
    _attr_mode = TextMode.TEXT
    _attr_icon = "mdi:clock-outline"

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "patch_time")

    @property
    def native_value(self):
        return effective_plan(self.item).get("fixed_time")

    async def async_set_value(self, value):
        try:
            await self.coordinator.planner.configure(self.host_id, fixed_time=value)
            await self.coordinator.async_request_refresh()
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err
