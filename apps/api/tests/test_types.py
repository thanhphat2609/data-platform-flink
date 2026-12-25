import pytest

from app.connections.types import mysql_type, sqlserver_type


@pytest.mark.parametrize(
    ("written", "flink"),
    [
        ("bigint", "BIGINT"),
        ("bigint unsigned", "DECIMAL(20, 0)"),
        ("int unsigned", "BIGINT"),
        ("tinyint(1)", "BOOLEAN"),
        ("tinyint(4)", "TINYINT"),
        ("decimal(10,2)", "DECIMAL(10, 2)"),
        ("decimal(65,2)", None),  # Flink has 38 digits
        ("datetime", "TIMESTAMP(0)"),
        ("datetime(6)", "TIMESTAMP(6)"),
        ("enum('a','b')", "STRING"),
        ("geometry", None),
    ],
)
def test_mysql(written: str, flink: str | None) -> None:
    assert mysql_type(written) == flink


@pytest.mark.parametrize(
    ("row", "flink"),
    [
        (("int", 10, 0, None), "INT"),
        (("tinyint", 3, 0, None), "SMALLINT"),  # 0 to 255 there
        (("numeric", 12, 4, None), "DECIMAL(12, 4)"),
        (("datetime2", None, None, 7), "TIMESTAMP(7)"),
        (("datetime2", None, None, 0), "TIMESTAMP(0)"),
        (("nvarchar", None, None, None), "STRING"),
        (("xml", None, None, None), None),
    ],
)
def test_sqlserver(row: tuple, flink: str | None) -> None:
    assert sqlserver_type(*row) == flink
