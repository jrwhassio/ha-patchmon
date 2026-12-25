"""Native selectors for planning and security update strategy."""

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError

from .editor_entity import PatchMonEditorEntity
from .entity import add_hosts
from .plan_editor import MODES, SECURITY


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry, async_add_entities,
        lambda c, h: [PatchMonPlanMode(c, h), PatchMonSecurityMode(c, h)],
    )


class PatchMonPlanMode(PatchMonEditorEntity, SelectEntity):
    _attr_name = "Planungsart (Entwurf)"
    _attr_icon = "mdi:calendar-cog"
    _attr_options = list(MODES.values())

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "plan_mode")

    @property
    def current_option(self):
        return MODES[self.settings["mode"]]

    async def async_select_option(self, option):
        value = next((k for k, label in MODES.items() if label == option), None)
        if value is None:
            raise HomeAssistantError("Ungültige Planungsart")
        await self.stage("mode", value)


class PatchMonSecurityMode(PatchMonEditorEntity, SelectEntity):
    _attr_name = "Sicherheitsupdates (Entwurf)"
    _attr_icon = "mdi:shield-clock"
    _attr_options = list(SECURITY.values())
    modes = ("weekly",)

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "security_mode")

    @property
    def current_option(self):
        return SECURITY[self.settings["security_mode"]]

    async def async_select_option(self, option):
        value = next((k for k, label in SECURITY.items() if label == option), None)
        if value is None:
            raise HomeAssistantError("Ungültige Sicherheitsregel")
        await self.stage("security_mode", value)
