"""Load the Python that users write: functions for SQL, and whole jobs. Each is a file of its own."""

import contextlib
import importlib
import io
import sys
import traceback
from itertools import islice
from pathlib import Path
from types import ModuleType
from typing import Any

JOB = "user_job"
_FUNCTION = "user_function_"
MOST_ROWS = 100
MOST_PRINTED = 10_000


class Wrong(Exception):
    """A mistake in the user's code that we found ourselves."""


def write(name: str, code: str) -> Path:
    """The workers get these files too, so a function is found there by the same name."""
    path = Path.cwd() / f"{name}.py"
    path.write_text(code)
    return path


def load(name: str, code: str) -> ModuleType:
    write(name, code)
    if str(Path.cwd()) not in sys.path:
        sys.path.insert(0, str(Path.cwd()))
    importlib.invalidate_caches()
    return importlib.import_module(name)


def file_of(function: str) -> str:
    return _FUNCTION + function


def load_function(name: str, code: str) -> Any:
    """The object with this name, made with @udf, @udtf, @udaf or @udtaf."""
    from pyflink.table.udf import UserDefinedFunctionWrapper

    found = getattr(load(file_of(name), code), name, None)
    if found is None:
        raise Wrong(f"The code has no function {name}")
    if not isinstance(found, UserDefinedFunctionWrapper):
        raise Wrong(f"Write @udf(result_type=...) above the function {name}")
    return found


def try_function(asked: dict) -> dict:
    """Call a function with some rows, without Flink."""
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        wrapper = load_function(asked["name"], asked["code"])
        call = getattr(wrapper._func, "eval", wrapper._func)
        if hasattr(wrapper._func, "accumulate"):
            raise Wrong("A function that sums up many rows cannot be tried here. Use it in a job")
        if getattr(wrapper, "_func_type", "general") == "pandas":
            raise Wrong("A pandas function cannot be tried here. Use it in a job")
        rows = [_result(call(*row)) for row in asked["rows"]]
    return {"rows": rows, "printed": printed.getvalue()[:MOST_PRINTED]}


def _result(value: Any) -> Any:
    """A table function gives its rows one by one."""
    if hasattr(value, "__next__"):
        return list(islice(value, MOST_ROWS))
    return value


def problem_of(error: BaseException) -> dict:
    """What went wrong. With the line, if it is in the code of the user."""
    if isinstance(error, SyntaxError) and error.filename:
        return {"message": f"{type(error).__name__}: {error.msg}", **_place(error.filename, error.lineno)}
    mine = [frame for frame in traceback.extract_tb(error.__traceback__) if _is_users(frame.filename)]
    place = _place(mine[-1].filename, mine[-1].lineno) if mine else {}
    if java := _java_trace(error):
        return {"trace": java, **place}
    return {"message": str(error) if isinstance(error, Wrong) else f"{type(error).__name__}: {error}", **place}


def _place(filename: str, line: int | None) -> dict:
    if not _is_users(filename):
        return {}
    name = Path(filename).stem
    return {"line": line, "function": None if name == JOB else name.removeprefix(_FUNCTION)}


def _is_users(filename: str) -> bool:
    return Path(filename).stem.startswith((JOB, _FUNCTION)) and Path(filename).parent == Path.cwd()


def _java_trace(error: BaseException) -> str:
    """What Flink says. PyFlink puts it into the text of some errors, and into a field of others."""
    if java := getattr(error, "java_exception", None):
        from pyflink.java_gateway import get_gateway

        return get_gateway().jvm.org.apache.flink.util.ExceptionUtils.stringifyException(java)
    return str(error) if "\n\tat " in str(error) else ""
