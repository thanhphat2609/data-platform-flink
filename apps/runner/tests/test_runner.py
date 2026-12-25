"""The runner with real processes and real PyFlink, but without Flink. The browser tests cover the rest."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402

SHOUT = """
from pyflink.table.udf import udf

@udf(result_type="STRING")
def shout(text):
    print("shouting", text)
    return text.upper()
"""
WORDS = """
from pyflink.table.udf import udtf

@udtf(result_types=["STRING", "INT"])
def words(text):
    for word in text.split():
        yield word, len(word)
"""


def try_it(name: str, code: str, *arguments: object) -> dict:
    return server.run({"action": "try", "name": name, "code": code, "rows": [[one] for one in arguments]})


def test_a_function_gives_one_value_for_each_row() -> None:
    assert try_it("shout", SHOUT, "a", "b") == {"rows": ["A", "B"], "printed": "shouting a\nshouting b\n"}


def test_a_table_function_gives_many() -> None:
    assert try_it("words", WORDS, "one three")["rows"] == [[["one", 3], ["three", 5]]]


@pytest.mark.parametrize(
    ("code", "message", "line"),
    [
        (SHOUT.replace("upper", "uper"), "AttributeError: 'str' object has no attribute 'uper'", 7),
        ("def shout(:", "SyntaxError: invalid syntax", 1),
        ("import nothing_like_this", "ModuleNotFoundError: No module named 'nothing_like_this'", 1),
        ("raise SystemExit(3)", "SystemExit: 3", 1),
        ("x = 1", "The code has no function shout", None),
        ("def shout(text): return text", "Write @udf(result_type=...) above the function shout", None),
    ],
)
def test_a_problem_says_where(code: str, message: str, line: int | None) -> None:
    problem = try_it("shout", code, "a")["problem"]
    assert problem["message"].startswith(message)
    assert problem.get("line") == line


def test_code_that_does_not_end_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "SECONDS", 1)
    problem = try_it("shout", "while True: pass", "a")["problem"]
    assert problem["message"] == "The Python code was not done after 1 seconds"


def test_a_process_that_dies_gives_an_answer() -> None:
    problem = try_it("shout", "import os; os._exit(7)", "a")["problem"]
    assert problem["message"] == "Python ended without an answer (exit code 7)"
