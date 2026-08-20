"""Regression tests for the test-creation loop: shard scoping, salvage, and result extraction."""

from types import SimpleNamespace

import pytest

from taskgen import judge as judge_module
from taskgen.authoring import repo_analysis, test_creator
from taskgen.authoring.test_creator import JUNIT_SENTINEL


def _gold_dir(tmp_path):
    """Stage 4's output. Stage 5 refuses to run without the documents the solver is given."""
    docs = tmp_path / "gold" / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "README.md").write_text("the manual")
    return tmp_path / "gold"


def test_a_repair_round_only_launches_the_shards_that_have_defects(tmp_path, monkeypatch):
    """A repair round says "fix these and add nothing", so a shard with nothing to fix is not
    launched and its module is left alone."""
    prompt_dir = tmp_path / "prompts"
    prompt_dir.mkdir()
    (prompt_dir / "test-creation.md").write_text("{families}\n{feedback}")
    cfg = SimpleNamespace(
        task_id="acme__tool.abc1234",
        builder_output="tool",
        repository="acme/tool",
        platform="linux/amd64",
        repo_dir=tmp_path / "repo",
        test_src=tmp_path / "task" / "test-src",
        gold_dir=_gold_dir(tmp_path),
        authoring=SimpleNamespace(
            model="test-model",
            cost_limit_per_stage=1.0,
            max_test_iterations=1,
            coverage_target=0.8,
            families_per_shard=1,  # one family per shard, so each behavior is its own shard
        ),
    )
    families = [
        {"id": "alpha", "importance": "core", "description": "a", "evidence": "help"},
        {"id": "beta", "importance": "core", "description": "b", "evidence": "help"},
    ]
    tests_dir = cfg.test_src / "tests"
    tests_dir.mkdir(parents=True)
    for name in ("test_alpha.py", "test_beta.py"):
        (tests_dir / name).write_text("def test_x():\n    assert True\n")

    monkeypatch.setattr(test_creator, "PROMPTS_DIR", prompt_dir)
    monkeypatch.setattr(repo_analysis, "load_analysis", lambda cfg: {"behaviors": families})
    monkeypatch.setattr(test_creator, "ensure_prepared_image", lambda cfg: "prepared")
    monkeypatch.setattr(test_creator, "_dummy_passes", lambda cfg, tests: [])
    monkeypatch.setattr(test_creator, "measure", lambda cfg: None)
    monkeypatch.setattr(test_creator, "_lint", lambda tests: [])
    # Only test_alpha fails against gold, so only its shard has anything to repair.
    launched = []
    monkeypatch.setattr(
        test_creator,
        "_run_suite_against_gold",
        lambda cfg: ([], 2) if launched else (["eval.tests.test_alpha.test_x"], 2),
    )

    def fake_run_agent(**kwargs):
        launched.append(kwargs["stage"])
        return SimpleNamespace(
            files={"/work/tests/test_alpha.py": "def test_x():\n    assert True\n"},
            cost=0.1,
            record=lambda: {"stage": kwargs["stage"], "cost": 0.1},
        )

    monkeypatch.setattr(test_creator, "run_agent", fake_run_agent)

    test_creator.create_tests(cfg)

    assert launched == ["test_creator#1.1"]  # the beta shard was never launched
    assert (tests_dir / "test_beta.py").is_file()  # and its module is untouched


def test_repair_round_receives_the_previous_test_modules(tmp_path, monkeypatch):
    prompt_dir = tmp_path / "prompts"
    prompt_dir.mkdir()
    (prompt_dir / "test-creation.md").write_text("{binary} {repository}\n{families}\n{feedback}")
    cfg = SimpleNamespace(
        task_id="acme__tool.abc1234",
        builder_output="tool",
        repository="acme/tool",
        platform="linux/amd64",
        repo_dir=tmp_path / "repo",
        test_src=tmp_path / "task" / "test-src",
        gold_dir=_gold_dir(tmp_path),
        authoring=SimpleNamespace(
            model="test-model",
            cost_limit_per_stage=1.0,
            max_test_iterations=2,
            coverage_target=0.8,
            families_per_shard=6,
        ),
    )
    behavior = {"id": "core", "importance": "core", "description": "core behavior", "evidence": "help"}
    module_path = "/work/tests/test_core.py"
    calls = []

    monkeypatch.setattr(test_creator, "PROMPTS_DIR", prompt_dir)
    monkeypatch.setattr(repo_analysis, "load_analysis", lambda cfg: {"behaviors": [behavior]})
    monkeypatch.setattr(test_creator, "ensure_prepared_image", lambda cfg: "prepared")
    monkeypatch.setattr(test_creator, "_dummy_passes", lambda cfg, tests: [])
    monkeypatch.setattr(test_creator, "_run_suite_against_gold", lambda cfg: ([], 1))
    lint_results = iter([["weak assertion"], []])
    monkeypatch.setattr(test_creator, "_lint", lambda tests: next(lint_results))
    monkeypatch.setattr(test_creator, "measure", lambda cfg: None)

    def fake_run_agent(**kwargs):
        # extra_inputs points at a TemporaryDirectory that is gone by the time we assert, so
        # record the module names staged into it rather than the path.
        staged = kwargs.get("extra_inputs")
        kwargs["staged_modules"] = sorted(p.name for p in staged[0][0].glob("*.py")) if staged else None
        calls.append(kwargs)
        return SimpleNamespace(
            files={module_path: "def test_core():\n    assert True\n"},
            cost=0.1,
            record=lambda: {"stage": kwargs["stage"], "cost": 0.1},
        )

    monkeypatch.setattr(test_creator, "run_agent", fake_run_agent)

    manifest = test_creator.create_tests(cfg)

    assert manifest["converged"]
    # First round has nothing to repair; the repair round is handed back its own module only.
    assert calls[0]["staged_modules"] is None
    assert calls[1]["staged_modules"] == ["test_core.py"]
    assert calls[1]["extra_inputs"][0][1] == "/work/tests"
    assert (cfg.test_src / "tests" / "test_core.py").is_file()


def test_bad_test_names_are_read_from_both_finding_shapes():
    """Gold failures are fully qualified and may carry an UNSTABLE suffix; lint and judge findings
    are `module.py: test: …`. Both must collapse to the same `module.test`, or the union overcounts."""
    from taskgen.authoring.test_creator import _bad_tests

    assert _bad_tests(["eval.tests.test_m.test_x", "test_m.py: test_x: short_substring — 'ff' < 15 chars"]) == {
        "test_m.test_x"
    }
    assert _bad_tests(["eval.tests.test_m.test_f  [UNSTABLE: passed one run and failed an identical rerun]"]) == {
        "test_m.test_f"
    }
    assert _bad_tests(["eval.tests.test_m.test_d: passes against a program that only does `noop` — assert"]) == {
        "test_m.test_d"
    }
    assert _bad_tests([]) == set()
    # A finding that names no test cannot be repaired by deleting one, so no salvage is possible.
    assert _bad_tests(["<suite did not run>"]) is None
    assert _bad_tests(["test_m.py: <module>: syntax_error — does not parse: EOF (line 3)"]) is None


def _salvage_cfg(tmp_path) -> SimpleNamespace:
    return SimpleNamespace(
        task_id="acme__tool.abc1234",
        builder_output="tool",
        repository="acme/tool",
        platform="linux/amd64",
        repo_dir=tmp_path / "repo",
        gold_dir=_gold_dir(tmp_path),
        test_src=tmp_path / "task" / "test-src",
        authoring=SimpleNamespace(
            model="test-model",
            cost_limit_per_stage=1.0,
            max_test_iterations=2,
            coverage_target=0.8,
            families_per_shard=1,
        ),
    )


def _drive_two_rounds(tmp_path, monkeypatch, modules: list[str], gold: list, lint: list) -> None:
    """Round 1 writes `modules[0]` and validates clean; round 2 writes `modules[1]` and reports
    `gold[1]`/`lint[1]`. Contents differ per round so the identical-snapshot break never fires."""
    prompt_dir = tmp_path / "prompts"
    prompt_dir.mkdir()
    (prompt_dir / "test-creation.md").write_text("{families}\n{feedback}")
    monkeypatch.setattr(test_creator, "PROMPTS_DIR", prompt_dir)
    monkeypatch.setattr(
        repo_analysis,
        "load_analysis",
        lambda cfg: {"behaviors": [{"id": "alpha", "importance": "core", "description": "a", "evidence": "help"}]},
    )
    monkeypatch.setattr(test_creator, "ensure_prepared_image", lambda cfg: "prepared")
    monkeypatch.setattr(test_creator, "_dummy_passes", lambda cfg, tests: [])
    monkeypatch.setattr(test_creator, "measure", lambda cfg: None)
    golds, lints, sources = iter(gold), iter(lint), iter(modules)
    monkeypatch.setattr(test_creator, "_run_suite_against_gold", lambda cfg: next(golds))
    monkeypatch.setattr(test_creator, "_lint", lambda tests: next(lints))
    monkeypatch.setattr(
        test_creator,
        "run_agent",
        lambda **kw: SimpleNamespace(
            files={"/work/tests/test_alpha.py": next(sources)},
            cost=0.1,
            record=lambda: {"stage": kw["stage"], "cost": 0.1},
        ),
    )


def _module(*names: str) -> str:
    return "".join(f"def {n}():\n    assert 'x' == 'x'\n\n\n" for n in names)


def test_a_dirty_round_survives_by_deleting_the_tests_its_findings_name(tmp_path, monkeypatch):
    """A round carrying a few failing or weak tests is salvaged by deleting exactly those, not
    discarded whole."""
    cfg = _salvage_cfg(tmp_path)
    _drive_two_rounds(
        tmp_path,
        monkeypatch,
        modules=[_module("test_a", "test_b"), _module("test_a", "test_b", "test_c", "test_bad", "test_weak")],
        gold=[([], 2), (["eval.tests.test_alpha.test_bad"], 5)],
        lint=[[], ["test_alpha.py: test_weak: sole_returncode — every assertion only checks the exit status"]],
    )

    manifest = test_creator.create_tests(cfg)

    source = (cfg.test_src / "tests" / "test_alpha.py").read_text()
    assert "def test_bad" not in source and "def test_weak" not in source
    assert "def test_a" in source and "def test_b" in source and "def test_c" in source
    assert manifest["n_tests"] == 3  # the 5-test round minus its 2 bad tests beats the banked 2
    assert manifest["retired_gold_fail"] == [{"name": "test_alpha.test_bad", "reasons": [{"id": "gold_fail"}]}]
    assert manifest["retired_weak"] == ["test_alpha.test_weak"]


def test_a_round_that_would_end_up_smaller_than_the_banked_suite_restores_it(tmp_path, monkeypatch):
    """Deletion must never ship something worse than the last wholly-clean round."""
    cfg = _salvage_cfg(tmp_path)
    banked = _module("test_a", "test_b", "test_c", "test_d")
    _drive_two_rounds(
        tmp_path,
        monkeypatch,
        modules=[banked, _module("test_p", "test_q", "test_r", "test_s", "test_t")],
        gold=[([], 4), ([f"eval.tests.test_alpha.test_{n}" for n in "pqrs"], 5)],
        lint=[[], []],
    )

    manifest = test_creator.create_tests(cfg)

    assert (cfg.test_src / "tests" / "test_alpha.py").read_text() == banked
    assert manifest["n_tests"] == 4 and manifest["retired_gold_fail"] == []


def test_the_docs_block_names_the_solver_documents_instead_of_pasting_them(tmp_path):
    """The shard is given the docs path and file list to read itself, not the document bodies —
    pasted docs push the prompt past the agent's observation clamp."""
    cfg = SimpleNamespace(task_id="acme__tool.abc1234", gold_dir=_gold_dir(tmp_path))
    (cfg.gold_dir / "docs" / "MANUAL.md").write_text("the body of the manual")

    block = test_creator._docs_block(cfg)

    assert "/workspace/docs/" in block
    assert "`MANUAL.md`" in block and "`README.md`" in block
    assert "the body of the manual" not in block


def test_a_missing_docs_directory_stops_the_tests_stage(tmp_path, monkeypatch):
    """The tests stage refuses to run without the solver documents the cleanroom stage renders."""
    cfg = _salvage_cfg(tmp_path)
    _drive_two_rounds(tmp_path, monkeypatch, modules=[], gold=[], lint=[])
    cfg.gold_dir = tmp_path / "never-built"

    with pytest.raises(RuntimeError, match="--start-at cleanroom"):
        test_creator.create_tests(cfg)

    (cfg.gold_dir / "docs").mkdir(parents=True)  # present but empty is the same failure
    with pytest.raises(RuntimeError, match="no solver documents"):
        test_creator.create_tests(cfg)


def _junit(results: dict) -> str:
    cases = "".join(
        f'<testcase classname="eval.tests.test_m" name="{n}">{"" if ok else "<failure/>"}</testcase>'
        for n, ok in results.items()
    )
    return f'<?xml version="1.0"?><testsuites><testsuite name="eval" tests="{len(results)}">{cases}</testsuite></testsuites>'


def test_a_test_that_disagrees_between_two_runs_is_reported_as_a_failure():
    """A test that passes one run and fails an identical rerun counts as a failure, inside the
    loop that can still send it back to the shard that wrote it."""
    from taskgen.authoring.test_creator import _failures_across_runs

    stdout = (
        f"build noise\n{JUNIT_SENTINEL}\n{_junit({'test_stable': True, 'test_flaky': True})}"
        f"\n{JUNIT_SENTINEL}\n{_junit({'test_stable': True, 'test_flaky': False})}"
    )

    failures, total = _failures_across_runs(stdout)

    assert total == 2
    assert [f for f in failures if "test_flaky" in f]
    assert not [f for f in failures if "test_stable" in f]


def test_a_suite_that_agrees_across_runs_has_no_failures():
    from taskgen.authoring.test_creator import _failures_across_runs

    xml = _junit({"test_a": True, "test_b": True})
    failures, total = _failures_across_runs(f"{JUNIT_SENTINEL}\n{xml}\n{JUNIT_SENTINEL}\n{xml}")

    assert (failures, total) == ([], 2)


def _judge_loop_cfg(tmp_path) -> SimpleNamespace:
    return SimpleNamespace(
        task_id="acme__tool.abc1234",
        builder_output="tool",
        repository="acme/tool",
        platform="linux/amd64",
        repo_dir=tmp_path / "repo",
        gold_dir=_gold_dir(tmp_path),
        test_src=tmp_path / "task" / "test-src",
        authoring=SimpleNamespace(
            model="test-model",
            cost_limit_per_stage=1.0,
            max_test_iterations=2,
            coverage_target=0.8,
            families_per_shard=1,  # one family per shard, so each behavior is its own shard
        ),
    )


def _drive_clean_round(tmp_path, monkeypatch, calls: list) -> None:
    """Stub every deterministic check clean so the loop reaches its first banked suite."""
    prompt_dir = tmp_path / "prompts"
    prompt_dir.mkdir()
    (prompt_dir / "test-creation.md").write_text("{families}\n{feedback}")
    families = [
        {"id": "alpha", "importance": "core", "description": "a", "evidence": "help"},
        {"id": "beta", "importance": "core", "description": "b", "evidence": "help"},
    ]
    monkeypatch.setattr(test_creator, "PROMPTS_DIR", prompt_dir)
    monkeypatch.setattr(repo_analysis, "load_analysis", lambda cfg: {"behaviors": families})
    monkeypatch.setattr(test_creator, "ensure_prepared_image", lambda cfg: "prepared")
    monkeypatch.setattr(test_creator, "_dummy_passes", lambda cfg, tests: [])
    monkeypatch.setattr(test_creator, "_lint", lambda tests: [])
    monkeypatch.setattr(test_creator, "measure", lambda cfg: None)
    monkeypatch.setattr(test_creator, "_run_suite_against_gold", lambda cfg: ([], 2))

    def fake_run_agent(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(
            files={p: "def test_x():\n    assert True\n" for p in kwargs["want_files"]},
            cost=0.1,
            record=lambda: {"stage": kwargs["stage"], "cost": 0.1},
        )

    monkeypatch.setattr(test_creator, "run_agent", fake_run_agent)


def test_no_model_verdict_can_retire_a_test_in_the_creator_loop(tmp_path, monkeypatch):
    """Only the gold run and the assertion linter, both deterministic, may retire a test; the
    cleanroom judge reports and is never called from this loop."""

    def explode(*a, **k):
        raise AssertionError("the creator loop called a judge")

    cfg = _judge_loop_cfg(tmp_path)
    calls = []
    _drive_clean_round(tmp_path, monkeypatch, calls)
    monkeypatch.setattr(judge_module, "judge_cleanroom", explode)

    manifest = test_creator.create_tests(cfg)

    assert manifest["converged"] and manifest["n_tests"] == 2
    assert not hasattr(judge_module, "judge"), "the tool-less judge is back"
    # Both rounds are ordinary growth rounds: nothing model-shaped steers or prunes them.
    stages = ["test_creator#1.1", "test_creator#1.2", "test_creator#2.1", "test_creator#2.2"]
    assert sorted(c["stage"] for c in calls) == stages


def test_a_growth_round_without_coverage_still_names_the_under_weighted_family(tmp_path, monkeypatch):
    """When line coverage is unavailable the importance split is the only steer left, so the
    shard owning the under-weighted family is told about it."""
    cfg = _judge_loop_cfg(tmp_path)
    calls = []
    _drive_clean_round(tmp_path, monkeypatch, calls)
    dead = SimpleNamespace(available=False, percent=0.0, hint=lambda *a: "coverage unavailable")
    monkeypatch.setattr(test_creator, "measure", lambda cfg: dead)

    def fake_run_agent(**kwargs):
        calls.append(kwargs)
        # alpha writes ten tests, beta one: two peers of equal importance, ten to one apart.
        files = {
            p: "".join(f"\ndef test_{i}():\n    assert True\n" for i in range(10 if "alpha" in p else 1))
            for p in kwargs["want_files"]
        }
        return SimpleNamespace(files=files, cost=0.1, record=lambda: {"stage": kwargs["stage"], "cost": 0.1})

    monkeypatch.setattr(test_creator, "run_agent", fake_run_agent)

    test_creator.create_tests(cfg)

    prompts = {c["stage"]: c["task"] for c in calls if c["stage"].startswith("test_creator#2")}
    assert "coverage unavailable" in prompts["test_creator#2.2"]
    assert "beta: 1 tests, tier target ~6" in prompts["test_creator#2.2"]
    assert "beta:" not in prompts["test_creator#2.1"]  # routed to the shard that owns it, and only that one


def test_a_finding_reaches_only_the_shard_that_owns_the_module_it_names():
    """`test_cli` is a substring of `test_cli_errors`: matching by substring sends the owner of
    `cli` into a repair round for a module it does not own and cannot edit."""
    from taskgen.authoring.test_creator import _shard_scope

    cli = [{"id": "cli"}]
    cli_errors = [{"id": "cli-errors"}]
    gold = ["eval.tests.test_cli_errors.test_unknown_flag"]
    lint = ["test_cli_errors.py: test_x: sole_returncode — every assertion only checks the exit status"]

    assert _shard_scope(cli, gold, lint) == ([], [])
    assert _shard_scope(cli_errors, gold, lint) == (gold, lint)
    # A failure naming no module is nobody's and everybody's; the caller then runs every shard.
    assert _shard_scope(cli, ["<suite did not run>"], []) == ([], [])


def test_a_clean_round_may_not_bank_a_smaller_suite_at_equal_coverage(tmp_path, monkeypatch):
    """A clean round may not replace the banked suite with a smaller one at equal coverage."""
    cfg = _salvage_cfg(tmp_path)
    banked = _module("test_a", "test_b", "test_c", "test_d")
    _drive_two_rounds(
        tmp_path,
        monkeypatch,
        modules=[banked, _module("test_p", "test_q")],
        gold=[([], 4), ([], 2)],
        lint=[[], []],
    )

    manifest = test_creator.create_tests(cfg)

    assert (cfg.test_src / "tests" / "test_alpha.py").read_text() == banked
    assert manifest["n_tests"] == 4
