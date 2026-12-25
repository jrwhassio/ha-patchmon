"""Pure helpers for the persistent native HA plan editor."""

import re
from copy import deepcopy

from .api import PatchMonError
from .schedule import weekly_plan

TIME_PATTERN = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
MODES = {
    "weekly": "Wochenplan",
    "daily": "Täglich",
    "delayed": "Verzögerung",
}
SECURITY = {
    "window": "Nächstes Wartungsfenster",
    "immediate": "Sofort (nur Sicherheitspakete)",
}
DAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")


def draft_settings(item, plan, default_timezone):
    if item.get("draft"):
        return deepcopy(item["draft"])
    mode = "weekly"
    if plan and not plan.get("weekdays"):
        mode = "delayed" if plan.get("delay_minutes") is not None else "daily"
    return {
        "mode": mode,
        "fixed_time": plan.get("fixed_time") or "23:00",
        "delay_minutes": plan.get("delay_minutes") or 60,
        "weekdays": list(plan.get("weekdays") or []),
        "timezone": plan.get("timezone") or default_timezone or "UTC",
        "security_mode": plan.get("security_mode") or "window",
    }


def edit_settings(settings, field, value):
    updated = deepcopy(settings)
    if field == "mode" and value in MODES:
        updated[field] = value
        if value != "weekly":
            updated["security_mode"] = "window"
    elif field == "fixed_time" and isinstance(value, str) and re.fullmatch(TIME_PATTERN, value):
        updated[field] = value
    elif field == "delay_minutes" and type(value) in (int, float) and (
        1 <= value <= 10080 and value == int(value)
    ):
        updated[field] = int(value)
    elif field == "timezone":
        weekly_plan([0], value, "window")
        updated[field] = value
    elif field == "security_mode" and value in SECURITY and settings["mode"] == "weekly":
        updated[field] = value
    elif field.startswith("weekday_") and field[8:] in tuple(str(i) for i in range(7)) and (
        type(value) is bool and settings["mode"] == "weekly"
    ):
        days = set(updated["weekdays"])
        day = int(field[8:])
        if value:
            days.add(day)
        else:
            days.discard(day)
        updated["weekdays"] = sorted(days)
    else:
        raise PatchMonError("Ungültige Planeinstellung")
    return updated


def plan_arguments(settings):
    mode = settings["mode"]
    if mode == "delayed":
        return {"delay_minutes": settings["delay_minutes"]}
    if mode == "daily":
        return {"fixed_time": settings["fixed_time"]}
    if mode == "weekly":
        return {
            "fixed_time": settings["fixed_time"],
            **weekly_plan(
                settings["weekdays"], settings["timezone"], settings["security_mode"]
            ),
        }
    raise PatchMonError("Ungültige Planungsart")
