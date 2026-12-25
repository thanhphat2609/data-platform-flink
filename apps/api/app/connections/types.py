"""From the column types of a database to Flink's."""

import re

_PLAIN = {
    "smallint": "SMALLINT",
    "int": "INT",
    "bigint": "BIGINT",
    "date": "DATE",
    "time": "TIME(0)",
}
_MYSQL = {
    **_PLAIN,
    "tinyint": "TINYINT",
    "mediumint": "INT",
    "float": "FLOAT",
    "double": "DOUBLE",
    **dict.fromkeys(("char", "varchar", "tinytext", "text", "mediumtext", "longtext", "json", "enum", "set"), "STRING"),
    **dict.fromkeys(("binary", "varbinary", "tinyblob", "blob", "mediumblob", "longblob"), "BYTES"),
}
_UNSIGNED = {
    "tinyint": "SMALLINT",
    "smallint": "INT",
    "mediumint": "INT",
    "int": "BIGINT",
    "bigint": "DECIMAL(20, 0)",
}
_SQLSERVER = {
    **_PLAIN,
    "bit": "BOOLEAN",
    "tinyint": "SMALLINT",
    "real": "FLOAT",
    "float": "DOUBLE",
    "money": "DECIMAL(19, 4)",
    "smallmoney": "DECIMAL(10, 4)",
    "datetime": "TIMESTAMP(3)",
    "smalldatetime": "TIMESTAMP(0)",
    **dict.fromkeys(("char", "varchar", "text", "nchar", "nvarchar", "ntext", "uniqueidentifier"), "STRING"),
    **dict.fromkeys(("binary", "varbinary", "image"), "BYTES"),
}
_WRITTEN = re.compile(r"(\w+)(?:\((\d+)(?:,(\d+))?\))?")
_MOST_DIGITS = 38


def mysql_type(written: str) -> str | None:
    """From what MySQL calls COLUMN_TYPE, such as "decimal(10,2) unsigned". None: Flink cannot read it."""
    found = _WRITTEN.match(written.lower())
    if not found:
        return None
    name, size, scale = found.groups()
    if written.lower() == "tinyint(1)":
        return "BOOLEAN"
    if name == "decimal":
        return _decimal(int(size or 10), int(scale or 0))
    if name in ("datetime", "timestamp"):
        return f"TIMESTAMP({size or 0})"
    if "unsigned" in written.lower() and name in _UNSIGNED:
        return _UNSIGNED[name]
    return _MYSQL.get(name)


def sqlserver_type(name: str, digits: int | None, scale: int | None, fraction: int | None) -> str | None:
    if name in ("decimal", "numeric"):
        return _decimal(digits or 18, scale or 0)
    if name == "datetime2":
        return f"TIMESTAMP({7 if fraction is None else fraction})"
    return _SQLSERVER.get(name)


def _decimal(digits: int, scale: int) -> str | None:
    return f"DECIMAL({digits}, {scale})" if digits <= _MOST_DIGITS else None
