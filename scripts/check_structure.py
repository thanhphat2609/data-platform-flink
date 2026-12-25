"""Keep files small, lines short, and every file listed in the codemap.

Run from the repository root: python3 scripts/check_structure.py
The limits are in CLAUDE.md. Split a file that grows past its limit, by what its parts do; do not raise the limit.
"""

import subprocess
import sys
from pathlib import Path

MAX_LINE = 120
MAX_LINES = {"test": 400, "app": 300}
CODE = {".py", ".sh", ".yml", ".yaml", ".sql", ".ts", ".tsx", ".css"}
CODEMAP = Path("docs/architecture/codemap.md")
IN_CODEMAP = ("apps/", "infrastructure/", "scripts/", "tests/")


def files() -> list[str]:
    """Files in git, and new ones that are not ignored."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(command, capture_output=True, text=True, check=True).stdout.splitlines()
    return [name for name in listed if Path(name).exists()]


def is_code(name: str) -> bool:
    return Path(name).suffix in CODE or Path(name).name == "Dockerfile"


def size_problems(name: str) -> list[str]:
    lines = Path(name).read_text(encoding="utf-8").splitlines()
    limit = MAX_LINES["test" if name.startswith("tests/") or "/tests/" in name else "app"]
    problems = [
        f"{name}:{number}: {len(line)} characters (max {MAX_LINE})"
        for number, line in enumerate(lines, start=1)
        if len(line) > MAX_LINE
    ]
    if len(lines) > limit:
        problems.append(f"{name}: {len(lines)} lines (max {limit}): split it")
    return problems


def codemap_problems(names: list[str]) -> list[str]:
    codemap = CODEMAP.read_text(encoding="utf-8")
    wanted = [n for n in names if n.startswith(IN_CODEMAP) and Path(n).name != "__init__.py"]
    return [f"{name}: add a line for it in {CODEMAP}" for name in wanted if f"`{name}`" not in codemap]


def main() -> int:
    names = files()
    problems = [problem for name in names if is_code(name) for problem in size_problems(name)]
    problems += codemap_problems(names)
    print("\n".join(problems) or "Structure OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
