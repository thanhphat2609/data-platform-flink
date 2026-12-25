import pytest

from app.connections.secrets import Secrets
from app.db.models import Connection, StreamTable
from app.lake.options import Lake
from app.tables.ddl import Ddl, check_type

LAKE = Lake("http://master:8181", "a-secret", {"io-impl": "S3FileIO"})
DDL = Ddl("kafka:9092", Secrets("a key for the tests"), LAKE)
TABLE = StreamTable(
    name="orders",
    topic="shop.orders",
    columns=[{"name": "id", "type": "BIGINT"}, {"name": "at", "type": "TIMESTAMP_LTZ(3)"}],
    time_column="at",
    late_seconds=5,
    key_columns=[],
)


def test_the_whole_statement() -> None:
    assert DDL.create(TABLE, "earliest") == (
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
    statement = DDL.create(table)
    assert "PRIMARY KEY (`id`) NOT ENFORCED" in statement
    assert "'connector' = 'upsert-kafka'" in statement
    assert "scan.startup" not in statement, "it must always read the whole topic"


def test_read_from_some_time_ago(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("time.time", lambda: 10_000)
    statement = DDL.create(TABLE, "1h")
    assert "'scan.startup.timestamp-millis' = '6400000'" in statement


def test_a_batch_job_reads_a_topic_from_start_to_end() -> None:
    statement = DDL.create(TABLE, "latest", use="batch")
    assert "'scan.startup.mode' = 'earliest-offset'" in statement
    assert "'scan.bounded.mode' = 'latest-offset'" in statement


@pytest.mark.parametrize(
    ("kind", "tls", "url"),
    [
        ("mysql", "verify", "jdbc:mysql://db:33/shop?sslMode=VERIFY_IDENTITY&"),
        ("mysql", "trust", "jdbc:mysql://db:33/shop?sslMode=REQUIRED&"),
        ("sqlserver", "verify", "jdbc:sqlserver://db:33;databaseName=shop;encrypt=true;trustServerCertificate=false'"),
        ("sqlserver", "trust", "jdbc:sqlserver://db:33;databaseName=shop;encrypt=true;trustServerCertificate=true'"),
    ],
)
def test_a_table_of_a_database(kind: str, tls: str, url: str) -> None:
    connection = Connection(
        kind=kind, host="db", port=33, database="shop", username="me", password=DDL.secrets.lock("it's"), tls=tls
    )
    table = StreamTable(
        name="t",
        connection=connection,
        database_table="dbo.t",
        columns=[{"name": "id", "type": "INT"}],
        time_column=None,
        key_columns=["id"],
    )
    statement = DDL.create(table)
    assert f"'url' = '{url}" in statement
    assert "'table-name' = 'dbo.t'" in statement
    assert "'password' = 'it''s'" in statement, "a quote must not end the text"
    assert "PRIMARY KEY (`id`) NOT ENFORCED" in statement


@pytest.mark.parametrize("text", ["BIGINT", "DECIMAL(10, 2)", "ARRAY<ROW<`a b` INT, c STRING>>", "MAP<STRING, INT>"])
def test_types(text: str) -> None:
    assert check_type(text) == text


@pytest.mark.parametrize(
    "text", ["", "INT) WITH ('connector' = 'x'", "INT) x (", "ARRAY<INT", "INT; DROP", "ROW<`a INT>", "STRING 'x'"]
)
def test_a_type_cannot_break_out(text: str) -> None:
    with pytest.raises(ValueError):
        check_type(text)


def test_only_a_streaming_job_follows_a_database() -> None:
    password = DDL.secrets.lock("secret")
    shop = Connection(
        kind="mysql", host="db", port=33, database="shop", username="me", password=password, tls="trust", follow=True
    )
    table = StreamTable(
        name="t", connection=shop, database_table="a$b", columns=[{"name": "id", "type": "INT"}], key_columns=["id"]
    )
    followed = DDL.create(table, use="stream")
    assert "'connector' = 'mysql-cdc'" in followed
    assert "'table-name' = 'a\\$b'" in followed, "the connector reads the name as a pattern"
    for use in ("live", "batch"):
        assert "'connector' = 'jdbc'" in DDL.create(table, use=use)
    table.key_columns = []
    assert "'connector' = 'jdbc'" in DDL.create(table, use="stream"), "without a key there is nothing to follow"
    shop.kind, table.key_columns, table.database_table = "sqlserver", ["id"], "dbo.t"
    followed = DDL.create(table, use="stream")
    assert "'connector' = 'sqlserver-cdc'" in followed
    assert "'table-name' = 'dbo.t'" in followed


def test_a_table_of_the_lake() -> None:
    table = StreamTable(name="t", lake=True, columns=[{"name": "id", "type": "INT"}], key_columns=[])
    once = DDL.create(table)
    assert "'uri' = 'http://master:8181/api/catalog'" in once
    assert "'credential' = 'platform:a-secret'" in once
    assert "'io-impl' = 'S3FileIO'" in once
    assert "streaming" not in once
    assert "'starting-strategy' = 'TABLE_SCAN_THEN_INCREMENTAL'" in DDL.create(table, "earliest", use="stream")
    assert "'starting-strategy' = 'INCREMENTAL_FROM_LATEST_SNAPSHOT'" in DDL.create(table, "latest", use="stream")
    assert "'start-snapshot-timestamp' = " in DDL.create(table, "1h", use="stream")
    table.key_columns = ["id"]
    assert "streaming" not in DDL.create(table, use="stream"), "Flink cannot follow rows that are replaced"
