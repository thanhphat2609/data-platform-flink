"""One piece of work with PyFlink: launch.py <question.json> <answer.json>

The question says what to do ("action"), and has the code. The answer has the result, or a "problem".
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path

import flink
import lake
import user_code

ACTIONS: dict[str, Callable[[dict], dict]] = {
    "try": user_code.try_function,
    "function": flink.check_function,
    "plan": flink.plan,
    "check": flink.check,
    "submit": flink.submit,
    "maintain": lake.maintain,
}


def main(question: Path, answer: Path) -> None:
    asked = json.loads(question.read_text())
    try:
        result = ACTIONS[asked["action"]](asked)
    except BaseException as error:  # also SystemExit: user code may call exit()
        result = {"problem": user_code.problem_of(error)}
    answer.write_text(json.dumps(result, default=str))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
