"""Run one construction agent in a container and collect the files it produced.

This is the single place the authoring stages touch mini-SWE-agent. Each stage supplies a
task string and the files it expects back; the wrapper owns the container lifecycle, the
bash protocol boilerplate, and the trajectory/cost record (same shape as judge.py).
"""

import json
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from minisweagent.agents.default import DefaultAgent
from minisweagent.environments import get_environment
from minisweagent.models import get_model

from taskgen import docker_run
from taskgen.live import LiveMixin

# The solver's observation template, verbatim: it bounds command output and nothing else, so a
# prompt is never cut.
OBSERVATION_TEMPLATE = """\
{% if output.exception_info -%}
<exception>{{output.exception_info}}</exception>
{% endif -%}
<returncode>{{output.returncode}}</returncode>
{% if output.output | length < 10000 -%}
<output>
{{ output.output -}}
</output>
{%- else -%}
<warning>
The output of your last command was too long.
Please try a different command that produces less output.
If you're looking at a file you can try use head, tail or sed to view a smaller number of lines selectively.
If you're using grep or find and it produced too much output, you can use a more selective search pattern.
If you really need to see something from the full command's output, you can redirect output to a file and then search in that file.
</warning>
{%- set elided_chars = output.output | length - 10000 -%}
<output_head>
{{ output.output[:5000] }}
</output_head>
<elided_chars>
{{ elided_chars }} characters elided
</elided_chars>
<output_tail>
{{ output.output[-5000:] }}
</output_tail>
{%- endif -%}
"""


class _LiveAgent(LiveMixin, DefaultAgent):
    """Narrates its turns."""


# The command protocol every construction agent follows. The task-specific instructions
# are injected as {{task}}; the submit sentinel is what DockerEnvironment watches for.
INSTANCE_TEMPLATE = """\
{{task}}

## How you work

You operate a Linux shell one command at a time:
1. You write reasoning, then issue exactly one bash command in a tool call.
2. The system runs it and shows you the output.
3. You issue the next command.

Rules:
- Every response must contain exactly one bash command.
- Directory and environment changes do not persist between commands; chain them with
  `cd /path && ...` or write to files.
- Write files with heredocs: `cat <<'EOF' > path` ... `EOF`.
- When you have produced every required output file, and only then, submit by running
  this on its own with no other command:
  `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`
  After that you cannot continue.

<system_information>
{{system}} {{release}} {{version}} {{machine}}
</system_information>
"""

SYSTEM_PROMPT = "You are a precise software engineer preparing a reverse-engineering benchmark task."
# Where a source checkout is mounted for the agent. Prompts name this path literally.
SOURCE_DEST = "/src"
STEP_LIMIT = 500
TEMPERATURE = 0.0
WALL_TIME_LIMIT_SECONDS = 7200
# Per-command timeout. A construction agent compiles the target inside its own loop, so this
# has to outlast a full build: on timeout mini-swe kills the `docker exec` client but not the
# process inside, orphaning the build and handing the agent returncode -1 with no output.
COMMAND_TIMEOUT_SECONDS = 1800


@dataclass
class AgentRun:
    stage: str
    exit_status: str
    cost: float
    n_calls: int
    files: dict[str, str]  # requested container path -> contents ("" if absent)
    model: str
    run_at: str
    trajectory_path: Path

    def require(self, *paths: str) -> None:
        absent = [p for p in paths if not self.files.get(p)]
        if absent:
            raise RuntimeError(f"{self.stage}: agent did not produce {absent} (exit_status={self.exit_status})")

    def record(self) -> dict:
        return {
            "stage": self.stage,
            "model": self.model,
            "run_at": self.run_at,
            "exit_status": self.exit_status,
            "cost": round(self.cost, 4),
            "n_calls": self.n_calls,
            "produced": sorted(k for k, v in self.files.items() if v),
            "trajectory": str(self.trajectory_path),
        }


def _docker_cp_out(container_id: str, container_path: str) -> str:
    """Contents of a container file, or "" if it does not exist."""
    with tempfile.NamedTemporaryFile(suffix=Path(container_path).suffix or ".out") as tmp:
        cp = subprocess.run(
            ["docker", "cp", f"{container_id}:{container_path}", tmp.name], capture_output=True, text=True, timeout=120
        )
        if cp.returncode != 0:
            return ""
        return Path(tmp.name).read_text(errors="replace")


def run_agent(
    *,
    stage: str,
    image: str,
    platform: str,
    task: str,
    want_files: list[str],
    model_name: str,
    trajectory_path: Path,
    source_dir: Path | None = None,
    extra_inputs: list[tuple[Path, str]] | None = None,
    setup_commands: list[str] | None = None,
    workdir: str = "/work",
    network: str = "bridge",
    cost_limit: float = 3.0,
) -> AgentRun:
    """Run a construction agent and return the files it produced under the container.

    `want_files` are container paths (absolute, or relative to `workdir`). Missing files
    come back as "" so a stage can decide whether that is fatal.
    """
    env = get_environment(
        {
            "image": image,
            "cwd": workdir,
            "run_args": ["--rm", "--init", "--platform", platform, "--network", network],
            "container_timeout": f"{WALL_TIME_LIMIT_SECONDS + 600}s",
            "timeout": COMMAND_TIMEOUT_SECONDS,
        },
        default_type="docker",
    )
    trajectory_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        container_id = env.container_id
        env.execute({"command": f"mkdir -p {workdir}"})
        if source_dir is not None:
            docker_run.copy_into(container_id, source_dir, SOURCE_DEST)
        for host, dest in extra_inputs or []:
            docker_run.copy_into(container_id, host, dest)
        for cmd in setup_commands or []:
            result = env.execute({"command": cmd}, timeout=1800)
            # Not fatal, but the agent then works without whatever the command was meant to give it.
            if result.get("returncode"):
                tail = result.get("output", "")[-1000:]
                print(f"  setup failed (exit {result['returncode']}): {cmd}\n{tail}", flush=True)

        model = get_model(
            config={
                "model_name": model_name,
                # Newer Anthropic models accept only the default temperature; drop it there rather than 400.
                "model_kwargs": {"temperature": TEMPERATURE, "drop_params": True},
                "observation_template": OBSERVATION_TEMPLATE,
            }
        )
        agent = _LiveAgent(
            model,
            env,
            system_template=SYSTEM_PROMPT,
            instance_template=INSTANCE_TEMPLATE,
            step_limit=STEP_LIMIT,
            cost_limit=cost_limit,
            wall_time_limit_seconds=WALL_TIME_LIMIT_SECONDS,
            output_path=trajectory_path,
        )
        agent.live_prefix = stage
        info = agent.run(task=task)

        files = {p: _docker_cp_out(container_id, p if p.startswith("/") else f"{workdir}/{p}") for p in want_files}
        return AgentRun(
            stage=stage,
            exit_status=info.get("exit_status", ""),
            cost=agent.cost,
            n_calls=agent.n_calls,
            files=files,
            model=model_name,
            run_at=datetime.now(UTC).isoformat(timespec="seconds"),
            trajectory_path=trajectory_path,
        )
    finally:
        env.cleanup()


def save_record(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2))
