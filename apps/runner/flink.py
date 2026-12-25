"""Plan, check and start a job that uses Python."""

import os
from typing import Any

import user_code
from pyflink.datastream import StreamExecutionEnvironment
from pyflink.java_gateway import get_gateway
from pyflink.table import ExplainDetail, StreamTableEnvironment, Table
from pyflink.util.java_utils import to_jarray

# The JobManager of the Python cluster. Only "submit" talks to it.
HOST, _, PORT = os.environ.get("RUNNER_JOBMANAGER", "127.0.0.1:8085").rpartition(":")
NOWHERE = "nowhere.invalid"
RESULTS = "JobResults"  # no table can have this name: they have small letters only


def check_function(asked: dict) -> dict:
    """Does Flink take this function, with its types?"""
    t_env = environment({}, start=False)
    name = asked["name"]
    if name in t_env.list_functions():
        raise user_code.Wrong(f"Flink has a function {name} already. Take another name")
    function = user_code.load_function(name, asked["code"])
    _check_types(function)
    t_env.create_temporary_system_function(name, function)
    return {}


def _check_types(function: Any) -> None:
    """Flink reads a type that is written as a text only when a job starts. That is too late to find a mistake."""
    parser = get_gateway().jvm.org.apache.flink.table.types.logical.utils.LogicalTypeParser
    loader = get_gateway().jvm.Thread.currentThread().getContextClassLoader()
    for given in ("_input_types", "_result_type", "_result_types", "_accumulator_type"):
        types = getattr(function, given, None)
        for one in types if isinstance(types, list | tuple) else [types]:
            if isinstance(one, str):
                _must_be_known(parser.parse(one, loader))


def _must_be_known(logical_type: Any) -> None:
    """A word that Flink does not know could be the name of a type in a catalog. There are none."""
    if logical_type.getClass().getSimpleName() == "UnresolvedUserDefinedType":
        raise user_code.Wrong(f"There is no type {logical_type.asSummaryString()}")
    for part in logical_type.getChildren():
        _must_be_known(part)


def plan(asked: dict) -> dict:
    """The columns of the result, and Flink's plan, which says whether rows change later."""
    table = _result(_ready(asked, start=False), asked)
    schema = table._j_table.getResolvedSchema()
    columns = [
        {"name": column.getName(), "type": column.getDataType().getLogicalType().asSummaryString()}
        for column in schema.getColumns()
    ]
    return {"columns": columns, "plan": table.explain(ExplainDetail.CHANGELOG_MODE)}


def check(asked: dict) -> dict:
    """Does it run, and do its columns fit the table it writes to?"""
    t_env = _ready(asked, start=False)
    t_env.explain_sql(_insert(t_env, asked))
    return {}


def submit(asked: dict) -> dict:
    t_env = _ready(asked, start=True)
    return {"job_id": str(t_env.execute_sql(_insert(t_env, asked)).get_job_client().get_job_id())}


def _insert(t_env: StreamTableEnvironment, asked: dict) -> str:
    """Into the columns that the table had when the job was saved, if they are known."""
    t_env.create_temporary_view(RESULTS, _result(t_env, asked))
    columns = f" ({', '.join(f'`{name}`' for name in asked['output_columns'])})" if asked["output_columns"] else ""
    where = f"INTO `{asked['output']}`"
    if asked["replace"]:  # as in the API: jobs/engines.py
        where = f"OVERWRITE `{asked['output']}` /*+ OPTIONS('upsert-enabled'='false') */"
    return f"INSERT {where}{columns} SELECT * FROM {RESULTS}"


def environment(settings: dict[str, str], start: bool) -> StreamTableEnvironment:
    """Without `start` there is no cluster behind it, so user code cannot start anything while it is only checked."""
    java = get_gateway().jvm
    configuration = java.org.apache.flink.configuration.GlobalConfiguration.loadConfiguration()
    for name, value in settings.items():
        configuration.setString(name, value)
    host, port = (HOST, int(PORT)) if start else (NOWHERE, 1)
    remote = java.org.apache.flink.streaming.api.environment.RemoteStreamEnvironment(
        host, port, configuration, to_jarray(java.String, [])
    )
    return StreamTableEnvironment.create(StreamExecutionEnvironment(remote))


def _ready(asked: dict, start: bool) -> StreamTableEnvironment:
    """With the tables and the functions."""
    t_env = environment(asked["settings"], start)
    for table in asked["tables"]:
        t_env.execute_sql(table)
    for name, code in asked["functions"].items():
        t_env.create_temporary_system_function(name, user_code.load_function(name, code))
        t_env.add_python_file(str(user_code.write(user_code.file_of(name), code)))
    return t_env


def _result(t_env: StreamTableEnvironment, asked: dict) -> Table:
    if not asked["python"]:
        return t_env.sql_query(asked["sql"])
    module: Any = user_code.load(user_code.JOB, asked["python"])
    t_env.add_python_file(str(user_code.write(user_code.JOB, asked["python"])))
    if not callable(getattr(module, "job", None)):
        raise user_code.Wrong("Write a function job(t_env) that returns a table")
    try:
        table = module.job(t_env)
    except Exception as error:
        if NOWHERE in str(error):
            raise user_code.Wrong("Only return a table in job(t_env). The platform starts the job itself") from error
        raise
    if not isinstance(table, Table):
        raise user_code.Wrong("The function job(t_env) must return a table")
    return table
