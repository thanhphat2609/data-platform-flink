"""No dead styles: every class and every token in the CSS is used, and only tokens.css names a color.

Run from the repository root: python3 scripts/check_styles.py
"""

import re
import sys
from pathlib import Path

SOURCE = Path("apps/web/src")
CLASS = re.compile(r"\.([a-zA-Z][\w-]*)")
TOKEN = re.compile(r"^\s*(--[\w-]+):", re.M)
COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")
COMMENT = re.compile(r"/\*.*?\*/", re.S)


def is_used(name: str, code: str) -> bool:
    """Literally, or built from its first part, such as `badge--${color}`."""
    first = name.split("--")[0]
    return bool(re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", code)) or f"{first}--${{" in code


def main() -> int:
    code = "\n".join(path.read_text(encoding="utf-8") for path in SOURCE.rglob("*.ts*"))
    styles = {path: COMMENT.sub("", path.read_text(encoding="utf-8")) for path in SOURCE.rglob("*.css")}
    everything = code + "\n".join(styles.values())
    problems = []
    for path, css in sorted(styles.items()):
        selectors = "\n".join(re.findall(r"([^{};]+)\{", css))
        problems += [
            f"{path}: .{name} is not used" for name in sorted(set(CLASS.findall(selectors))) if not is_used(name, code)
        ]
        problems += [
            f"{path}: {name} is not used" for name in sorted(set(TOKEN.findall(css))) if f"var({name}" not in everything
        ]
        if path.name != "tokens.css" and COLOR.search(css):
            problems.append(f"{path}: names a color; use a token")
    print("\n".join(problems) or "Styles OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
