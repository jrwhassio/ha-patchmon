"""PatchMon integration: monitoring and server-side patch planning."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PatchMonClient, PatchMonError
from .const import DOMAIN, PLATFORMS
from .coordinator import PatchMonCoordinator
from .engine import valid_host

BASE = {vol.Required("config_entry_id"): cv.string, vol.Required("host_id"): cv.string}
PLAN = vol.Schema(
    {
        **BASE,
        vol.Exclusive("fixed_time", "timing"): cv.string,
        vol.Exclusive("delay_minutes", "timing"): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=10080)
        ),
    }
)

WEEKLY = vol.Schema(
    {
        **BASE,
        vol.Required("fixed_time"): cv.string,
        vol.Required("weekdays"): [vol.All(vol.Coerce(int), vol.Range(min=0, max=6))],
        vol.Required("timezone"): cv.string,
        vol.Required("security_mode", default="window"): vol.In(("window", "immediate")),
    }
)


async def async_setup(hass, config):
    """Register actions once; resolve the chosen config entry on every call."""

    async def handle(call):
        entry = hass.config_entries.async_get_entry(call.data["config_entry_id"])
        if (
            not entry
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            raise ServiceValidationError("Choose a loaded PatchMon configuration")
        coordinator = entry.runtime_data
        planner = coordinator.planner
        try:
            host_id = valid_host(call.data["host_id"])
            if host_id not in (coordinator.data or {}).get("hosts", {}):
                raise PatchMonError("Host does not belong to this PatchMon instance")
            if call.service == "configure_schedule":
                result = await planner.configure(
                    host_id,
                    fixed_time=call.data.get("fixed_time"),
                    delay_minutes=call.data.get("delay_minutes"),
                )
            elif call.service == "configure_weekly":
                result = await planner.configure(
                    host_id,
                    fixed_time=call.data["fixed_time"],
                    weekdays=call.data["weekdays"],
                    timezone=call.data["timezone"],
                    security_mode=call.data["security_mode"],
                )
            elif call.service == "create_patch":
                result = await planner.queue(host_id)
            else:
                await planner.reset_guard(host_id)
                result = {"reset": True, "host_id": host_id}
            await coordinator.async_request_refresh()
            return result
        except PatchMonError as err:
            raise HomeAssistantError(str(err)) from err

    for name in ("configure_schedule", "configure_weekly", "create_patch", "reset_guard"):
        hass.services.async_register(
            DOMAIN,
            name,
            handle,
            schema={"configure_schedule": PLAN, "configure_weekly": WEEKLY}.get(
                name, vol.Schema(BASE)
            ),
            supports_response=SupportsResponse.OPTIONAL,
        )
    return True


async def async_setup_entry(hass, entry):
    api = PatchMonClient(
        async_get_clientsession(hass),
        entry.data["url"],
        entry.data["username"],
        entry.data["password"],
        entry.data.get("verify_ssl", True),
    )
    coordinator = PatchMonCoordinator(hass, entry, api)
    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.automation_ready = True


async def async_unload_entry(hass, entry):
    entry.runtime_data.automation_ready = False
    try:
        await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    except Exception:
        entry.runtime_data.automation_ready = True
        raise


async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
