"""The options that Flink needs to read and write a table of a database."""

from ..db.models import Connection


def options(connection: Connection, table: str, password: str) -> dict[str, str]:
    return {
        "connector": "jdbc",
        "url": _url(connection, connection.database),
        "table-name": table,
        "username": connection.username,
        "password": password,
        "scan.fetch-size": "1000",  # without it, the whole table is loaded into memory at once
    }


def catalog_options(connection: Connection, view: str, password: str) -> dict[str, str]:
    """For the views that every database has about its own tables."""
    if connection.kind == "mysql":  # a database of its own there
        return {**options(connection, view, password), "url": _url(connection, "information_schema")}
    return options(connection, f"INFORMATION_SCHEMA.{view}", password)


def _url(connection: Connection, database: str) -> str:
    """The password always travels encrypted. "trust" takes any certificate, "verify" checks it."""
    verify, address = connection.tls == "verify", f"{connection.host}:{connection.port}"
    if connection.kind == "mysql":
        mode = "VERIFY_IDENTITY" if verify else "REQUIRED"
        return f"jdbc:mysql://{address}/{database}?sslMode={mode}&useCursorFetch=true&rewriteBatchedStatements=true"
    trust = "false" if verify else "true"
    return f"jdbc:sqlserver://{address};databaseName={database};encrypt=true;trustServerCertificate={trust}"
