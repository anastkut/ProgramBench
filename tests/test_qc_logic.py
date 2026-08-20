"""Unit tests for the pipeline's own decision logic, with no Docker and no network."""

import json
import os
import subprocess
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from programbench.utils import load_data

from taskgen import prune as prune_mod
from taskgen import qc
from taskgen.config import load_config
from taskgen.package_tests import GOLD_FAIL, read_branch, retire, write_branch


def _task(tmp_path: Path, behaviors: dict, tests: str) -> object:
    """A TaskConfig pointing at a throwaway task directory."""
    task_id = "acme__tool.abc1234"
    config = tmp_path / "task.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "task_id": task_id,
                "repository": "acme/tool",
                "commit": "abc1234" + "0" * 33,
                "language": "c",
                "platform": "linux/amd64",
                "difficulty": "hard",
                "gold": {"builder_output": "tool"},
                "tests": {"repeats": 3},
            }
        )
    )
    cfg = load_config(config, root=tmp_path)
    (cfg.test_src / "tests").mkdir(parents=True)
    (cfg.task_dir / "behaviors.yaml").write_text(yaml.safe_dump(behaviors))
    (cfg.test_src / "tests" / "test_tool.py").write_text(textwrap.dedent(tests))
    return cfg


GOOD_TESTS = """
    def test_alpha():
        r = run("a")
        assert r.stdout == "A\\n"

    def test_beta():
        r = run("b")
        assert r.stdout == "B\\n"
"""


def test_behaviors_current_accepts_a_complete_inventory(tmp_path):
    cfg = _task(
        tmp_path,
        {"behaviors": [{"id": "b1", "importance": "core", "evidence": ["probe:x"], "tests": ["t.a", "t.b"]}]},
        GOOD_TESTS,
    )
    qc.check_behaviors_current(cfg, ["t.a", "t.b"])  # does not raise


def test_behaviors_current_flags_unmapped_and_duplicated_tests(tmp_path):
    cfg = _task(
        tmp_path,
        {
            "behaviors": [
                {"id": "b1", "importance": "core", "evidence": ["probe:x"], "tests": ["t.a"]},
                {"id": "b2", "importance": "cli", "evidence": ["probe:y"], "tests": ["t.a", "t.ghost"]},
            ]
        },
        GOOD_TESTS,
    )
    with pytest.raises(RuntimeError) as exc:
        qc.check_behaviors_current(cfg, ["t.a", "t.b"])
    assert "t.b" in str(exc.value) and "t.a" in str(exc.value) and "t.ghost" in str(exc.value)


def test_behaviors_current_requires_evidence(tmp_path):
    cfg = _task(
        tmp_path, {"behaviors": [{"id": "b1", "importance": "core", "evidence": [], "tests": ["t.a"]}]}, GOOD_TESTS
    )
    with pytest.raises(RuntimeError, match="behaviors citing no evidence"):
        qc.check_behaviors_current(cfg, ["t.a"])


def test_assertion_quality_gate_blocks_on_findings(tmp_path):
    # Per-rule coverage lives in test_assertion_lint.py; this checks the gate wiring:
    # it reads test files, blocks on a finding, and surfaces it.
    cfg = _task(tmp_path, {"behaviors": []}, "def test_x():\n    r = run('a')\n    assert r.returncode == 0\n")
    gate = qc.gate_assertion_quality(cfg)
    assert not gate.ok
    assert gate.data["findings"] and any("sole_returncode" in f for f in gate.data["findings"])


def test_assertion_quality_gate_accepts_output_assertions(tmp_path):
    cfg = _task(tmp_path, {"behaviors": []}, GOOD_TESTS)
    gate = qc.gate_assertion_quality(cfg)
    assert gate.ok and not gate.data["findings"]


def _fam(bid: str, importance: str, n: int) -> dict:
    return {"id": bid, "importance": importance, "evidence": ["probe:x"], "tests": [f"{bid}.t{i}" for i in range(n)]}


def test_coverage_balance_names_the_starved_family_and_the_skewed_tier(tmp_path):
    """One core family at a fifth of its peers, and a cli tier at triple its 15% target."""
    families = [
        _fam("core-a", "core", 30),
        _fam("core-b", "core", 5),
        _fam("opt", "variant", 20),
        _fam("cli", "cli", 50),
    ]
    cfg = _task(tmp_path, {"behaviors": families}, GOOD_TESTS)
    gate = qc.gate_coverage_balance(cfg)
    assert gate.ok  # advisory: it reports and never blocks
    assert [f.split(":")[0] for f in gate.data["starved"]] == ["core-b"]
    assert "core-b: 5 tests" in gate.data["starved"][0]
    # variant sits 6 points off its target, well inside tolerance, so only the two skewed tiers list.
    assert gate.data["skewed_tiers"] == ["core 33% vs 60%", "cli 48% vs 15%"]


def test_coverage_balance_is_silent_on_a_suite_that_matches_the_target_split(tmp_path):
    """60/25/15 across three tiers, evenly spread inside each: nothing to report."""
    families = [
        _fam("core-a", "core", 30),
        _fam("core-b", "core", 30),
        _fam("opt", "variant", 25),
        _fam("cli", "cli", 15),
    ]
    cfg = _task(tmp_path, {"behaviors": families}, GOOD_TESTS)
    gate = qc.gate_coverage_balance(cfg)
    assert gate.data["starved"] == [] and gate.data["skewed_tiers"] == []
    assert gate.data["tier_shares"] == {"core": 0.6, "variant": 0.25, "cli": 0.15}


def test_a_families_quota_follows_its_tier_not_its_sibling_count():
    """Splitting a tier's share among its members cancels importance out: with the labels on the
    prompt's own 60/25/15 split, every tier's quota collapses to total/len(families) and a cli
    family outranks a variant one. The quota must scale with the tier alone."""
    families = [_fam(f"c{i}", "core", 10) for i in range(12)]
    families += [_fam(f"v{i}", "variant", 10) for i in range(5)]
    families += [_fam(f"l{i}", "cli", 10) for i in range(3)]
    starved, _ = qc.balance_findings(families, {f["id"]: 10 for f in families})
    assert starved == []  # every family is at 10; only the quotas differ
    # A starved family of each tier reports the quota its importance implies, strictly ordered.
    quotas = []
    for tier in ("core", "variant", "cli"):
        thin = [*families, _fam("thin", tier, 1)]
        found = qc.balance_findings(thin, {f["id"]: len(f["tests"]) for f in thin})[0]
        quotas.append(float(next(f for f in found if f.startswith("thin:")).rsplit("~", 1)[1]))
    assert quotas[0] > quotas[1] > quotas[2], f"core/variant/cli quotas not ordered: {quotas}"


def test_every_dummy_candidate_compiles_to_a_runnable_executable(tmp_path):
    """Each candidate is the body of a `compile.sh` the native Evaluator runs offline. If one
    fails to produce `./executable` the Evaluator reports a build error, the candidate scores
    zero for the wrong reason, and the prune silently stops removing free points."""
    for name, body in prune_mod.DUMMY_CANDIDATES.items():
        work = tmp_path / name
        work.mkdir()
        (work / "compile.sh").write_text(f"#!/bin/sh\nset -e\n{body}")
        subprocess.run(["sh", "compile.sh"], cwd=work, check=True, capture_output=True)
        exe = work / "executable"
        assert exe.exists() and os.access(exe, os.X_OK), name
        # It must actually run: a dummy that cannot execute is not a dummy, it is a build error.
        subprocess.run([str(exe), "--help"], capture_output=True, timeout=10)


# --- retirement: package drops tests, tests.json has to keep recording them ---------------


def _write_tests_json(cfg, active: list[str], ignored: list[dict]) -> None:
    cfg.task_dir.mkdir(parents=True, exist_ok=True)
    write_branch(cfg, "b0", active, ignored)


def test_retired_entries_match_the_shape_the_published_tasks_use():
    """`ignored_tests` is the harness's own field. Published ProgramBench tasks record a
    `reasons` list of tagged ids, and `load_data.get_ignored_tests` reads entries by name."""
    entry = retire("eval.tests.test_x.test_y", GOLD_FAIL)
    assert entry == {"name": "eval.tests.test_x.test_y", "reasons": [{"id": "gold_fail"}]}

    published = Path(load_data.__file__).parent.parent / "data" / "tasks"
    shapes = set()
    for tests_json in sorted(published.glob("*/tests.json")):
        for branch in json.loads(tests_json.read_text())["branches"].values():
            for ignored in branch["ignored_tests"]:
                shapes.add(frozenset(ignored) - {"name"})
    assert shapes, "no published task carries ignored_tests; the shape check proves nothing"
    assert all("reasons" in shape for shape in shapes), sorted(shapes)


def test_the_prune_retires_every_test_a_dummy_passes(tmp_path, monkeypatch):
    """The paper's terminal step: a test a no-op program passes is a free point, and no
    static rule can see it — only running the dummy can."""
    cfg = _task(tmp_path, {"behaviors": []}, GOOD_TESTS)
    _write_tests_json(cfg, ["t.real", "t.free", "t.alsofree"], [retire("t.dead", GOLD_FAIL)])
    passes = {"noop": ["t.free"], "argument-echo": ["t.alsofree"], "help-only": []}
    monkeypatch.setattr(prune_mod, "_dummy_archive", lambda body, dest: dest)
    monkeypatch.setattr(
        prune_mod,
        "evaluate_archive",
        # A real run reports every test, passed or not; an empty list means the suite never ran.
        lambda cfg, archive, out: SimpleNamespace(
            score=0.0,
            error_code=None,
            test_results=[
                SimpleNamespace(
                    name=n,
                    is_resolved=n in passes[archive.name.removeprefix("dummy-").removesuffix(".tar.gz")],
                )
                for n in ("t.real", "t.free", "t.alsofree")
            ],
        ),
    )

    manifest = prune_mod.prune_dummy_passing(cfg)

    assert manifest["n_pruned"] == 2 and manifest["n_after"] == 1
    _, record = read_branch(cfg)
    assert record["tests"] == ["t.real"]
    # The earlier gold_fail retirement survives; a prune must not erase what package recorded.
    assert {e["name"]: e["reasons"][0]["id"] for e in record["ignored_tests"]} == {
        "t.dead": GOLD_FAIL,
        "t.free": prune_mod.DUMMY_PASS,
        "t.alsofree": prune_mod.DUMMY_PASS,
    }


def test_the_prune_refuses_a_suite_a_dummy_passes_entirely(tmp_path, monkeypatch):
    cfg = _task(tmp_path, {"behaviors": []}, GOOD_TESTS)
    _write_tests_json(cfg, ["t.a", "t.b"], [])
    monkeypatch.setattr(prune_mod, "_dummy_archive", lambda body, dest: dest)
    monkeypatch.setattr(
        prune_mod,
        "evaluate_archive",
        lambda cfg, archive, out: SimpleNamespace(
            score=1.0,
            error_code=None,
            test_results=[SimpleNamespace(name=n, is_resolved=True) for n in ("t.a", "t.b")],
        ),
    )

    with pytest.raises(RuntimeError, match="measures nothing"):
        prune_mod.prune_dummy_passing(cfg)
