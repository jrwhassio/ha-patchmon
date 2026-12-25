"""Weekly calendar calculations; timestamps are compared in UTC."""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .api import PatchMonError


def weekly_plan(days, timezone, security_mode):
    if not isinstance(days, (list, tuple)) or not days or any(
        type(d) is not int or not 0 <= d <= 6 for d in days
    ):
        raise PatchMonError("Choose weekdays 0 (Monday) to 6 (Sunday)")
    if not isinstance(timezone, str):
        raise PatchMonError("Choose an IANA timezone")
    try:
        ZoneInfo(timezone)
    except (ValueError, ZoneInfoNotFoundError) as err:
        raise PatchMonError("Unknown IANA timezone") from err
    if security_mode not in ("window", "immediate"):
        raise PatchMonError("Choose security mode window or immediate")
    return {
        "weekdays": sorted(set(days)),
        "timezone": timezone,
        "security_mode": security_mode,
    }


def next_start(plan, now):
    """Skip nonexistent/ambiguous wall times rather than guess a DST instant."""
    zone = ZoneInfo(plan["timezone"])
    if now.tzinfo is None:
        raise ValueError("An aware timestamp is required")
    now = now.astimezone(UTC)
    today = now.astimezone(zone).date()
    clock = time.fromisoformat(plan["fixed_time"])
    for offset in range(15):
        day = today + timedelta(days=offset)
        if day.weekday() not in plan["weekdays"]:
            continue
        wall = datetime.combine(day, clock)
        candidates = set()
        for fold in (0, 1):
            instant = wall.replace(tzinfo=zone, fold=fold).astimezone(UTC)
            if instant.astimezone(zone).replace(tzinfo=None) == wall:
                candidates.add(instant)
        if len(candidates) == 1:
            instant = candidates.pop()
            if instant > now:
                return instant
    raise PatchMonError("No unambiguous weekly start found")
