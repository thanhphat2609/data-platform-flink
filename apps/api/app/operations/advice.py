"""Is a job too small or too large? Simple rules on the numbers that are taken once a minute."""

import math
from dataclasses import dataclass
from typing import Literal

Kind = Literal["wait", "fine", "more", "fewer", "look"]

_ENOUGH = 30  # samples: half an hour
_LONG_ENOUGH = 23  # hours, before a job is called too large: every day has a busy time
_BEHIND_SECONDS = 60
_FULL, _GOOD, _IDLE = 80, 50, 25  # percent


@dataclass(frozen=True)
class Load:
    """How a job was doing. `now` is the last 15 minutes, and `before` the 15 minutes before."""

    samples: int  # of the last day
    hours: float  # since the first of them
    read_per_second: float  # now
    waiting: float  # messages, now
    waiting_before: float
    busy: float  # percent of the busiest part, now
    busiest: float  # the same, higher than in 95 of 100 samples of the last day


@dataclass(frozen=True)
class Advice:
    kind: Kind
    text: str
    parallelism: int | None = None  # a better one


def advise(load: Load, parallelism: int) -> Advice:
    if load.samples < _ENOUGH:
        return Advice("wait", "The job has to run for half an hour before there is advice")
    behind = load.waiting / load.read_per_second if load.read_per_second else math.inf if load.waiting else 0
    if behind > _BEHIND_SECONDS:
        if load.waiting < 0.9 * load.waiting_before:
            return Advice("fine", "It is behind, and catches up")
        if load.busy >= _FULL:
            return Advice("more", "It is behind and always busy", parallelism * 2)
        return Advice(
            "look",
            "It is behind, but not busy. A higher parallelism does not help. Is the place it writes to slow, or is "
            "most of the work about one key?",
        )
    if load.busy >= _FULL:
        better = math.ceil(parallelism * load.busy / _GOOD)
        return Advice("more", "It keeps up, but it has no room for a busy hour", better)
    better = max(1, math.ceil(parallelism * load.busiest / _GOOD))
    if load.busiest < _IDLE and better < parallelism and load.hours >= _LONG_ENOUGH:
        return Advice("fewer", f"It was never more than {load.busiest:.0f} % busy in the last day", better)
    return Advice("fine", "It keeps up, and its size is right")
