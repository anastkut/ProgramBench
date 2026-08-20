"""Stage 2 — the build agent.

An agent in the toolchain container works out how to build the target binary and writes
`taskgen-build.sh` (+ a coverage variant). The recipe is then re-validated in a *fresh*
container from clean source: the agent's own container is mutated, so only a clean re-run
proves the recipe reproduces the binary. Up to two repair rounds feed the failure back.
"""

import json
import tempfile
from pathlib import Path

from taskgen import docker_run
from taskgen.authoring.agent import run_agent, save_record
from taskgen.authoring.images import ensure_toolchain_image
from taskgen.config import PROMPTS_DIR, TaskConfig

BUILD_SH = "/src/taskgen-build.sh"
COVERAGE_SH = "/src/taskgen-build-coverage.sh"
REPORT_SH = "/src/taskgen-coverage.sh"
MAX_REPAIRS = 2


def _prompt(cfg: TaskConfig, feedback: str = "") -> str:
    base = (PROMPTS_DIR / "build-recipe.md").read_text().format(binary=cfg.builder_output, repository=cfg.repository)
    if feedback:
        base += (
            "\n\n## A previous attempt failed\n\nYour last `taskgen-build.sh` failed to reproduce the "
            f"binary in a fresh checkout. Fix it. The failure was:\n\n```\n{feedback[-3000:]}\n```\n"
        )
    return base


# A path no later stage uses, so a recipe that hardcodes its own location fails in the repair loop.
VALIDATION_DIR = "/verify-build"


def _validate(cfg: TaskConfig, build_sh: str) -> tuple[bool, str]:
    """Run the recipe in a fresh container from clean source, at a path it has never seen.
    The binary must appear and be runnable — any exit code, since a program may take only files."""
    src = cfg.checkout
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "taskgen-build.sh"
        script.write_text(build_sh)
        result = docker_run.exec_with_inputs(
            ensure_toolchain_image(cfg.platform),
            f"cd {VALIDATION_DIR} && chmod +x taskgen-build.sh && ./taskgen-build.sh "
            "&& test -x taskgen-out/executable "
            # Any exit code passes; 126/127 is the OS refusing to run it.
            "&& { timeout 10 ./taskgen-out/executable </dev/null >/dev/null 2>&1; test $? -lt 126; }",
            platform=cfg.platform,
            inputs=[(src, VALIDATION_DIR), (script, f"{VALIDATION_DIR}/taskgen-build.sh")],
            timeout=1800,
        )
    return result.returncode == 0, (result.stdout + result.stderr)[-4000:]


def build_recipe(cfg: TaskConfig) -> dict:
    if not (cfg.checkout / ".git").exists():
        raise RuntimeError(f"{cfg.task_id}: run acquire before build_recipe")
    ensure_toolchain_image(cfg.platform)
    out = cfg.repo_dir / "build"
    out.mkdir(parents=True, exist_ok=True)
    # Attempt-numbered, so a run that repairs less than the last one leaves the extras behind.
    for stale in out.glob("agent-*.traj.json"):
        stale.unlink()
    records: list[dict] = []
    feedback = ""
    for attempt in range(MAX_REPAIRS + 1):
        run = run_agent(
            stage=f"build_recipe#{attempt + 1}",
            image=ensure_toolchain_image(cfg.platform),
            platform=cfg.platform,
            task=_prompt(cfg, feedback),
            want_files=[BUILD_SH, COVERAGE_SH, REPORT_SH],
            model_name=cfg.authoring.model,
            trajectory_path=out / f"agent-{attempt + 1}.traj.json",
            source_dir=cfg.checkout,
            workdir="/src",
            network="bridge",  # construction may install build deps
            cost_limit=cfg.authoring.cost_limit_per_stage,
        )
        records.append(run.record())
        run.require(BUILD_SH)
        ok, log = _validate(cfg, run.files[BUILD_SH])
        records[-1]["validated"] = ok
        if ok:
            (out / "build.sh").write_text(run.files[BUILD_SH])
            (out / "build-coverage.sh").write_text(run.files.get(COVERAGE_SH) or "")
            (out / "taskgen-coverage.sh").write_text(run.files.get(REPORT_SH) or "")
            manifest = {
                "task_id": cfg.task_id,
                "attempts": attempt + 1,
                "has_coverage_recipe": bool(run.files.get(COVERAGE_SH)),
                "cost": round(sum(r["cost"] for r in records), 4),
            }
            (out / "build.json").write_text(json.dumps(manifest, indent=2))
            save_record(records, out / "records.json")
            return manifest
        feedback = log
    save_record(records, out / "records.json")
    raise RuntimeError(
        f"{cfg.task_id}: build recipe did not reproduce the binary after {MAX_REPAIRS + 1} attempts.\n{feedback}"
    )
