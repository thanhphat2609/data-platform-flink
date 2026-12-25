"""A small client for the runner, which runs the Python of users. See apps/runner."""

from typing import Any

import httpx

from .errors import FlinkError, from_trace


class Runner:
    def __init__(self, url: str) -> None:
        self._http = httpx.AsyncClient(base_url=url, timeout=150)  # it may wait for its turn, then has 60 seconds

    async def ask(self, action: str, **question: Any) -> dict[str, Any]:
        try:
            response = await self._http.post("/run", json={"action": action, **question})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise FlinkError("The Python runner does not answer") from error
        answer = response.json()
        if "problem" in answer:
            raise _error(**answer["problem"])
        return answer

    async def close(self) -> None:
        await self._http.aclose()


def _error(message: str = "", trace: str = "", line: int | None = None, function: str | None = None) -> FlinkError:
    """A line in a function is not a line in the text that the user looks at, so it goes into the message."""
    error = from_trace(trace) if trace else FlinkError(message, from_statement=True)
    if function:
        error.message = f"Function {function}{f', line {line}' if line else ''}: {error.message}"
    elif line:
        error.line, error.column = line, None
    return error
