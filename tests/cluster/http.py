"""Small JSON client and a wait loop, shared by the cluster tests."""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any


def call(method: str, url: str, body: dict | None = None, opener: urllib.request.OpenerDirector | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "X-Requested-With": "tests"}
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with (opener or urllib.request.build_opener()).open(request, timeout=60) as answer:
            return json.loads(answer.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{method} {url}: {error.code} {error.read().decode()[:2000]}") from error


def wait_for[T](what: str, check: Callable[[], T | None], seconds: float = 90) -> T:
    """Ask again until check() gives a true value. Errors count as "not yet": processes restart in these tests."""
    end = time.monotonic() + seconds
    last: object = None
    while time.monotonic() < end:
        try:
            last = check()
            if last:
                return last
        except (OSError, RuntimeError, ValueError) as error:
            last = error
        time.sleep(1)
    raise AssertionError(f"Waited {seconds:.0f} s for {what}. Last: {last}")
