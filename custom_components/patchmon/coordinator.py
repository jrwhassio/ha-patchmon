"""Coordinated inventory polling and explicit per-host automation."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthenticationError, PatchMonError
from .const import DOMAIN
from .engine import Planner, automation_enabled, eligible

_LOGGER = logging.getLogger(__name__)


class PatchMonCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, api):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=5),
        )
        self.entry = entry
        self.api = api
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.planner = None
        self.automation_ready = False

    async def async_initialize(self):
        state = await self.store.async_load() or {}
        self.planner = Planner(
            self.api, self.entry.entry_id, state, self.store.async_save
        )
        if self.planner.migrated:
            await self.store.async_save(self.planner.state)

    async def _async_update_data(self):
        try:
            hosts = await self.api.hosts()
            runs = await self.api.active_runs()
            policies = await self.api.policies()
            await self.planner.observe(hosts, runs)
            if self.automation_ready:
                for host_id, host in hosts.items():
                    item = self.planner.host_state(host_id)
                    if (
                        not automation_enabled(item)
                        or item.get("guard")
                        or not eligible(host)
                        or any(r.get("host_id") == host_id for r in runs)
                    ):
                        continue
                    try:
                        await self.planner.queue(host_id, automatic=True)
                    except AuthenticationError:
                        raise
                    except PatchMonError as err:
                        # A failed prerequisite is visible and retried next poll;
                        # an uncertain trigger has a persistent guard and is not retried.
                        if item.get("error") != str(err):
                            _LOGGER.warning(
                                "PatchMon auto planning for %s: %s", host_id, err
                            )
                        item["error"] = str(err)
                        await self.store.async_save(self.planner.state)
                runs = await self.api.active_runs()
            return {"hosts": hosts, "runs": runs, "policies": policies}
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except PatchMonError as err:
            raise UpdateFailed(str(err)) from err
