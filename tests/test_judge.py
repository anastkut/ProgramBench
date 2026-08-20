"""Regression tests for the advisory judge: what it counts, and what it caches."""

import json
import re
from types import SimpleNamespace

from taskgen import judge as judge_module
from taskgen.authoring.agent import AgentRun

VERDICT = "/home/agent/review/verdict.json"


def _cfg(tmp_path) -> SimpleNamespace:
    cfg = SimpleNamespace(
        task_id="acme__tool.abc1234",
        platform="linux/amd64",
        image_ref="programbench/acme_tool.abc1234:task_cleanroom_v6",
        repo_dir=tmp_path / "repo",
        test_src=tmp_path / "task" / "test-src",
        qc_dir=tmp_path / "qc",
    )
    (cfg.test_src / "tests").mkdir(parents=True)
    return cfg


def test_a_family_that_produced_no_verdict_is_not_counted_as_clean(tmp_path, monkeypatch):
    """A per-family cap, a step limit or an agent that submits early leaves verdict.json unwritten.
    Counting that family among the reviewed ones reports "0 flagged" over tests nobody read."""
    cfg = _cfg(tmp_path)
    behaviors = [
        {"id": "alpha", "importance": "core", "description": "a", "evidence": "help"},
        {"id": "beta", "importance": "cli", "description": "b", "evidence": "help"},
    ]
    for fam in ("alpha", "beta"):
        (cfg.test_src / "tests" / f"test_{fam}.py").write_text("def test_x():\n    assert True\n")
    replies = {
        "alpha": "",  # hit its cap, wrote nothing
        "beta": json.dumps({"tests": [{"name": "test_x", "fair": True, "prescriptive": False, "note": ""}]}),
    }
    monkeypatch.setattr(judge_module, "load_analysis", lambda _: {"behaviors": behaviors})
    monkeypatch.setattr(judge_module, "_judge_image", lambda cfg, module, workdir, digest: "judge-image")
    monkeypatch.setattr(judge_module.docker_run, "image_digest", lambda ref: "sha256:base")
    monkeypatch.setattr(
        "taskgen.authoring.agent.run_agent",
        lambda **kw: AgentRun(
            stage=kw["stage"],
            exit_status="exit_cost_limit" if kw["stage"].endswith("alpha") else "submitted",
            cost=0.5,
            n_calls=3,
            files={VERDICT: replies["alpha" if kw["stage"].endswith("alpha") else "beta"]},
            model=kw["model_name"],
            run_at="now",
            trajectory_path=kw["trajectory_path"],
        ),
    )

    report = judge_module.judge_cleanroom(cfg, "stub/judge")

    assert report["no_verdict"] == ["alpha"]
    assert report["n_families"] == 1  # beta only; alpha reviewed nothing
    assert report["n_reviewed"] == 1
    assert "exit_cost_limit" in report["verdicts"][0]["error"]
    assert json.loads((cfg.qc_dir / "judge.json").read_text())["no_verdict"] == ["alpha"]


def test_the_judge_image_tag_tracks_the_module_and_the_base_image(tmp_path, monkeypatch):
    """The cached image bakes both, so a tag that names neither judges an edited module in its
    old form, and reads the old /workspace/docs after the cleanroom is rebuilt."""
    cfg = _cfg(tmp_path)
    module = cfg.test_src / "tests" / "test_alpha.py"
    module.write_text("def test_x():\n    assert True\n")
    monkeypatch.setattr(judge_module.docker_run, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stdout=""))
    monkeypatch.setattr(judge_module.docker_run, "build_image", lambda *a, **kw: None)

    first = judge_module._judge_image(cfg, module, "/home/agent/review", "sha256:aaa")
    again = judge_module._judge_image(cfg, module, "/home/agent/review", "sha256:aaa")
    rebuilt_base = judge_module._judge_image(cfg, module, "/home/agent/review", "sha256:bbb")
    module.write_text("def test_x():\n    assert False\n")
    edited = judge_module._judge_image(cfg, module, "/home/agent/review", "sha256:aaa")

    assert first == again  # unchanged inputs still hit the cache
    assert len({first, rebuilt_base, edited}) == 3
    for tag in (first, rebuilt_base, edited):
        repository, _, version = tag.partition(":")
        assert repository == f"taskgen-judge/{cfg.task_id}"  # `taskgen clean` filters on this
        assert re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,127}", version)

def test_a_malformed_tests_field_costs_one_family_not_the_sweep(tmp_path, monkeypatch):
    """A reply whose `tests` are names instead of objects fails that one family; the families
    already reviewed still count."""
    cfg = _cfg(tmp_path)
    behaviors = [
        {"id": "alpha", "importance": "core", "description": "a", "evidence": "help"},
        {"id": "beta", "importance": "cli", "description": "b", "evidence": "help"},
    ]
    for fam in ("alpha", "beta"):
        (cfg.test_src / "tests" / f"test_{fam}.py").write_text("def test_x():\n    assert True\n")
    replies = {
        "alpha": json.dumps({"evidence_resolves": True, "tests": ["test_x"]}),  # names, not objects
        "beta": json.dumps(
            {"evidence_resolves": True, "tests": [{"name": "test_x", "fair": False, "note": "undocumented"}]}
        ),
    }
    monkeypatch.setattr(judge_module, "load_analysis", lambda _: {"behaviors": behaviors})
    monkeypatch.setattr(judge_module, "_judge_image", lambda cfg, module, workdir, digest: "judge-image")
    monkeypatch.setattr(judge_module.docker_run, "image_digest", lambda ref: "sha256:base")
    monkeypatch.setattr(
        "taskgen.authoring.agent.run_agent",
        lambda **kw: AgentRun(
            stage=kw["stage"],
            exit_status="submitted",
            cost=0.5,
            n_calls=3,
            files={VERDICT: replies["alpha" if kw["stage"].endswith("alpha") else "beta"]},
            model=kw["model_name"],
            run_at="now",
            trajectory_path=kw["trajectory_path"],
        ),
    )

    report = judge_module.judge_cleanroom(cfg, "stub/judge")

    assert report["no_verdict"] == ["alpha"]
    assert "not a list of objects" in report["verdicts"][0]["error"]
    assert report["n_flagged"] == 1  # beta's finding survived alpha's malformed reply
    assert report["families_requested"] == "all"


def test_each_family_is_recorded_as_it_finishes(tmp_path, monkeypatch):
    """A sweep that dies partway must not lose the verdicts already paid for."""
    cfg = _cfg(tmp_path)
    behaviors = [{"id": f, "importance": "core", "description": "d", "evidence": "help"} for f in ("alpha", "beta")]
    for fam in ("alpha", "beta"):
        (cfg.test_src / "tests" / f"test_{fam}.py").write_text("def test_x():\n    assert True\n")
    monkeypatch.setattr(judge_module, "load_analysis", lambda _: {"behaviors": behaviors})
    monkeypatch.setattr(judge_module, "_judge_image", lambda cfg, module, workdir, digest: "judge-image")
    monkeypatch.setattr(judge_module.docker_run, "image_digest", lambda ref: "sha256:base")

    def run(**kw):
        if kw["stage"].endswith("beta"):
            raise RuntimeError("docker died")
        return AgentRun(
            stage=kw["stage"],
            exit_status="submitted",
            cost=0.5,
            n_calls=3,
            files={VERDICT: json.dumps({"evidence_resolves": True, "tests": [{"name": "test_x", "fair": True}]})},
            model=kw["model_name"],
            run_at="now",
            trajectory_path=kw["trajectory_path"],
        )

    monkeypatch.setattr("taskgen.authoring.agent.run_agent", run)

    try:
        judge_module.judge_cleanroom(cfg, "stub/judge")
    except RuntimeError:
        pass

    saved = json.loads((cfg.qc_dir / "judge.json").read_text())
    assert saved["n_families"] == 1 and saved["cost"] == 0.5
