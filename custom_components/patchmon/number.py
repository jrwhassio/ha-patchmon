"""Native delay input for the legacy delayed planning mode."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime

from .editor_entity import PatchMonEditorEntity
from .entity import add_hosts


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(entry, async_add_entities, lambda c, h: [PatchMonDelay(c, h)])


class PatchMonDelay(PatchMonEditorEntity, NumberEntity):
    _attr_name = "Verzögerung (Entwurf)"
    _attr_native_min_value = 1
    _attr_native_max_value = 10080
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:timer-outline"
    modes = ("delayed",)

    def __init__(self, coordinator, host_id):
        super().__init__(coordinator, host_id, "plan_delay")

    @property
    def native_value(self):
        return self.settings["delay_minutes"]

    async def async_set_native_value(self, value):
        await self.stage("delay_minutes", value)
