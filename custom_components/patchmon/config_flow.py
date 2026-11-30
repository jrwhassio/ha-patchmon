"""UI setup, reconfiguration and reauthentication."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    AuthenticationError,
    PatchMonClient,
    PatchMonError,
    PermissionError,
    normalize_url,
)
from .const import DOMAIN


def schema(defaults):
    return vol.Schema(
        {
            vol.Required(CONF_URL, default=defaults.get(CONF_URL, "")): str,
            vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, "")): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(
                CONF_VERIFY_SSL, default=defaults.get(CONF_VERIFY_SSL, True)
            ): bool,
        }
    )


class PatchMonConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._form("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        return await self._form("reconfigure", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._form("reauth_confirm", user_input)

    async def _form(self, step, user_input):
        errors = {}
        entry = (
            self._get_reauth_entry()
            if step == "reauth_confirm"
            else self._get_reconfigure_entry()
            if step == "reconfigure"
            else None
        )
        defaults = dict(entry.data) if entry else {}
        if user_input is not None:
            defaults.update(user_input)
            try:
                data = dict(user_input)
                data[CONF_URL] = normalize_url(data[CONF_URL])
                if entry and data[CONF_URL] != entry.data[CONF_URL]:
                    raise ValueError("Remove and re-add to change server")
                api = PatchMonClient(
                    async_get_clientsession(self.hass),
                    data[CONF_URL],
                    data[CONF_USERNAME],
                    data[CONF_PASSWORD],
                    data[CONF_VERIFY_SSL],
                )
                await api.validate()
                await self.async_set_unique_id(data[CONF_URL])
                self._abort_if_unique_id_configured() if not entry else None
                if entry:
                    return self.async_update_reload_and_abort(entry, data_updates=data)
                return self.async_create_entry(
                    title=f"PatchMon ({data[CONF_URL]})", data=data
                )
            except AuthenticationError:
                errors["base"] = "invalid_auth"
            except PermissionError:
                errors["base"] = "missing_permission"
            except PatchMonError:
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "invalid_url"
        return self.async_show_form(
            step_id=step, data_schema=schema(defaults), errors=errors
        )
