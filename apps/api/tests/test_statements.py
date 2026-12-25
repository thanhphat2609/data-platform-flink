import pytest

from app.flink.statements import NotAllowed, one_select, words


@pytest.mark.parametrize(
    ("sql", "runs"),
    [
        ("SELECT 1", "SELECT 1"),
        ("  -- totals\nselect 1 ;\n-- the end", "  -- totals\nselect 1"),
        ("WITH a AS (SELECT 1) SELECT * FROM a;", "WITH a AS (SELECT 1) SELECT * FROM a"),
        ("SELECT ';' AS semicolon -- ; here too", "SELECT ';' AS semicolon"),
    ],
)
def test_one_select_is_allowed(sql: str, runs: str) -> None:
    assert one_select(sql) == runs


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "-- nothing",
        "INSERT INTO a SELECT 1",
        "SELECT 1; SELECT 2",
        "SELECT 1; DROP TABLE a",
        "/* SELECT */ DROP TABLE a",
        "`SELECT` 1",
        "SET 'x' = 'y'",
        "ADD JAR '/tmp/x.jar'",
    ],
)
def test_everything_else_is_refused(sql: str) -> None:
    with pytest.raises(NotAllowed):
        one_select(sql)


def test_a_text_at_the_end_stays() -> None:
    assert one_select("SELECT * FROM a WHERE b = 'x;' ; -- done") == "SELECT * FROM a WHERE b = 'x;'"


def test_words_are_the_names_in_the_code() -> None:
    assert words("SELECT `City` FROM orders -- customers\nWHERE a = 'payments'") >= {"city", "orders", "a"}
    assert not words("SELECT 1 -- customers\n, 'payments'") & {"customers", "payments"}
