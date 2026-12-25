from datetime import UTC, datetime

import pytest

from app.batch.schedule import WrongSchedule, check_zone, last_period, next_times, periods
from app.batch.tasks import WrongTasks, fill, in_order

HANOI = "Asia/Ho_Chi_Minh"  # 7 hours before UTC, all year


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_the_time_zone_counts() -> None:
    assert next(next_times("0 6 * * *", HANOI, at("2026-01-01T00:00"))) == at("2026-01-01T23:00")


def test_a_daily_time_stays_when_the_clock_changes() -> None:
    days = next_times("0 6 * * *", "Europe/Berlin", at("2026-03-28T12:00"))
    assert [next(days), next(days)] == [at("2026-03-29T04:00"), at("2026-03-30T04:00")]


def test_the_last_period_ends_at_the_last_time_of_the_schedule() -> None:
    daily = last_period("0 6 * * *", "UTC", at("2026-01-10T06:00:03"))
    assert daily == (at("2026-01-09T06:00"), at("2026-01-10T06:00"))
    assert last_period(None, HANOI, at("2026-01-10T12:00")) == (at("2026-01-08T17:00"), at("2026-01-09T17:00"))


def test_periods_follow_each_other() -> None:
    found = list(periods("0 0 * * *", "UTC", at("2026-01-01T00:00"), at("2026-01-03T00:00")))
    assert found == [(at("2026-01-01T00:00"), at("2026-01-02T00:00")), (at("2026-01-02T00:00"), at("2026-01-03T00:00"))]


def test_wrong_words() -> None:
    with pytest.raises(WrongSchedule):
        next_times("every day", "UTC", at("2026-01-01T00:00"))
    for zone in ("Mars/Base", "../etc/passwd", ""):
        with pytest.raises(WrongSchedule):
            check_zone(zone)


def test_tasks_run_after_the_ones_they_need() -> None:
    assert in_order({"c": ["a", "b"], "b": ["a"], "a": []}) == ["a", "b", "c"]
    with pytest.raises(WrongTasks, match="wait for each other: a, b"):
        in_order({"a": ["b"], "b": ["a"], "c": []})
    with pytest.raises(WrongTasks, match="no task x"):
        in_order({"a": ["x"]})


def test_the_period_is_written_in_the_time_zone_of_the_job() -> None:
    sql = fill("{{ day }}, {{start}}, {{ end }}", at("2026-01-08T17:00"), at("2026-01-09T17:00"), HANOI)
    assert sql == "DATE '2026-01-09', TIMESTAMP '2026-01-09 00:00:00', TIMESTAMP '2026-01-10 00:00:00'"
    with pytest.raises(WrongTasks):
        fill("{{ ds }}", at("2026-01-08T17:00"), at("2026-01-09T17:00"), HANOI)
