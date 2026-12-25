"""Runs the Python of users, away from the API and its database.

Each request gets a process and a folder of its own, a time limit, and a part of this container's memory. The API is
the only one that should call it. See launch.py for what the process does.
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LAUNCH = Path(__file__).with_name("launch.py")
PORT = int(os.environ.get("RUNNER_PORT", "8086"))
SECONDS = int(os.environ.get("RUNNER_SECONDS", "60"))
_places = threading.Semaphore(int(os.environ.get("RUNNER_AT_ONCE", "2")))


def run(request: dict) -> dict:
    """The answer of the process, or why there is none."""
    with _places, tempfile.TemporaryDirectory(prefix="run-") as folder:
        question, answer = Path(folder, "question.json"), Path(folder, "answer.json")
        question.write_text(json.dumps(request))
        printed = Path(folder, "printed.txt")
        with printed.open("w") as out:
            process = subprocess.Popen(
                [sys.executable, str(LAUNCH), str(question), str(answer)],
                cwd=folder,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,  # so that what it starts ends with it
            )
            try:
                process.wait(SECONDS)
            except subprocess.TimeoutExpired:
                return {"problem": {"message": f"The Python code was not done after {SECONDS} seconds"}}
            finally:
                _end(process)
        if not answer.exists():
            print(printed.read_text(errors="replace")[-4000:], file=sys.stderr, flush=True)
            return {"problem": {"message": f"Python ended without an answer (exit code {process.returncode})"}}
        return json.loads(answer.read_text())


def _end(process: subprocess.Popen) -> None:
    """End the process and everything it has started. Java is one of its children."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self._send(200 if self.path == "/health" else 404, {})

    def do_POST(self) -> None:
        if self.path != "/run":
            return self._send(404, {})
        self._send(200, run(json.loads(self.rfile.read(int(self.headers["Content-Length"])))))

    def _send(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        """No line for each request: the health check asks all the time."""


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
