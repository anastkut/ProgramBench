"""REPORT.md's experiment table must agree with the scored artifacts it cites.

A number typed into prose drifts silently once a run is re-scored. These checks fail instead.
"""

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
REPORT = REPO / "REPORT.md"

ROW = re.compile(
    r"^\|\s*(E\d+)\s*\|[^|]*\|[^|]*\|\s*([\d]+|—)\s*\|\s*([\d]+|—)\s*\|\s*([\d.]+%|—)\s*\|\s*(\w+)\s*\|"
)
EVIDENCE = re.compile(r"^\|\s*(E\d+)\s*\|\s*`?([^|`]*)`?\s*\|")


def _experiments() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for line in REPORT.read_text().splitlines():
        if m := ROW.match(line):
            eid, n, steps, mean, validity = m.groups()
            out[eid] = {
                "n": None if n == "—" else int(n),
                "steps": None if steps == "—" else int(steps),
                "mean": None if mean == "—" else float(mean.rstrip("%")),
                "validity": validity,
            }
    return out


def _report_dirs() -> dict[str, Path]:
    """E-number to the report directory the Evidence table cites, when it names one."""
    out: dict[str, Path] = {}
    for line in REPORT.read_text().splitlines():
        if (m := EVIDENCE.match(line)) and "artifacts/report/" in (cell := m.group(2)):
            path = re.search(r"artifacts/report/[\w.\-]+/", cell)
            if path:
                out[m.group(1)] = REPO / path.group(0)
    return out


def test_the_report_names_experiments_at_all():
    """Every later check is vacuous if the table stops parsing, so fail loudly here first."""
    assert len(_experiments()) >= 5


@pytest.mark.parametrize("eid", sorted(_experiments()))
def test_every_cited_evidence_path_exists(eid):
    path = _report_dirs().get(eid)
    if path is None:
        return  # the row cites no report directory, which §1 states explicitly
    assert path.is_dir(), f"{eid} cites {path}, which does not exist"
    assert (path / "summary.json").is_file()


@pytest.mark.parametrize("eid", sorted(_experiments()))
def test_stated_n_and_mean_match_the_scored_artifact(eid):
    exp = _experiments()[eid]
    path = _report_dirs().get(eid)
    if path is None or exp["mean"] is None:
        return
    tasks = json.loads((path / "summary.json").read_text())["tasks"]
    assert len(tasks) == 1, f"{eid} cites a report covering {len(tasks)} tasks"
    task = next(iter(tasks.values()))

    assert task["n_trials"] == exp["n"], f"{eid} states n={exp['n']}, artifact has {task['n_trials']}"
    measured = round(task["mean_accuracy"] * 100, 1)
    assert measured == exp["mean"], f"{eid} states {exp['mean']}%, artifact has {measured}%"


@pytest.mark.parametrize("eid", sorted(_experiments()))
def test_one_experiment_is_one_step_limit(eid):
    """Averaging two budgets into one mean would report a configuration nobody ran."""
    path = _report_dirs().get(eid)
    if path is None:
        return
    task = next(iter(json.loads((path / "summary.json").read_text())["tasks"].values()))
    limits = {s for s in (task.get("step_limits") or []) if s}
    assert len(limits) <= 1, f"{eid} pools step limits {sorted(limits)}"
    if limits and _experiments()[eid]["steps"]:
        assert limits == {_experiments()[eid]["steps"]}


@pytest.mark.parametrize("eid", sorted(_experiments()))
def test_no_invalid_run_contributes_to_a_mean(eid):
    """A run that never produced a scoreable submission is excluded, not counted as zero."""
    exp = _experiments()[eid]
    if exp["validity"] == "valid":
        return
    assert exp["mean"] is None or exp["validity"] != "invalid_submission", (
        f"{eid} is {exp['validity']} but still carries a mean"
    )
