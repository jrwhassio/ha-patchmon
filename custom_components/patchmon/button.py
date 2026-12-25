"""Create a patch run, refresh inventory or explicitly rearm after an error."""

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory

from .api import PatchMonError
from .entity import PatchMonEntity, add_hosts


async def async_setup_entry(hass, entry, async_add_entities):
    add_hosts(
        entry,
        async_add_entities,
        lambda c, h: [
            PatchMonButton(c, h, k) for k in ("create_patch", "refresh", "reset_guard", "apply_plan", "discard_plan")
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
            "apply_plan": "Patchplan übernehmen",
            "discard_plan": "Entwurf verwerfen",
        }[key]
        self._attr_icon = {
            "create_patch": "mdi:calendar-plus",
            "refresh": "mdi:refresh",
            "reset_guard": "mdi:lock-reset",
            "apply_plan": "mdi:content-save-check",
            "discard_plan": "mdi:undo",
        }[key]
        if key in ("apply_plan", "discard_plan"):
            self._attr_entity_category = EntityCategory.CONFIG
        if key == "reset_guard":
            self._attr_entity_registry_enabled_default = False

    async def async_press(self):
        try:
            if self.key == "apply_plan":
                await self.coordinator.planner.apply_draft(
                    self.host_id, self.coordinator.hass.config.time_zone
                )
                return
            if self.key == "discard_plan":
                await self.coordinator.planner.discard_draft(self.host_id)
                return
            if self.key == "create_patch":
                await self.coordinator.planner.queue(self.host_id)
            elif self.key == "reset_guard":
                await self.coordinator.planner.reset_guard(self.host_id)
            await self.coordinator.async_request_refresh()
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            self.coordinator.async_update_listeners()
