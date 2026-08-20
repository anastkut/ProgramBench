"""The solver's Docker environment, guarded against losing its container mid-run.

`docker exec` into a container that is gone returns a plain non-zero result, so the agent reads
it as a failed command and keeps paying for model calls it can no longer act on. This ends the
run instead, and `is_unfinished` then declines to score it.
"""

from typing import Any

from minisweagent.environments.docker import DockerEnvironment

# What the daemon says when the container behind `container_id` is missing or stopped.
GONE = ("No such container", "is not running", "No such exec instance")


class ContainerGone(RuntimeError):
    """The solver's container vanished. Every later step would be billed against nothing."""


class GuardedDockerEnvironment(DockerEnvironment):
    def execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict[str, Any]:
        result = super().execute(action, cwd, timeout=timeout)
        blame = f"{result.get('output', '')}{result.get('exception_info', '')}"
        if result.get("returncode") != 0 and any(m in blame for m in GONE):
            raise ContainerGone(f"container {self.container_id[:12]} is gone: {blame.strip()[:200]}")
        return result
