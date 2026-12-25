import pytest

from app.db.models import StreamTable
from app.tables.ddl import check_type, create_table

TABLE = StreamTable(
    name="orders",
    topic="shop.orders",
    columns=[{"name": "id", "type": "BIGINT"}, {"name": "at", "type": "TIMESTAMP_LTZ(3)"}],
    time_column="at",
    late_seconds=5,
    key_columns=[],
)


def test_the_whole_statement() -> None:
    assert create_table(TABLE, "kafka:9092", "earliest", now=0) == (
        "CREATE TEMPORARY TABLE `orders` (\n"
        "  `id` BIGINT,\n"
        "  `at` TIMESTAMP_LTZ(3),\n"
        "  WATERMARK FOR `at` AS `at` - INTERVAL '0 00:00:05' DAY TO SECOND\n"
        ") WITH (\n"
        "  'topic' = 'shop.orders',\n"
        "  'properties.bootstrap.servers' = 'kafka:9092',\n"
        "  'connector' = 'kafka',\n"
        "  'format' = 'json',\n"
        "  'json.timestamp-format.standard' = 'ISO-8601',\n"
        "  'json.ignore-parse-errors' = 'true',\n"
        "  'scan.startup.mode' = 'earliest-offset'\n"
        ")"
    )


def test_a_table_with_a_key_keeps_the_newest_row_of_each_key() -> None:
    table = StreamTable(
        name="t", topic="t", columns=[{"name": "id", "type": "BIGINT"}], time_column=None, key_columns=["id"]
    )
    statement = create_table(table, "kafka:9092", "latest", now=0)
    assert "PRIMARY KEY (`id`) NOT ENFORCED" in statement
    assert "'connector' = 'upsert-kafka'" in statement
    assert "scan.startup" not in statement, "it must always read the whole topic"


def test_read_from_some_time_ago() -> None:
    statement = create_table(TABLE, "kafka:9092", "1h", now=10_000)
    assert "'scan.startup.timestamp-millis' = '6400000'" in statement


@pytest.mark.parametrize("text", ["BIGINT", "DECIMAL(10, 2)", "ARRAY<ROW<`a b` INT, c STRING>>", "MAP<STRING, INT>"])
def test_types(text: str) -> None:
    assert check_type(text) == text


@pytest.mark.parametrize(
    "text", ["", "INT) WITH ('connector' = 'x'", "INT) x (", "ARRAY<INT", "INT; DROP", "ROW<`a INT>", "STRING 'x'"]
)
def test_a_type_cannot_break_out(text: str) -> None:
    with pytest.raises(ValueError):
        check_type(text)
