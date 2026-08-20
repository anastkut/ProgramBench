"""Run a solver model against the tasks in this repo.

Drives mini-SWE-agent's ProgramBench runner (`process_instance`) with the paper's prompt config
over instances loaded from `tasks/`. Output layout is the one `programbench eval` reads:
<trial>/<iid>/submission.tar.gz.
"""

import json
import os
from collections.abc import Iterable
from contextlib import nullcontext
from pathlib import Path

from taskgen import docker_run
from taskgen.config import ARTIFACTS_DIR, CLEANROOM_TAG, TASKS_DIR
from taskgen.live import LiveMixin

# Images the evaluator commits while scoring a submission; scrap once the score is recorded.
COMPILED_PREFIX = "programbench-compiled/"
# Providers this pipeline is run with; litellm reads <PROVIDER>_API_KEY for each.
PROVIDERS = ("gemini", "anthropic", "openai", "openrouter")

# Rollouts are bounded by steps rather than cost: the paper's prompt warns the solver as the step
# and wall-clock limits approach, but nothing warns it about cost, so a cost-bound run submits
# whatever was on disk mid-command. Keep `--cost-limit` above what `--step-limit` buys.
DEFAULT_STEP_LIMIT = 250
DEFAULT_CPUS = 4
DEFAULT_MEMORY = "16g"
# The container's own PID is `sleep <container_timeout>`, so a short timeout lets the container
# of a SIGKILLed rollout die on its own. It must still outlast the agent: the submission is
# copied out after the agent stops, so a container that exits first loses the run.
WALL_TIME_LIMIT_SECONDS = 80 * 60
CONTAINER_TIMEOUT = f"{WALL_TIME_LIMIT_SECONDS + 600}s"


def rollout_dir(model: str, task_ids: Iterable[str] = ()) -> Path:
    """Default run directory: model, then the task when exactly one was selected.

    The report is named after this directory, so scoping it by task keeps one task's figures from
    overwriting another's. An existing model-only directory already holding this task's runs still
    wins, so the default never re-rolls runs already paid for.
    """
    # Suffixed by stack: resuming into a directory another stack wrote would average two of them as one n.
    suffix = "-native" if model.startswith("gemini/") else ""
    base = ARTIFACTS_DIR / "rollouts" / (model.replace("/", "_") + suffix)
    ids = sorted(task_ids)
    if len(ids) != 1:
        return base
    scoped = base.with_name(f"{base.name}__{ids[0].split('.')[0]}")
    # Only a directory already holding this task's runs keeps the unscoped name.
    prior = not scoped.is_dir() and any(base.glob(f"trial-*/{ids[0]}/submission.tar.gz"))
    return base if prior else scoped


def _reap_scoring_scrap() -> None:
    """Scoring commits a ~2 GB image per submission and leaves its container behind; the
    container pins the image, so both have to go, containers first."""
    docker_run.remove_containers(name_prefix="programbench-", image_prefix=COMPILED_PREFIX)
    for image in docker_run.run(["images", "-q", f"{COMPILED_PREFIX}*"], check=False).stdout.split():
        docker_run.remove_image(image)


def _override_flags(args: list[str], **flags: str) -> list[str]:
    """Replace the value after each named docker flag, leaving every other arg in place.

    The paper's `run_args` carry the inference guarantees (`--user agent`, `--cap-drop
    SYS_PTRACE`, `--network none`). Replacing the list drops them, so only values are swapped.
    """
    out = list(args)
    for flag, value in flags.items():
        name = "--" + flag.replace("_", "-")
        if name in out:
            out[out.index(name) + 1] = value
    return out


def rollout(
    model: str,
    *,
    trials: int = 1,
    task_ids: set[str] | None = None,
    cost_limit: float = 3.0,
    step_limit: int = DEFAULT_STEP_LIMIT,
    runs_dir: Path | None = None,
) -> list[Path]:
    """Run `trials` rollouts per local task; returns the trial output directories.

    Resumable: an instance whose submission.tar.gz already exists is skipped.
    """
    from minisweagent.config import get_config_from_spec
    from minisweagent.run.benchmarks import programbench as runner
    from programbench.utils.load_data import load_all_instances

    # Fail before any container starts.
    if (key := f"{model.split('/')[0].upper()}_API_KEY") not in os.environ and model.startswith(PROVIDERS):
        raise RuntimeError(f"{key} is not set in this shell — `export {key}=...` and re-run")

    instances = load_all_instances(TASKS_DIR, include_tests=False)
    if task_ids:
        instances = [i for i in instances if i["instance_id"] in task_ids]
    if not instances:
        raise RuntimeError(f"no tasks under {TASKS_DIR} (filter={sorted(task_ids or [])})")

    config = get_config_from_spec(str(runner.DEFAULT_CONFIG_FILE))  # the paper's prompt
    # Merge, never assign: these dicts carry the paper's prompt templates and container hardening.
    config["model"] |= {"model_name": model}
    if model.startswith("gemini/"):
        # The SDK's chat keeps thought signatures out of tool-call ids, which unbounded blow the context window.
        config["model"]["model_class"] = "taskgen.gemini_native.GeminiNativeModel"
        # Thinking stays at the model default, as the paper's config leaves it.
        config["model"].setdefault("model_kwargs", {})
    elif model.startswith("anthropic/"):
        # Cache breakpoint: without one, every turn re-sends the whole growing prefix at full price.
        config["model"]["set_cache_control"] = "default_end"
    config["agent"]["step_limit"] = step_limit
    config["agent"]["cost_limit"] = cost_limit  # per rollout; the default is 0 = unlimited
    config["agent"]["wall_time_limit_seconds"] = WALL_TIME_LIMIT_SECONDS
    config["environment"]["run_args"] = _override_flags(
        config["environment"]["run_args"],
        cpus=str(DEFAULT_CPUS),
        memory=DEFAULT_MEMORY,
        memory_swap=DEFAULT_MEMORY,
    ) + ["--stop-timeout", "5"]
    config["environment"]["container_timeout"] = CONTAINER_TIMEOUT
    # Ends the run when the container is lost, instead of billing model calls it cannot act on.
    config["environment"]["environment_class"] = "taskgen.solver_env.GuardedDockerEnvironment"
    if not issubclass(runner.ProgramBenchAgent, LiveMixin):
        # process_instance builds the agent itself, so the class is the only injection point.
        runner.ProgramBenchAgent = type("LiveProgramBenchAgent", (LiveMixin, runner.ProgramBenchAgent), {})

    images = {f"{i['image_name']}:{CLEANROOM_TAG}" for i in instances}
    for img in images:  # a previous run may have been killed hard; start from a clean host
        docker_run.remove_containers(ancestor=img)
    try:
        runs = runs_dir or rollout_dir(model, {i["instance_id"] for i in instances})
        return _run_trials(instances, config, runs, trials)
    finally:
        for img in images:
            docker_run.remove_containers(ancestor=img)
        _reap_scoring_scrap()


def traj_info(out: Path, iid: str) -> dict:
    """What a finished rollout recorded about itself, or {} if it wrote no trajectory."""
    traj = out / iid / f"{iid}.traj.json"
    return json.loads(traj.read_text()).get("info", {}) if traj.exists() else {}


def is_void(info: dict) -> bool:
    """A run that never reached the model: its 0% measures the provider, so it is re-rolled instead
    of resumed past, and the report declines to score it."""
    return not (info.get("model_stats") or {}).get("api_calls")


# The statuses mini-SWE-agent records when a run ends on its own terms; anything else is a bail-out.
TERMINAL_EXIT_STATUSES = frozenset({"Submitted", "LimitsExceeded", "TimeExceeded", "RepeatedFormatError"})


def is_unfinished(info: dict) -> bool:
    """A run that cannot stand as a sample: no model call, or no terminal exit status. Its workspace
    is still copied out and still scores, so the archive alone cannot say whether a trial finished."""
    return is_void(info) or info.get("exit_status") not in TERMINAL_EXIT_STATUSES


def _outcome(info: dict, cost_limit: float = 0.0) -> str:
    """One line per instance for the progress log, flagging void, unfinished and cost-cut runs."""
    cost = (info.get("model_stats") or {}).get("instance_cost", 0)
    line = f"{info.get('exit_status') or 'no trajectory written'}, ${cost:.2f}"
    if is_void(info):
        return line + " — VOID, no model call"
    if is_unfinished(info):
        return line + " — UNFINISHED, stopped before the agent submitted; will be rolled again"
    if cost_limit and cost >= cost_limit * 0.98 and info.get("exit_status") == "LimitsExceeded":
        return line + f" — CUT OFF BY COST (--cost-limit {cost_limit}), unwarned; raise it or lower --step-limit"
    return line


def _run_trials(instances: list[dict], config: dict, runs: Path, trials: int) -> list[Path]:
    from minisweagent.run.benchmarks import programbench as runner
    from minisweagent.run.benchmarks.utils.batch_progress import RunBatchProgressManager
    from rich.live import Live

    # `--trials N` tops a directory up to N rather than adding N, and an unfinished run is redone,
    # so resuming never banks an interrupt as a 0% trial.
    todo = {
        k: [
            i
            for i in instances
            if not (runs / f"trial-{k}" / i["instance_id"] / "submission.tar.gz").exists()
            or is_unfinished(traj_info(runs / f"trial-{k}", i["instance_id"]))
        ]
        for k in range(1, trials + 1)
    }
    to_run = sum(len(p) for p in todo.values())
    total = trials * len(instances)
    print(f"{total} run(s): {to_run} to do, {total - to_run} already finished. Ctrl-C is safe.", flush=True)
    trial_dirs = []
    for k, pending in todo.items():
        out = runs / f"trial-{k}"
        # The progress manager writes here before `process_instance` creates anything.
        out.mkdir(parents=True, exist_ok=True)
        progress = RunBatchProgressManager(len(pending), out / "exit_statuses.yaml")
        with Live(progress.render_group, refresh_per_second=4) if pending else nullcontext():
            for instance in pending:
                # Drop the old verdict: `collect` re-scores on a changed branch, not a changed archive.
                (out / instance["instance_id"] / f"{instance['instance_id']}.eval.json").unlink(missing_ok=True)
                try:
                    runner.process_instance(instance, out, config, progress)
                finally:
                    # `process_instance` never calls env.cleanup() and `--rm` waits on the container's
                    # own PID, so an aborted run leaves the container alive.
                    docker_run.remove_containers(ancestor=f"{instance['image_name']}:{CLEANROOM_TAG}")
                iid = instance["instance_id"]
                print(f"done: trial {k}, {iid} — {_outcome(traj_info(out, iid), config['agent']['cost_limit'])}", flush=True)
        trial_dirs.append(out)
    return trial_dirs
