"""Edit start time and timezone through native HA device controls."""

from homeassistant.components.text import TextEntity, TextMode

from .editor_entity import PatchMonEditorEntity
from .entity import add_hosts
from .plan_editor import TIME_PATTERN


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry, async_add_entities,
        lambda c, h: [PatchMonTime(c, h), PatchMonTimezone(c, h)],
    )


class PatchMonTime(PatchMonEditorEntity, TextEntity):
    _attr_name = "Patchstart HH:MM (Entwurf)"
    _attr_native_min = 5
    _attr_native_max = 5
    _attr_pattern = TIME_PATTERN
    _attr_mode = TextMode.TEXT
    _attr_icon = "mdi:clock-outline"
    modes = ("daily", "weekly")

    def __init__(self, coordinator, host_id):
        # Keep the beta.1/V0.1.1 entity identity.
        super().__init__(coordinator, host_id, "patch_time")

    @property
    def native_value(self):
        return self.settings["fixed_time"]

    async def async_set_value(self, value):
        await self.stage("fixed_time", value)


class PatchMonTimezone(PatchMonEditorEntity, TextEntity):
    _attr_name = "Zeitzone Wochenplan (Entwurf)"
    _attr_native_min = 1
    _attr_native_max = 100
    _attr_mode = TextMode.TEXT
    _attr_icon = "mdi:earth"
    modes = ("weekly",)

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "plan_timezone")

    @property
    def native_value(self):
        return self.settings["timezone"]

    async def async_set_value(self, value):
        await self.stage("timezone", value)
