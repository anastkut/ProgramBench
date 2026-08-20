"""Line coverage for the test-creator loop (paper §A.3.1).

The measurement is the task's own `taskgen-coverage.sh`, so nothing here knows about gcov or
covdata and no language requirement is added beyond "produces a standalone executable".
"""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from taskgen import docker_run
from taskgen.authoring.images import WORKSPACE_EXECUTABLE, ensure_prepared_image
from taskgen.config import TaskConfig
from taskgen.package_tests import stage_branch

COV_BINARY = "/work/taskgen-out/executable-cov"
COVERAGE_SCRIPT = "taskgen-coverage.sh"
# Where instrumented binaries are told to drop their counters. Each toolchain reads its own
# variable and ignores the others; the files are staged beside the script, which globs its own dir.
COLLECT_DIR = "/cov"
COLLECT_ENV = f"GOCOVERDIR={COLLECT_DIR} LLVM_PROFILE_FILE={COLLECT_DIR}/%p-%m.profraw"
# Printed in place of the JSON summary when the task has no coverage recipe at all.
NO_SCRIPT = "TASKGEN_NO_COVERAGE_SCRIPT"


class CoverageBroken(RuntimeError):
    """The task ships a coverage recipe that measured nothing; the loop would run blind."""


@dataclass
class CoverageReport:
    available: bool
    percent: float
    # (region, uncovered line count), most-uncovered first. A region is finer than a file
    # (`path:start-end`), so the loop can hand different agents different parts of one file.
    uncovered_files: list[tuple[str, int]]

    def hint(self, shard: int = 0, shards: int = 1, limit: int = 12) -> str:
        """The uncovered regions this shard owns, dealt round-robin so shards never overlap."""
        if not self.available:
            return "coverage unavailable"
        mine = self.uncovered_files[shard::shards]
        if not mine:
            return f"{self.percent:.1f}% line coverage overall. No uncovered regions are assigned to you."
        top = "\n".join(f"  {region}: {n} lines uncovered" for region, n in mine[:limit])
        return (
            f"{self.percent:.1f}% line coverage overall. These uncovered regions are assigned to you — "
            f"no other agent is targeting them, so read them and add cases that drive them:\n{top}"
        )


def _run(cfg: TaskConfig, collect_env: str, after: str) -> tuple[str, str]:
    """(suite output, summary output), driven through the shipped `eval/run.sh`.

    Using the evaluator's own entry point means the lines counted are the lines a graded run
    reaches; a plain `pytest` call would differ in rootdir, import mode and timeout.
    """
    # The instrumented binary is installed over the workspace path before the suite runs, so the
    # tests see exactly the `argv[0]` they were authored against and the evaluator uses.
    with tempfile.TemporaryDirectory() as tmp:
        staged = stage_branch(cfg, Path(tmp))
        result = docker_run.exec_with_inputs(
            ensure_prepared_image(cfg),
            f"test -x {COV_BINARY} && "
            f"install -D -m 755 {COV_BINARY} {WORKSPACE_EXECUTABLE} && "
            f"mkdir -p {COLLECT_DIR} && export TASKGEN_EXECUTABLE={WORKSPACE_EXECUTABLE} {collect_env} && "
            "(cd /workspace && bash eval/run.sh >/tmp/suite.log 2>&1 || true) && "
            # The suite runs from /workspace, so counters written relative to the binary's cwd
            # land nowhere the script looks. Stage them beside it before it globs.
            f"cp {COLLECT_DIR}/* /work/ 2>/dev/null; "
            f"{after}",
            platform=cfg.platform,
            inputs=[(staged / "eval", "/workspace/eval")],
            timeout=2400,
        )
    return result.stdout, result.stderr


def measure(cfg: TaskConfig) -> CoverageReport:
    """Run the task's own coverage script and read the one JSON line it prints.

    A task whose build agent produced no coverage script reports ``available=False`` and the loop
    falls back to a fixed iteration count. A script that runs and prints nothing is a broken
    recipe and raises.
    """
    out, _ = _run(
        cfg,
        # Exported before the suite runs, for toolchains that collect counters into a
        # directory. Inert for the ones that write beside their own notes files.
        collect_env=COLLECT_ENV,
        after=f"cd /work && if [ -s {COVERAGE_SCRIPT} ]; then bash {COVERAGE_SCRIPT}; else echo {NO_SCRIPT}; fi",
    )
    line = next((ln for ln in reversed(out.splitlines()) if ln.lstrip().startswith("{")), "")
    if not line:
        if NO_SCRIPT in out:
            return CoverageReport(False, 0.0, [])
        raise CoverageBroken(
            f"{COVERAGE_SCRIPT} ran but printed no JSON summary; the loop would run blind. "
            f"Last lines:\n{chr(10).join(out.splitlines()[-15:])}"
        )
    data = json.loads(line)
    # Ranked here rather than trusting the script to have done it: `hint` deals regions
    # round-robin, so an unsorted list gives each shard arbitrary regions, not the worst ones.
    ranked = sorted(((region, n) for region, n in data.get("uncovered") or [] if n), key=lambda kv: -kv[1])
    return CoverageReport(True, float(data["percent"]), ranked)
