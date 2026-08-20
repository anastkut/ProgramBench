import subprocess
import tempfile
from pathlib import Path

from programbench.container import ContainerEnvironment

from taskgen.config import EVAL_DOCKER_CPUS, TaskConfig

RUN_TESTS = "chmod +x ./eval/run.sh && ./eval/run.sh"
TIMEOUT_SECONDS = 2400


def run_branch_against_gold(cfg: TaskConfig, branch_tar: Path) -> tuple[str, int]:
    """Run a packaged test branch in a fresh cleanroom container, against the gold
    executable already at /workspace/executable. Returns (results_xml, run.sh exit code).

    This is the reference run: it defines the JUnit test names and is the correctness
    gate every active test must pass.
    """
    env = ContainerEnvironment(
        image=cfg.image_ref,
        cwd="/workspace",
        timeout=TIMEOUT_SECONDS,
        cpus=EVAL_DOCKER_CPUS,
        run_args=["--platform", cfg.platform, "--network", "none", "--init"],
    )
    try:
        env.execute("rm -rf /workspace/eval", timeout=60)
        env.copy_in_tar(branch_tar, "/workspace/")
        result = env.execute(RUN_TESTS, timeout=TIMEOUT_SECONDS)
        with tempfile.NamedTemporaryFile(suffix=".xml") as tmp:
            cp = subprocess.run(
                ["docker", "cp", f"{env.container_id}:/workspace/eval/results.xml", tmp.name],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if cp.returncode != 0:
                raise RuntimeError(
                    f"{cfg.task_id}: eval/run.sh produced no results.xml "
                    f"(exit {result['returncode']}): {result['output'][-2000:]}"
                )
            return Path(tmp.name).read_text(), result["returncode"]
    finally:
        env.cleanup()
