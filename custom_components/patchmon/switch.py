"""Per-host persistent opt-in for automatic server-side planning."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import PatchMonError
from .editor_entity import PatchMonEditorEntity
from .engine import automation_enabled
from .entity import PatchMonEntity, add_hosts
from .plan_editor import DAYS


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry, async_add_entities,
        lambda c, h: [PatchMonAutoSwitch(c, h)] + [
            PatchMonWeekday(c, h, day) for day in range(7)
        ],
    )


class PatchMonAutoSwitch(PatchMonEntity, SwitchEntity):
    _attr_name = "Automatisch Patchauftrag erstellen"
    _attr_icon = "mdi:calendar-sync"

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "automatic_planning")

    @property
    def is_on(self):
        return automation_enabled(self.item)

    async def async_turn_on(self, **kwargs):
        try:
            await self.coordinator.planner.set_enabled(self.host_id, True)
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err
        self.coordinator.async_update_listeners()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        await self.coordinator.planner.set_enabled(self.host_id, False)
        self.coordinator.async_update_listeners()


class PatchMonWeekday(PatchMonEditorEntity, SwitchEntity):
    _attr_icon = "mdi:calendar-check"
    modes = ("weekly",)

    def __init__(self, coordinator, host_id, day):
        super().__init__(coordinator, host_id, f"plan_weekday_{day}")
        self.day = day
        self._attr_name = f"Wochenplan {DAYS[day]} (Entwurf)"

    @property
    def is_on(self):
        return self.day in self.settings["weekdays"]

    async def async_turn_on(self, **kwargs):
        await self.stage(f"weekday_{self.day}", True)

    async def async_turn_off(self, **kwargs):
        await self.stage(f"weekday_{self.day}", False)
