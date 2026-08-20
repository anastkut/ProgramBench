"""Regression tests for the rollout limits and what counts as a scored run."""

import json

import pytest

from taskgen import rollout


def test_the_agent_stops_before_its_container_does():
    """process_instance copies the submission out in a `finally`; an agent still running when
    the container's `sleep` exits loses the run it just paid for."""
    assert rollout.CONTAINER_TIMEOUT.endswith("s")
    assert int(rollout.CONTAINER_TIMEOUT[:-1]) > rollout.WALL_TIME_LIMIT_SECONDS


@pytest.mark.parametrize("api_calls,void", [(0, True), (7, False)])
def test_a_run_that_never_called_the_model_is_not_a_result(api_calls, void):
    """It submits the untouched workspace, which scores 0% exactly like a solver that tried and
    failed. Counting it measures the provider; the report declines it and the loop rolls it again."""
    assert rollout.is_void({"exit_status": "APIError", "model_stats": {"api_calls": api_calls}}) is void


def test_a_rollout_with_no_trajectory_at_all_is_void():
    assert rollout.is_void({})


@pytest.mark.parametrize(
    "exit_status,unfinished",
    [("Submitted", False), ("LimitsExceeded", False), ("TimeExceeded", False), ("RepeatedFormatError", False)]
    + [(None, True), ("", True), ("APIError", True), ("KeyboardInterrupt", True)],
)
def test_a_run_that_stopped_before_submitting_is_not_a_result(exit_status, unfinished):
    """`process_instance` copies the workspace out in a `finally`, so an interrupted run leaves an
    archive indistinguishable from a finished one — but what is in it is whatever was mid-command."""
    info = {"exit_status": exit_status, "model_stats": {"api_calls": 40}}
    assert rollout.is_unfinished(info) is unfinished
    assert not rollout.is_void(info)  # it reached the model, so the narrower check cannot see it


def test_a_void_or_interrupted_trial_is_rolled_again_rather_than_resumed_past(tmp_path, monkeypatch):
    """Its archive exists, so the resume check would otherwise bank the provider's bad day — or a
    Ctrl-C the run banner calls safe — as a 0% trial forever."""
    trials = (
        ("trial-1", {"model_stats": {"api_calls": 0}}),  # void: never reached the model
        ("trial-2", {"exit_status": "Submitted", "model_stats": {"api_calls": 5}}),  # finished
        ("trial-3", {"exit_status": None, "model_stats": {"api_calls": 40}}),  # interrupted mid-run
    )
    for trial, info in trials:
        d = tmp_path / trial / "task"
        d.mkdir(parents=True)
        (d / "submission.tar.gz").write_bytes(b"x")
        (d / "task.traj.json").write_text(json.dumps({"info": info}))
    from minisweagent.run.benchmarks import programbench as runner

    ran = []
    monkeypatch.setattr(runner, "process_instance", lambda instance, out, config, progress: ran.append(out.name))
    monkeypatch.setattr(rollout.docker_run, "remove_containers", lambda **k: 0)

    rollout._run_trials([{"instance_id": "task", "image_name": "img"}], {"agent": {"cost_limit": 3.0}}, tmp_path, 3)

    assert ran == ["trial-1", "trial-3"]  # trial-2 submitted and is left alone


def test_a_re_rolled_trial_does_not_inherit_the_verdict_scored_from_its_old_submission(tmp_path, monkeypatch):
    """`collect` re-scores on a changed branch, not a changed archive, so a stale eval.json left
    beside a fresh submission is reported as this run's result."""
    d = tmp_path / "trial-1" / "task"
    d.mkdir(parents=True)
    (d / "submission.tar.gz").write_bytes(b"x")
    (d / "task.traj.json").write_text(json.dumps({"info": {"exit_status": None, "model_stats": {"api_calls": 40}}}))
    (d / "task.eval.json").write_text('{"test_results": []}')
    from minisweagent.run.benchmarks import programbench as runner

    monkeypatch.setattr(runner, "process_instance", lambda instance, out, config, progress: None)
    monkeypatch.setattr(rollout.docker_run, "remove_containers", lambda **k: 0)

    rollout._run_trials([{"instance_id": "task", "image_name": "img"}], {"agent": {"cost_limit": 3.0}}, tmp_path, 1)

    assert not (d / "task.eval.json").exists()


def test_an_interrupted_run_says_so_in_the_progress_line():
    """It is not void — it made 40 calls — so the void banner cannot be what names it."""
    interrupted = {"exit_status": None, "model_stats": {"api_calls": 40, "instance_cost": 1.1}}
    assert "UNFINISHED" in rollout._outcome(interrupted, 3.0)
    assert "UNFINISHED" not in rollout._outcome({"exit_status": "Submitted", "model_stats": {"api_calls": 40}})


def test_the_overrides_reach_the_config_the_harness_builds(monkeypatch, tmp_path):
    """Every limit the paper leaves unbounded has to be overridden, including the wall clock."""
    from minisweagent.config import get_config_from_spec
    from minisweagent.run.benchmarks import programbench as runner

    config = get_config_from_spec(str(runner.DEFAULT_CONFIG_FILE))
    captured = {}

    monkeypatch.setattr(rollout, "_run_trials", lambda instances, cfg, runs, trials: captured.update(cfg) or [])
    monkeypatch.setattr(
        "programbench.utils.load_data.load_all_instances",
        lambda *a, **k: [{"instance_id": "t", "image_name": "img"}],
    )
    monkeypatch.setattr(rollout.docker_run, "remove_containers", lambda **k: 0)
    monkeypatch.setattr(rollout.docker_run, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    monkeypatch.setattr(rollout, "remove_image", lambda *a, **k: None, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "x")

    rollout.rollout("gemini/gemini-3.5-flash", trials=1, cost_limit=2.5)

    agent = captured["agent"]
    assert agent["cost_limit"] == 2.5
    assert agent["step_limit"] == rollout.DEFAULT_STEP_LIMIT
    assert agent["wall_time_limit_seconds"] == rollout.WALL_TIME_LIMIT_SECONDS
    assert config["agent"]["wall_time_limit_seconds"] > rollout.WALL_TIME_LIMIT_SECONDS  # the paper's 6h default


def test_a_cost_bound_run_says_so():
    """The solver is warned as the step limit nears and can get its program compiling; nothing
    warns it about cost, so a cost-bound run is cut off mid-command and must not read as normal."""
    cut_off = {"exit_status": "LimitsExceeded", "model_stats": {"api_calls": 72, "instance_cost": 2.0}}
    assert "CUT OFF BY COST" in rollout._outcome(cut_off, 2.0)
    assert "CUT OFF BY COST" not in rollout._outcome(cut_off, 3.5)  # the step limit ended it


def test_an_anthropic_solver_caches_its_growing_prefix(monkeypatch):
    """A solver's context only grows, so an uncached run re-sends the whole prefix every turn and
    costs a multiple of a cached one. Gemini goes through its own transport and takes no breakpoint.
    """
    captured = {}

    monkeypatch.setattr(rollout, "_run_trials", lambda instances, cfg, runs, trials: captured.update(cfg) or [])
    monkeypatch.setattr(
        "programbench.utils.load_data.load_all_instances",
        lambda *a, **k: [{"instance_id": "t", "image_name": "img"}],
    )
    monkeypatch.setattr(rollout.docker_run, "remove_containers", lambda **k: 0)
    monkeypatch.setattr(rollout.docker_run, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    monkeypatch.setattr(rollout, "remove_image", lambda *a, **k: None, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")

    rollout.rollout("anthropic/claude-sonnet-5", trials=1, cost_limit=1.0)
    assert captured["model"]["set_cache_control"] == "default_end"

    captured.clear()
    rollout.rollout("gemini/gemini-3.5-flash", trials=1, cost_limit=1.0)
    assert "set_cache_control" not in captured["model"]


def test_a_run_stops_when_its_container_disappears(monkeypatch):
    """`docker exec` into a container that is gone returns a plain non-zero result, which the
    agent would otherwise burn its remaining steps retrying as a failed command."""
    from minisweagent.environments.docker import DockerEnvironment

    from taskgen.solver_env import ContainerGone, GuardedDockerEnvironment

    env = object.__new__(GuardedDockerEnvironment)
    env.container_id = "e0e8665ea29c07c5"
    replies = iter(
        [
            {"output": "fatal: not a git repository", "returncode": 128, "exception_info": ""},
            {"output": "Error response from daemon: No such container: e0e8665", "returncode": 1, "exception_info": ""},
        ]
    )
    monkeypatch.setattr(DockerEnvironment, "execute", lambda self, action, cwd="", *, timeout=None: next(replies))

    assert env.execute({"command": "git status"})["returncode"] == 128  # a real command failure passes through
    with pytest.raises(ContainerGone):
        env.execute({"command": "ls"})
    env.container_id = None  # `__del__` shells out to `docker rm -f` on whatever id it finds


def test_the_solver_environment_is_the_guarded_one(monkeypatch):
    """The guard only helps if `process_instance` builds it; it reads the class off the config."""
    from minisweagent.environments import get_environment_class

    captured = {}
    monkeypatch.setattr(rollout, "_run_trials", lambda instances, cfg, runs, trials: captured.update(cfg) or [])
    monkeypatch.setattr(
        "programbench.utils.load_data.load_all_instances",
        lambda *a, **k: [{"instance_id": "t", "image_name": "img"}],
    )
    monkeypatch.setattr(rollout.docker_run, "remove_containers", lambda **k: 0)
    monkeypatch.setattr(rollout.docker_run, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    monkeypatch.setenv("GEMINI_API_KEY", "x")

    rollout.rollout("gemini/gemini-3.5-flash", trials=1, cost_limit=1.0)
    from taskgen.solver_env import GuardedDockerEnvironment

    assert get_environment_class(captured["environment"]["environment_class"]) is GuardedDockerEnvironment
