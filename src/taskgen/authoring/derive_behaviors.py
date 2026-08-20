"""Stage 6 — derive behaviors.yaml from the analysis families and the packaged test names.

Deterministic: a test module maps 1:1 to a behavior family (`test_<family-id>.py`), so every
packaged test name is grouped under the family whose module it lives in. Importance,
description and discoverability evidence come from `analysis.json`. Runs after
`package_tests` (which writes the authoritative test names) and before `qc`.
"""

import json

import yaml

from taskgen.authoring.repo_analysis import load_analysis
from taskgen.authoring.test_creator import module_name
from taskgen.config import TaskConfig
from taskgen.package_tests import read_branch


def _module_of(test_name: str) -> str:
    # eval.tests.test_data_row_update.test_x -> test_data_row_update
    parts = test_name.split(".")
    return parts[-2] if len(parts) >= 2 else ""


def derive_behaviors(cfg: TaskConfig) -> dict:
    families = load_analysis(cfg)["behaviors"]
    branch = read_branch(cfg)[0]
    names = json.loads((cfg.task_dir / "tests.json").read_text())["branches"][branch]["tests"]

    by_module: dict[str, list[str]] = {}
    for name in names:
        by_module.setdefault(_module_of(name), []).append(name)

    behaviors = []
    emptied = []
    for fam in families:
        tests = sorted(by_module.get(module_name(fam["id"]), []))
        if not tests:
            # Every test for this behavior was retired: shipping it would leave behaviors.yaml
            # describing coverage the task does not have.
            emptied.append(fam["id"])
            continue
        evidence = fam["evidence"]
        behaviors.append(
            {
                "id": fam["id"],
                "description": fam["description"],
                "importance": fam["importance"],
                "evidence": evidence if isinstance(evidence, list) else [evidence],
                "tests": tests,
            }
        )

    if emptied:
        raise RuntimeError(
            f"{cfg.task_id}: {len(emptied)}/{len(families)} behavior(s) lost every test and are no "
            f"longer measured by this task: {emptied[:8]}. Either the creator never made them pass "
            f"gold, or a degenerate program passed all of them and the prune took them — check "
            f"tests.json `ignored_tests` for which, then re-run the tests stage for those families "
            f"rather than shipping a task that claims coverage it does not have."
        )

    mapped = {t for b in behaviors for t in b["tests"]}
    unmapped = sorted(set(names) - mapped)
    if unmapped:
        raise RuntimeError(
            f"{cfg.task_id}: {len(unmapped)} packaged test(s) map to no analysis family "
            f"(module mismatch): {unmapped[:8]}"
        )

    (cfg.task_dir / "behaviors.yaml").write_text(yaml.safe_dump({"behaviors": behaviors}, sort_keys=False))
    weights: dict[str, int] = {}
    for b in behaviors:
        weights[b["importance"]] = weights.get(b["importance"], 0) + len(b["tests"])
    return {"task_id": cfg.task_id, "n_behaviors": len(behaviors), "n_tests": len(names), "weights": weights}
