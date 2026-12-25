"""What a live query may be: one SELECT. And which tables it names."""

import re

_SKIP = re.compile(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'", re.S)
_WORD = re.compile(r"`([^`]+)`|([A-Za-z_]\w*)")
_READS = {"SELECT", "WITH", "VALUES"}


class NotAllowed(ValueError):
    pass


def one_select(sql: str) -> str:
    """The query without its last semicolon, or NotAllowed."""
    code = _SKIP.sub(" ", sql).strip()
    if not code:
        raise NotAllowed("Write a query first")
    if ";" in code.rstrip("; \n\t\r"):
        raise NotAllowed("Run one query at a time. Select the one you want to run")
    first = _WORD.search(code)
    if first is None or (first[2] or "").upper() not in _READS:
        raise NotAllowed("A worksheet only reads data: start with SELECT or WITH")
    return _without_end(sql)


def words(sql: str) -> set[str]:
    """Every name in the query, in lower case. Text and comments do not count."""
    return {(quoted or plain).lower() for quoted, plain in _WORD.findall(_SKIP.sub(" ", sql))}


def _without_end(sql: str) -> str:
    """Cut the semicolon at the end, and what follows it: only spaces and comments."""
    masked = _SKIP.sub(lambda skipped: ("'" if skipped[0][0] == "'" else " ") * len(skipped[0]), sql)
    end = masked.rstrip("; \n\t\r")
    return sql[: len(end)]
