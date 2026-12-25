"""Start, stop and kill the local machines (Compose projects)."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "infrastructure/non-prod/scripts/cluster.sh"


def _run(*command: str) -> str:
    done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, timeout=120)
    if done.returncode:
        raise AssertionError(f"{' '.join(command)} failed:\n{done.stdout}\n{done.stderr}")
    return done.stdout


def start_worker(number: int) -> None:
    _run(str(SCRIPT), "worker-up", str(number))


def stop_worker(number: int) -> None:
    _run(str(SCRIPT), "worker-down", str(number))


def kill_worker(name: str) -> None:
    """Like pulling the plug: every container at once, with no time to say goodbye."""
    ids = _run("docker", "ps", "-q", "--filter", f"label=com.docker.compose.project=flink-{name}").split()
    assert ids, f"{name} is not running"
    _run("docker", "kill", *ids)


def kill_and_restart(container: str) -> None:
    _run("docker", "kill", container)
    _run("docker", "start", container)
