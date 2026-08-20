"""Fail loudly if the pinned harness contracts change.

Every assertion here mirrors something the pipeline depends on. If ProgramBench or
mini-SWE-agent is bumped and one of these fails, the pipeline is already broken — this
suite says exactly where, without needing Docker or a model.
"""

import inspect
import json
from importlib.metadata import distribution

import pytest

from taskgen.config import CLEANROOM_TAG, PINS


def _installed_commit(package: str) -> str:
    direct = json.loads(distribution(package).read_text("direct_url.json") or "{}")
    return direct.get("vcs_info", {}).get("commit_id", "")


def test_installed_versions_match_the_pins():
    assert _installed_commit("programbench") == PINS["programbench_commit"]
    assert _installed_commit("mini-swe-agent") == PINS["mini_swe_agent_commit"]


def test_evaluator_accepts_the_arguments_we_pass():
    from programbench.eval.eval import Evaluator

    params = set(inspect.signature(Evaluator.__init__).parameters)
    assert {
        "tests_branches",
        "tests_by_branch",
        "ignored_tests",
        "image_name",
        "solution_branch",
        "submission_archive",
        "blob_dir",
        "remove_hashes",
        "image_tag",
        "instance_id",
        "docker_cpus",
    } <= params


def test_cleanroom_tag_matches_the_evaluator_default():
    from programbench.eval.eval import Evaluator

    assert inspect.signature(Evaluator.__init__).parameters["image_tag"].default == CLEANROOM_TAG


def test_evaluation_result_scores_per_active_test():
    from programbench.eval.eval import parse_test_results

    xml = """<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="3">
    <testcase classname="eval.tests.test_x" name="test_a" time="0.1"/>
    <testcase classname="eval.tests.test_x" name="test_b" time="0.1"><failure message="boom"/></testcase>
    <testcase classname="eval.tests.test_x" name="test_c" time="0.1"><error message="bang"/></testcase>
    </testsuite></testsuites>"""
    result = parse_test_results(xml, branch="abc123456789")
    assert [t.name for t in result.test_results] == [
        "eval.tests.test_x.test_a",
        "eval.tests.test_x.test_b",
        "eval.tests.test_x.test_c",
    ]
    assert result.n_resolved == 1
    assert result.score == pytest.approx(1 / 3)
    assert result.test_results[0].full_name == "abc123456789/eval.tests.test_x.test_a"


def test_empty_results_are_an_error_not_a_zero_score():
    from programbench.eval.eval import parse_test_results
    from programbench.exceptions import EmptyTestResultError

    with pytest.raises(EmptyTestResultError):
        parse_test_results("", branch="abc123456789")


def test_image_name_encodes_the_instance_id():
    from programbench.constants import image_name_from_instance_id

    assert image_name_from_instance_id("sqlite__sqldiff.92a6c5c") == "programbench/sqlite_1776_sqldiff.92a6c5c"


def test_loader_reads_our_task_directories():
    """The loader must work on our tasks dir. It may be empty before `taskgen create`
    runs; any task present must be well-formed."""
    from programbench.utils.load_data import get_active_branches, load_all_instances

    from taskgen.config import TASKS_DIR

    instances = {i["instance_id"]: i for i in load_all_instances(TASKS_DIR)}
    for instance in instances.values():
        assert get_active_branches(instance), f"{instance['instance_id']} has no active branch"
        assert instance["image_name"].startswith("programbench/")
        assert instance["eval_clean_hashes"]


def test_local_repos_are_used_by_published_tasks_only_where_intended():
    """sqlite is a paper repo (a different binary from the published task); mvdan/sh is not."""
    from programbench.constants import TASKS_DIR as PACKAGED
    from programbench.utils.load_data import load_all_instances

    repos = {i["repository"] for i in load_all_instances(PACKAGED, include_tests=False)}
    assert "sqlite/sqlite" in repos
    assert "mvdan/sh" not in repos


def test_mini_swe_agent_default_agent_entry_point():
    """The construction wrapper (authoring/agent.py) drives mini-SWE-agent's generic
    DefaultAgent; guard the constructor + run contract it depends on."""
    from minisweagent.agents.default import DefaultAgent

    params = list(inspect.signature(DefaultAgent.__init__).parameters)
    assert params[:3] == ["self", "model", "env"]
    assert "run" in dir(DefaultAgent)


def test_evaluate_archive_scopes_results_the_way_the_harness_does():
    """`EvaluationResult` includes ignored tests by default, so `run()` must be followed by
    `.for_branches(...).without_ignored(...)` or a retired test still counts toward the score."""
    import inspect

    from taskgen import evaluate

    source = inspect.getsource(evaluate.evaluate_archive)
    assert ".for_branches(" in source and ".without_ignored(" in source
    assert "ignored_tests=" in source, "the Evaluator's own completeness checks need it too"


def test_ignored_tests_are_excluded_from_the_score():
    """Ignored tests are dropped from the score by the harness's own `without_ignored`."""
    from programbench.eval.eval import EvaluationResult, TestResult

    results = [
        TestResult(name="t.keep", branch="b", status="passed", extra={}),
        TestResult(name="t.retired", branch="b", status="failure", extra={}),
    ]
    full = EvaluationResult(test_results=results, test_branches=["b"])
    assert full.score == 0.5
    assert full.without_ignored({"b/t.retired"}).score == 1.0
