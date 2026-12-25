import json

from app.tables.infer import columns_of


def types(*messages: dict) -> dict[str, str]:
    return {column["name"]: column["type"] for column in columns_of([json.dumps(m).encode() for m in messages])}


def test_types_of_simple_fields() -> None:
    assert types(
        {"id": 1, "price": 2, "city": "hanoi", "ok": True, "day": "2026-01-31", "at": "2026-01-31T10:00:00Z"}
    ) == {
        "id": "BIGINT",
        "price": "BIGINT",
        "city": "STRING",
        "ok": "BOOLEAN",
        "day": "DATE",
        "at": "TIMESTAMP_LTZ(3)",
    }


def test_a_type_fits_every_message() -> None:
    assert types({"a": 1, "b": 1, "c": None}, {"a": 1.5, "b": "x", "d": 1}) == {
        "a": "DOUBLE",
        "b": "STRING",
        "c": "STRING",
        "d": "BIGINT",
    }


def test_nested_fields() -> None:
    assert types({"tags": ["a"], "who": {"id": 1, "emails": ["x"]}}) == {
        "tags": "ARRAY<STRING>",
        "who": "ROW<`id` BIGINT, `emails` ARRAY<STRING>>",
    }


def test_what_is_not_json_is_skipped() -> None:
    assert columns_of([b"hello", b"[1]", b"\xff", b'{"a": 1}']) == [{"name": "a", "type": "BIGINT"}]
