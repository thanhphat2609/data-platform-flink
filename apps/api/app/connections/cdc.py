"""The options that Flink needs to follow a table of a database: first all its rows, then every change."""

import re

from ..db.models import Connection


def options(connection: Connection, table: str, password: str) -> dict[str, str]:
    """The connector takes a pattern for the table, so a $ in its name must not mean "the end"."""
    verify = connection.tls == "verify"
    if connection.kind == "mysql":
        kind = {
            "connector": "mysql-cdc",
            "server-time-zone": "UTC",
            "jdbc.properties.sslMode": "VERIFY_IDENTITY" if verify else "REQUIRED",
            "debezium.database.ssl.mode": "verify_identity" if verify else "required",
        }
    else:
        kind = {
            "connector": "sqlserver-cdc",
            "server-time-zone": "UTC",
            "debezium.database.encrypt": "true",
            "debezium.database.trustServerCertificate": "false" if verify else "true",
        }
    return {
        **kind,
        "hostname": connection.host,
        "port": str(connection.port),
        "username": connection.username,
        "password": password,
        "database-name": connection.database,
        "table-name": re.sub(r"([$.])", r"\\\1", table) if connection.kind == "mysql" else table,
    }
