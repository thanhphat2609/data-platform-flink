"""When a batch job runs, and which period of time each run is about."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cronsim import CronSim, CronSimError

Period = tuple[datetime, datetime]  # from (included) to (not included)


class WrongSchedule(ValueError):
    pass


def check_zone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as error:
        raise WrongSchedule(f"There is no time zone {name}") from error
    return name


def next_times(cron: str, zone: str, after: datetime) -> Iterator[datetime]:
    return _times(cron, zone, after)


def last_period(cron: str | None, zone: str, at: datetime) -> Period:
    """The newest period that is over: between the last two times of the schedule. Without a schedule: yesterday."""
    past = _times(cron or "0 0 * * *", zone, at.replace(second=0, microsecond=0) + timedelta(minutes=1), back=True)
    end = next(past)
    return next(past), end


def periods(cron: str | None, zone: str, since: datetime, until: datetime) -> Iterator[Period]:
    """Every period between two moments, the oldest first."""
    times = _times(cron or "0 0 * * *", zone, since - timedelta(minutes=1))
    start = next(times)
    for end in times:
        if end > until:
            return
        yield start, end
        start = end


def _times(cron: str, zone: str, at: datetime, back: bool = False) -> Iterator[datetime]:
    try:
        found = CronSim(cron, at.astimezone(ZoneInfo(zone)), reverse=back)
    except CronSimError as error:
        raise WrongSchedule(f"This is not a schedule: {cron}") from error
    return (moment.astimezone(UTC) for moment in found)
