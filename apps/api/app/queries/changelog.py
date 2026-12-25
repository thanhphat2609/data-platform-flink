"""The rows a person sees now. A streaming query sends changes: new rows, and old rows that changed."""

from typing import Any


class LiveRows:
    def __init__(self, limit: int) -> None:
        self._limit = limit
        self.rows: list[list[Any]] = []
        self.full = False
        self._changed_at: int | None = None  # where the next new version of a row goes

    def apply(self, kind: str, row: list[Any]) -> None:
        match kind:
            case "INSERT":
                self._add(row)
            case "UPDATE_BEFORE":
                self._changed_at = self._remove(row)
            case "UPDATE_AFTER":
                if self._changed_at is None:
                    self._add(row)
                else:
                    self.rows.insert(self._changed_at, row)  # keep its place, so that the table does not jump
                    self._changed_at = None
            case "DELETE":
                self._remove(row)

    def _add(self, row: list[Any]) -> None:
        if len(self.rows) >= self._limit:
            self.full = True
        else:
            self.rows.append(row)

    def _remove(self, row: list[Any]) -> int | None:
        try:
            place = self.rows.index(row)
        except ValueError:
            return None
        del self.rows[place]
        return place
