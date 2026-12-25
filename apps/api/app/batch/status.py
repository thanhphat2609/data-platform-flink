"""How a run, and each of its tasks, is doing."""

QUEUED = "queued"  # a run: the one before it is not over yet
WAITING = "waiting"  # a task: for the tasks before it, for free slots, or to try again
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"
SKIPPED = "skipped"  # a task before it failed
CANCELLED = "cancelled"

OVER = {SUCCEEDED, FAILED, SKIPPED, CANCELLED}
