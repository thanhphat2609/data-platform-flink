"""How a deployment is doing."""

STARTING = "starting"  # Flink is starting it, and it is not healthy yet
RUNNING = "running"
RESTARTING = "restarting"  # it failed, and Flink tries again by itself
STOPPING = "stopping"  # its state is being saved
STOPPED = "stopped"  # by a person, or because another version took its place
FINISHED = "finished"  # its source has an end
FAILED = "failed"  # Flink gave up

ACTIVE = {STARTING, RUNNING, RESTARTING, STOPPING}
