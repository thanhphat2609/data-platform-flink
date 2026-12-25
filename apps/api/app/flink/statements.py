"""What a live query may be: one SELECT. And which tables and functions a query, or a Python job, names."""

import ast
import re

_SKIP = re.compile(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'", re.S)
_WORD = re.compile(r"`([^`]+)`|([A-Za-z_]\w*)")
_CALL = re.compile(r"`([^`]+)`\s*\(|([A-Za-z_]\w*)\s*\(")
_READS = {"SELECT", "WITH", "VALUES"}


class NotAllowed(ValueError):
    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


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
    return {_name(word) for word in _WORD.findall(_SKIP.sub(" ", sql))}


def names(sql: str, python: str) -> set[str]:
    """Every name that could be a table. In Python, tables are named in texts: t_env.from_path("orders")."""
    return words(sql).union(*map(words, _texts(python)))


def calls(sql: str, python: str) -> set[str]:
    """Every name that could be a function: name(...) in SQL, and in Python also call("name", ...)."""
    found = {_name(call) for text in [sql, *_texts(python)] for call in _CALL.findall(_SKIP.sub(" ", text))}
    return found | {text.lower() for text in _texts(python)}


def check_python(code: str) -> str:
    """The code, or NotAllowed with the line of the mistake."""
    try:
        ast.parse(code)
    except (SyntaxError, ValueError) as error:
        raise NotAllowed(getattr(error, "msg", str(error)), getattr(error, "lineno", None)) from error
    return code


def _name(found: tuple[str, str]) -> str:
    return (found[0] or found[1]).lower()


def _texts(python: str) -> list[str]:
    nodes = ast.walk(ast.parse(python))
    return [node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def _without_end(sql: str) -> str:
    """Cut the semicolon at the end, and what follows it: only spaces and comments."""
    masked = _SKIP.sub(lambda skipped: ("'" if skipped[0][0] == "'" else " ") * len(skipped[0]), sql)
    end = masked.rstrip("; \n\t\r")
    return sql[: len(end)]
