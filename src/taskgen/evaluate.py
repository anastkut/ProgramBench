from pathlib import Path

from programbench.eval.eval import EvaluationResult, Evaluator
from programbench.utils.load_data import (
    get_active_branches,
    get_ignored_branches,
    get_ignored_tests,
    load_all_instances,
)

from taskgen.config import CLEANROOM_TAG, EVAL_DOCKER_CPUS, TASKS_DIR, TaskConfig


def load_instance(cfg: TaskConfig) -> dict:
    """The locally authored task as a native ProgramBench instance dict.

    Uses the harness's own loader against our tasks/ directory, so local tasks are shaped
    exactly like packaged ones (instance_id, image_name, branches, ...).
    """
    for instance in load_all_instances(TASKS_DIR):
        if instance["instance_id"] == cfg.task_id:
            return instance
    raise RuntimeError(f"{cfg.task_id}: not found under {TASKS_DIR} — run `taskgen create --start-at package` first")


def evaluate_archive(cfg: TaskConfig, archive: Path, out_json: Path) -> EvaluationResult:
    """Score one archive with the native Evaluator and save its JSON.

    `.for_branches().without_ignored()` is mandatory: `EvaluationResult` includes ignored tests
    by default, so dropping it silently scores everything the prune retired.
    """
    instance = load_instance(cfg)
    branches = get_active_branches(instance)
    ignored_tests = get_ignored_tests(instance)
    evaluator = Evaluator(
        image_name=cfg.image_name,
        image_tag=CLEANROOM_TAG,
        solution_branch="submission",
        submission_archive=archive,
        blob_dir=cfg.blob_dir,
        tests_branches=branches,
        tests_by_branch={b: instance["branches"][b]["tests"] for b in branches},
        ignored_tests=ignored_tests,
        ignored_branches=get_ignored_branches(instance),
        remove_hashes=instance.get("eval_clean_hashes", []),
        instance_id=cfg.task_id,
        docker_cpus=EVAL_DOCKER_CPUS,
    )
    result = evaluator.run().for_branches(branches).without_ignored(ignored_tests)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(result.model_dump_json(indent=2))
    return result
