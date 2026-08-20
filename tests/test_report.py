"""Regression tests for what the failure-mode report records and what can destroy it."""

import csv
import json
from pathlib import Path
from types import SimpleNamespace

from taskgen import report as report_module
from taskgen.report import Cell, Column, Run, TaskData

FAMILIES = [
    {
        "id": "core.rows",
        "description": "Output one SQL statement per differing row",
        "importance": "core",
        "evidence": ["help.txt: Output SQL text"],
        "tests": ["m.t_a", "m.t_b"],
    },
    {
        "id": "cli.errors",
        "description": "Exit with code 1 and error message when arguments are missing",
        "importance": "cli",
        "evidence": ["probe: run with no arguments"],
        "tests": ["e.t_c"],
    },
]


def _task(task_id: str, runs: list[Run], excluded: dict[str, int] | None = None) -> TaskData:
    return TaskData(
        cfg=SimpleNamespace(task_id=task_id, task_dir=None),
        families=[dict(f) for f in FAMILIES],
        runs=runs,
        excluded=dict(excluded or {}),
    )


def _column(rates: dict[str, list[float]], **kw) -> Column:
    fields = {
        "label": "Gemini 3.5 Flash",
        "model": "gemini/gemini-3.5-flash",
        "runs_dir": "gemini_gemini-3.5-flash-native",
        "n_trials": max((len(v) for v in rates.values()), default=0),
        "step_limit": 250,
        "family_trial_rates": rates,
        "excluded": {},
        "mean_accuracy": 0.5,
    }
    return Column(**{**fields, **kw})


def _under(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(report_module, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(report_module, "REPORT_DIR", tmp_path / "artifacts" / "report")


def _out(monkeypatch, tmp_path, task_id: str = "acme__tool.abc1234") -> Path:
    _under(monkeypatch, tmp_path)
    return report_module.report_dir("gemini/gemini-3.5-flash", None, [task_id])


def _build(monkeypatch, tmp_path, tasks: list[TaskData], runs_dir=None, compare=()) -> dict:
    _under(monkeypatch, tmp_path)
    by_id = {t.cfg.task_id: t for t in tasks}
    monkeypatch.setattr(report_module, "collect", lambda cfg, *a, **k: by_id[cfg.task_id])
    return report_module.build_report([t.cfg for t in tasks], "gemini/gemini-3.5-flash", runs_dir, compare=compare)


def _trial(runs: Path, name: str, iid: str, info: dict) -> None:
    d = runs / name / iid
    d.mkdir(parents=True)
    (d / "submission.tar.gz").write_bytes(b"x")
    (d / f"{iid}.traj.json").write_text(json.dumps({"info": info}))


# --- aggregation ------------------------------------------------------------------------------


def test_a_family_pass_rate_counts_a_test_that_never_ran_as_a_failure():
    """The denominator is every test in the family. Dropping the ones that did not execute would
    score a submission that never built above one that built and failed the hard tests."""
    assert Cell(total=4, passed=1, not_run=2).rate == 0.25
    assert Cell(total=4, passed=0, not_run=4).rate == 0.0


def test_trial_spread_is_the_best_trial_minus_the_worst():
    col = _column({"core.rows": [0.4, 0.7, 0.6]})

    assert round(col.spread("core.rows"), 4) == 0.3
    assert round(col.mean("core.rows"), 4) == 0.5667


def test_identical_trial_scores_have_no_spread():
    assert _column({"core.rows": [0.8, 0.8, 0.8]}).spread("core.rows") == 0.0


def test_one_trial_leaves_spread_unavailable_rather_than_zero():
    """A single trial is not evidence of consistency, so it must not read as perfect agreement."""
    col = _column({"core.rows": [0.8]}, n_trials=1)

    assert col.spread("core.rows") is None
    assert col.spread_available is False
    assert col.mean("core.rows") == 0.8


def test_a_family_with_no_valid_trial_has_neither_mean_nor_spread():
    col = _column({"core.rows": []})

    assert col.mean("core.rows") is None and col.spread("core.rows") is None


def test_a_run_that_never_reached_the_model_is_excluded_and_counted_not_scored(monkeypatch, tmp_path):
    """A void attempt still submits the untouched workspace. Scoring it would put a provider
    failure in the mean as a zero-percent solver result."""
    iid = "acme__tool.abc1234"
    task_dir = tmp_path / "task"
    task_dir.mkdir()
    (task_dir / "behaviors.yaml").write_text(
        json.dumps({"behaviors": [{"id": "core.rows", "importance": "core", "evidence": [], "tests": ["m.t_a"]}]})
    )
    runs = tmp_path / "runs"
    _trial(runs, "trial-1", iid, {"exit_status": "Submitted", "model_stats": {"api_calls": 0}})  # void
    _trial(runs, "trial-2", iid, {"exit_status": None, "model_stats": {"api_calls": 40}})  # interrupted
    _trial(runs, "trial-3", iid, {"exit_status": "Submitted", "model_stats": {"api_calls": 40}})
    monkeypatch.setattr(report_module, "read_branch", lambda cfg: ("branch-1", {}))
    monkeypatch.setattr(
        report_module,
        "evaluate_archive",
        lambda cfg, archive, out: out.write_text(
            json.dumps({"test_results": [{"name": "m.t_a", "status": "passed", "branch": "branch-1"}]})
        ),
    )

    data = report_module.collect(SimpleNamespace(task_id=iid, task_dir=task_dir), "gemini/gemini-3.5-flash", runs)
    col = report_module.to_column(data, "gemini/gemini-3.5-flash", runs)

    assert [r.label for r in data.runs] == ["trial-3"]
    assert data.excluded == {"void_provider": 1, "unfinished": 1}
    assert col.n_trials == 1 and col.family_trial_rates["core.rows"] == [1.0]
    assert col.excluded == {"void_provider": 1, "unfinished": 1}


def test_two_configurations_of_one_model_stay_separate_columns_labelled_by_step_limit():
    """Same model, two step limits: the limit is what binds, so they are two experiments and the
    heading has to say which is which."""
    fast = _column({"core.rows": [0.9, 0.9]}, step_limit=250, n_trials=5)
    slow = _column({"core.rows": [0.1, 0.2]}, step_limit=80, n_trials=5)

    assert fast.heading == "Gemini 3.5 Flash\nOverall accuracy: 50.0%\n5 trials · 250 steps"
    assert slow.heading == "Gemini 3.5 Flash\nOverall accuracy: 50.0%\n5 trials · 80 steps"
    assert fast.heading != slow.heading


def test_a_column_whose_trials_disagree_on_the_step_limit_claims_none():
    runs = [
        Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"}, step_limit=80),
        Run("trial-2", {"m.t_a": "passed", "m.t_b": "failure", "e.t_c": "failure"}, step_limit=250),
    ]

    col = report_module.to_column(_task("acme__tool.abc1234", runs), "gemini/gemini-3.5-flash", Path("runs"))

    assert col.step_limit is None and col.heading == "Gemini 3.5 Flash\nOverall accuracy: 66.7%\n2 trials"


def test_row_order_is_deterministic_and_identical_in_both_panels():
    """Within an importance group the worst mean across the displayed columns leads, family id
    breaks the tie. Both panels are handed the one ordering, so they cannot drift apart."""
    families = [
        {"id": "core.b", "description": "Beta", "importance": "core", "tests": ["1"]},
        {"id": "core.a", "description": "Alpha", "importance": "core", "tests": ["2"]},
        {"id": "core.c", "description": "Gamma", "importance": "core", "tests": ["3"]},
        {"id": "cli.z", "description": "Zeta", "importance": "cli", "tests": ["4"]},
    ]
    left = _column({"core.a": [0.9], "core.b": [0.2], "core.c": [0.5], "cli.z": [1.0]})
    right = _column({"core.a": [0.1], "core.b": [0.9], "core.c": [0.5], "cli.z": [1.0]})

    slots = report_module._slots(families, [left, right])

    # core.a and core.b both bottom out at 0.1/0.2; core.c's worst is 0.5, so it follows them.
    assert [fid for _, fid in slots] == [None, "core.a", "core.b", "core.c", None, "cli.z"]
    assert [label for label, fid in slots if fid is None] == ["core (3 families)", "cli (1 families)"]
    assert report_module._slots(families, [left, right]) == slots

    fig, ax_mean, ax_spread = report_module._figure("acme · 4 families, 4 tests", families, [left, right])
    try:
        assert [t.get_text() for t in ax_mean.get_yticklabels()] == [label for label, _ in slots]
        # Descriptions label the left panel only; the right shares the order without repeating them.
        assert [t.get_text() for t in ax_spread.get_yticklabels()] == [""] * len(slots)
        assert ax_mean.get_ylim() == ax_spread.get_ylim()
    finally:
        import matplotlib.pyplot as plt

        plt.close(fig)


def test_one_directory_and_many_use_the_same_aggregation_and_renderer(monkeypatch, tmp_path):
    runs = [Run("trial-1", {"m.t_a": "passed", "m.t_b": "failure", "e.t_c": "passed"})]
    other = _task("acme__tool.abc1234", [Run("trial-1", {"m.t_a": "failure", "m.t_b": "failure", "e.t_c": "passed"})])
    monkeypatch.setattr(
        report_module,
        "_compare_column",
        lambda cfg, spec, trials: report_module.to_column(other, "anthropic/claude-sonnet-5", Path(spec)),
    )
    calls: list[tuple[str, int]] = []
    real = report_module.render_heatmap
    monkeypatch.setattr(
        report_module,
        "render_heatmap",
        lambda subtitle, families, columns, out_dir, stem="heatmap": (
            calls.append((stem, len(columns))) or real(subtitle, families, columns, out_dir, stem)
        ),
    )

    _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)], compare=["rival"])

    assert calls == [("heatmap", 1), ("compare", 2)]
    out = _out(monkeypatch, tmp_path)
    assert {p.name for p in out.glob("*.p*")} == {"heatmap.png", "heatmap.pdf", "compare.png", "compare.pdf"}


def test_matrix_summary_and_figure_are_served_by_one_aggregate(monkeypatch, tmp_path):
    """One number per family per column, serialized twice and drawn once. A second calculation is
    a second chance to disagree with the figure a reader is looking at."""
    runs = [
        Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"}),
        Run("trial-2", {"m.t_a": "passed", "m.t_b": "failure"}),  # e.t_c absent = not_run = 0
    ]

    summary = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)])

    out = _out(monkeypatch, tmp_path)
    col = summary["columns"][0]
    # The endpoints ride alongside the spread: the figure prints them, so the record must hold them.
    assert col["families"]["core.rows"] == {
        "mean_pass_rate": 0.75,
        "trial_spread": 0.5,
        "worst_pass_rate_pct": 50.0,
        "best_pass_rate_pct": 100.0,
    }
    assert col["families"]["cli.errors"] == {
        "mean_pass_rate": 0.5,
        "trial_spread": 1.0,
        "worst_pass_rate_pct": 0.0,
        "best_pass_rate_pct": 100.0,
    }
    assert col["n_trials"] == 2 and col["spread_unavailable"] is False
    rows = {r["family_id"]: r for r in csv.DictReader((out / "matrix.csv").open())}
    key = col["runs_dir"]
    assert rows["core.rows"][f"{key}.mean_pass_rate_pct"] == "75.0"
    assert rows["core.rows"][f"{key}.trial_spread_pp"] == "50.0"
    assert rows["core.rows"]["family_description"] == FAMILIES[0]["description"]
    assert rows["cli.errors"][f"{key}.n_trials"] == "2"
    assert json.loads((out / "summary.json").read_text())["columns"] == summary["columns"]


def test_report_generation_removes_only_the_named_stale_figures(monkeypatch, tmp_path):
    """The old strip-plot outputs go; a retained comparison and anything unrecognised stay."""
    out = _out(monkeypatch, tmp_path)
    out.mkdir(parents=True)
    for name in ("families.png", "families.pdf", "families.md", "compare.png", "compare.pdf", "notes.txt"):
        (out / name).write_text("stale")

    _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", [Run("trial-1", {"m.t_a": "passed"})])])

    assert not list(out.glob("families.*"))
    # A single-model render must not destroy a comparison it did not draw.
    assert (out / "compare.png").read_text() == "stale" and (out / "compare.pdf").read_text() == "stale"
    assert (out / "notes.txt").read_text() == "stale"
    assert (out / "heatmap.png").exists() and (out / "heatmap.pdf").exists()


# --- rendering --------------------------------------------------------------------------------


def test_a_one_column_figure_writes_both_a_raster_and_a_vector(tmp_path):
    report_module.render_heatmap("acme · 2 families, 3 tests", FAMILIES, [_column({"core.rows": [0.5]})], tmp_path)

    assert (tmp_path / "heatmap.png").exists() and (tmp_path / "heatmap.pdf").exists()
    assert not list(tmp_path.glob("families.*"))


def test_a_multi_column_figure_goes_through_the_same_function(tmp_path):
    columns = [_column({"core.rows": [0.5, 0.9]}), _column({"core.rows": [0.1, 0.2]}, step_limit=80)]

    report_module.render_heatmap("acme · 2 families, 3 tests", FAMILIES, columns, tmp_path, stem="compare")

    assert (tmp_path / "compare.png").exists() and (tmp_path / "compare.pdf").exists()


def test_the_panels_carry_their_titles_and_a_scale_that_does_not_move_with_the_data():
    """Fixed 0-100 on both panels: a figure whose scale tracked its own maximum would make two
    runs incomparable while looking identical."""
    fig, ax_mean, ax_spread = report_module._figure("acme", FAMILIES, [_column({"core.rows": [0.02, 0.05]})])
    try:
        assert ax_mean.get_title() == "Mean pass rate"
        assert ax_spread.get_title() == "Trial results: worst → best"
        assert report_module.PASS_NORM.vmin == 0 and report_module.PASS_NORM.vmax == 1
        assert report_module.SPREAD_NORM.vmin == 0 and report_module.SPREAD_NORM.vmax == 1
        # One cell per family per column in each panel, plus nothing on the group-header rows.
        assert len(ax_mean.patches) == len(ax_spread.patches) == len(FAMILIES)
    finally:
        import matplotlib.pyplot as plt

        plt.close(fig)


def test_a_single_trial_shows_its_one_result_not_a_zero_range():
    """One trial is not evidence of agreement, so it must not read as a zero-point swing."""
    fig, _, ax_spread = report_module._figure("acme", FAMILIES, [_column({"core.rows": [0.8]}, n_trials=1)])
    try:
        assert "80" in [t.get_text() for t in ax_spread.texts]
        assert "80 → 80" not in [t.get_text() for t in ax_spread.texts]
    finally:
        import matplotlib.pyplot as plt

        plt.close(fig)


def test_a_family_with_no_valid_trial_is_marked_not_run_in_both_panels():
    col = _column({"core.rows": [0.8, 0.6], "cli.errors": []})
    fig, ax_mean, ax_spread = report_module._figure("acme", FAMILIES, [col])
    try:
        assert [t.get_text() for t in ax_mean.texts].count("NR") == 1
        assert [t.get_text() for t in ax_spread.texts].count("NR") == 1
    finally:
        import matplotlib.pyplot as plt

        plt.close(fig)


def test_cell_annotations_stay_readable_against_the_darkest_fill():
    dark = report_module._ink(report_module.PASS_RAMP(1.0))
    pale = report_module._ink(report_module.PASS_RAMP(0.0))

    assert dark != pale


# --- what the summary records -----------------------------------------------------------------


def test_a_universally_failed_test_is_named_with_the_evidence_its_family_claims(monkeypatch, tmp_path):
    """Names and evidence let a reader assess tests that every trial failed."""
    runs = [
        Run("trial-1", {"m.t_a": "passed", "m.t_b": "failure", "e.t_c": "failure"}),
        Run("trial-2", {"m.t_a": "failure", "m.t_b": "failure", "e.t_c": "failure"}),
    ]

    summary = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)])

    failed = summary["tasks"]["acme__tool.abc1234"]["failed_by_every_trial"]
    assert [f["test"] for f in failed] == ["m.t_b", "e.t_c"]
    assert failed[1]["family"] == "cli.errors"
    assert failed[1]["evidence"] == ["probe: run with no arguments"]


def test_a_test_no_rollout_executed_is_reported_apart_from_one_they_all_failed(monkeypatch, tmp_path):
    """A suite that never ran says the submission did not build; a test that ran and failed
    everywhere says something about the test. Merging them loses that distinction."""
    runs = [Run("trial-1", {"m.t_a": "passed", "m.t_b": "failure"})]  # e.t_c absent = not_run

    summary = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)])

    entry = summary["tasks"]["acme__tool.abc1234"]
    assert entry["never_executed_in_any_trial"] == ["e.t_c"]
    assert [f["test"] for f in entry["failed_by_every_trial"]] == ["m.t_b"]


def test_one_unrolled_task_does_not_destroy_the_report_for_the_others(monkeypatch, tmp_path):
    rolled = _task("acme__tool.abc1234", [Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"})])
    unrolled = _task("acme__other.def5678", [])

    summary = _build(monkeypatch, tmp_path, [rolled, unrolled])

    assert summary["tasks"]["acme__tool.abc1234"]["mean_accuracy"] == 1.0
    unrolled = summary["tasks"]["acme__other.def5678"]
    # Same keys as a scored task: `taskgen eval` prints every entry and must not have to branch.
    assert unrolled.keys() == summary["tasks"]["acme__tool.abc1234"].keys() | {"error"}
    assert unrolled["mean_accuracy"] is None and unrolled["n_trials"] == 0
    out = report_module.report_dir("gemini/gemini-3.5-flash")
    assert (out / "heatmap.png").exists()
    rows = [r["family_id"] for r in csv.DictReader((out / "matrix.csv").open())]
    assert rows == ["core.rows", "cli.errors"]
    assert json.loads((out / "summary.json").read_text())["tasks"].keys() == summary["tasks"].keys()


def test_two_run_configurations_of_one_model_get_two_reports(monkeypatch, tmp_path):
    """The report is named after the runs directory it scored, not the model. Keying it on the
    model alone let a second batch at a different step budget overwrite the first one's figures,
    leaving a number in REPORT.md with no file left to source it from."""
    runs = [Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"})]
    eighty = tmp_path / "rollouts" / "gemini_gemini-3.5-flash-native-80step"
    default = tmp_path / "rollouts" / "gemini_gemini-3.5-flash-native"

    first = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)], runs_dir=eighty)
    second = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)], runs_dir=default)

    assert first["report_dir"] != second["report_dir"]
    for name in (eighty.name, default.name):
        assert (tmp_path / "artifacts" / "report" / name / "summary.json").exists()


def test_trials_run_under_different_step_limits_are_not_reported_as_one_sample(monkeypatch, tmp_path):
    """The step limit is the limit that binds, so mixing two of them into one runs directory
    averages two experiments. The report cannot refuse the runs, but it must not stay silent."""
    runs = [
        Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"}, step_limit=80),
        Run("trial-2", {"m.t_a": "passed", "m.t_b": "failure", "e.t_c": "failure"}, step_limit=250),
    ]

    summary = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)])

    entry = summary["tasks"]["acme__tool.abc1234"]
    assert entry["step_limits"] == [80, 250]
    assert [t["step_limit"] for t in entry["per_trial"].values()] == [80, 250]


def test_a_run_that_kept_no_trajectory_is_recorded_as_unknown_not_as_agreement(monkeypatch, tmp_path):
    """Trajectories are not committed for every batch. An empty step_limits list means nothing
    said which budget it ran under — which must not read as 'they all agree'."""
    runs = [Run("trial-1", {"m.t_a": "passed", "m.t_b": "passed", "e.t_c": "passed"})]

    summary = _build(monkeypatch, tmp_path, [_task("acme__tool.abc1234", runs)])

    assert summary["tasks"]["acme__tool.abc1234"]["step_limits"] == []


def test_a_module_from_a_superseded_analysis_is_dropped_before_it_is_packaged(tmp_path):
    """Re-running analysis renames the behavior families, but the previous run's modules stay on
    disk. They get packaged, and stage 8 refuses a packaged test that maps to no family -- so the
    build dies after the tests stage has already been paid for."""
    from taskgen.authoring.test_creator import drop_orphan_modules

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_kept.py").write_text("def test_a(): pass\n")
    (tests_dir / "test_superseded.py").write_text("def test_b(): pass\n")

    dropped = drop_orphan_modules(tests_dir, [{"id": "kept"}])

    assert dropped == ["test_superseded.py"]
    assert [p.name for p in sorted(tests_dir.glob("*.py"))] == ["test_kept.py"]


def test_dropping_orphans_is_a_no_op_on_a_first_build(tmp_path):
    """There is no tests directory before the first round writes one."""
    from taskgen.authoring.test_creator import drop_orphan_modules

    assert drop_orphan_modules(tmp_path / "absent", [{"id": "kept"}]) == []
