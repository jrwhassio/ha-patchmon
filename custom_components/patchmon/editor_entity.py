"""Common helpers for per-device local configuration controls."""

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory

from .api import PatchMonError
from .engine import effective_plan
from .entity import PatchMonEntity
from .plan_editor import draft_settings


class PatchMonEditorEntity(PatchMonEntity):
    _attr_entity_category = EntityCategory.CONFIG
    modes = None

    @property
    def settings(self):
        return draft_settings(
            self.item, effective_plan(self.item), self.coordinator.hass.config.time_zone
        )

    @property
    def available(self):
        return super().available and (
            self.modes is None or self.settings["mode"] in self.modes
        )

    async def stage(self, field, value):
        try:
            await self.coordinator.planner.stage_plan(
                self.host_id, field, value, self.coordinator.hass.config.time_zone
            )
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            self.coordinator.async_update_listeners()
