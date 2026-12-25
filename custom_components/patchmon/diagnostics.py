"""Diagnostics deliberately exclude URLs, credentials, hosts and package names."""

from .engine import automation_enabled


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    return {
        "integration_version": "0.2.0-beta.2",
        "api_contract": "PatchMon v2.1.8",
        "host_count": len((coordinator.data or {}).get("hosts", {})),
        "active_run_count": len((coordinator.data or {}).get("runs", [])),
        "last_update_success": coordinator.last_update_success,
        "automatic_hosts": sum(
            automation_enabled(s) for s in coordinator.planner.state.values()
        ),
        "guarded_hosts": sum(
            bool(s.get("guard")) for s in coordinator.planner.state.values()
        ),
    }
