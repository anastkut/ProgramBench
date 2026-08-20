"""Coverage measurement and collector regressions."""

from types import SimpleNamespace

import pytest

from taskgen.authoring import coverage


def test_measure_reads_the_json_line_the_task_coverage_script_prints(monkeypatch, tmp_path):
    """The script is authored per repo, so the only contract is the one JSON line. It is
    parsed out of surrounding build noise and re-ranked, because `hint` deals regions
    round-robin and an unsorted list would give each shard arbitrary ones."""
    captured = {}

    def fake_run(cfg, collect_env, after):
        captured["after"] = after
        return (
            "compiling...\ngcov: nothing to do\n"
            '{"percent": 71.7, "uncovered": [["tool/sqldiff.c:10-20", 11], '
            '["tool/sqldiff.c:80-99", 20], ["tool/sqldiff.c:5-5", 0]]}\n',
            "",
        )

    monkeypatch.setattr(coverage, "_run", fake_run)
    report = coverage.measure(SimpleNamespace())

    assert report.available
    assert report.percent == 71.7
    # Ranked most-uncovered first, and zero-line regions dropped.
    assert report.uncovered_files == [("tool/sqldiff.c:80-99", 20), ("tool/sqldiff.c:10-20", 11)]
    # No language name appears anywhere in what we ask the container to do.
    assert coverage.COVERAGE_SCRIPT in captured["after"]
    assert "gcov" not in captured["after"] and "covdata" not in captured["after"]


def test_coverage_hint_deals_disjoint_regions_to_each_shard():
    regions = [(f"f.c:{i}-{i}", 10 - i) for i in range(6)]
    report = coverage.CoverageReport(True, 50.0, regions)

    dealt = [report.hint(shard=k, shards=3) for k in range(3)]
    owned = [{r for r, _ in regions if r in text} for text in dealt]

    # every region is owned by exactly one shard, and together they cover all of them
    assert set.union(*owned) == {r for r, _ in regions}
    for a in range(3):
        for b in range(a + 1, 3):
            assert not owned[a] & owned[b]


def test_measure_reports_unavailable_when_the_task_ships_no_coverage_script(monkeypatch, tmp_path):
    """A repo whose build agent produced no `taskgen-coverage.sh` has nothing to run, and the
    container says so by name. That must degrade to the fixed-iteration fallback, not crash."""
    monkeypatch.setattr(
        coverage, "_run", lambda cfg, collect_env, after: (f"{coverage.NO_SCRIPT}\n", "")
    )

    report = coverage.measure(SimpleNamespace())

    assert not report.available
    assert report.percent == 0.0
    assert "coverage unavailable" in report.hint()


def test_a_recipe_that_measures_nothing_is_an_error_not_a_shrug(monkeypatch):
    """A recipe whose counters never reach the script reports 0.0 forever, which is
    indistinguishable from a task that ships no recipe at all, so it must raise."""
    monkeypatch.setattr(
        coverage, "_run", lambda cfg, collect_env, after: ("merged.profdata: no such file\n", "")
    )

    with pytest.raises(coverage.CoverageBroken):
        coverage.measure(SimpleNamespace())


def test_every_instrumented_toolchain_is_told_where_to_drop_its_counters(monkeypatch):
    """An instrumented binary writes counters relative to its own cwd unless the toolchain's
    env var names a directory, so every toolchain must be handed one."""
    seen = {}
    monkeypatch.setattr(
        coverage,
        "_run",
        lambda cfg, collect_env, after: seen.update(env=collect_env, after=after) or (f"{coverage.NO_SCRIPT}", ""),
    )

    coverage.measure(SimpleNamespace())

    assert "GOCOVERDIR=/cov" in seen["env"]  # Go
    assert "LLVM_PROFILE_FILE=/cov/%p-%m.profraw" in seen["env"]  # Rust and clang


def test_coverage_drives_the_same_runner_the_evaluator_does(monkeypatch, tmp_path):
    """Coverage steers every shard's next round, so it must run the suite through `eval/run.sh`
    for the rootdir, import mode and per-test timeout a graded run uses."""
    captured = {}
    monkeypatch.setattr(coverage, "ensure_prepared_image", lambda cfg: "img")
    monkeypatch.setattr(coverage, "stage_branch", lambda cfg, dest: dest)

    def fake_exec(image, command, *, platform, inputs, timeout):
        captured["command"] = command
        captured["inputs"] = inputs
        return SimpleNamespace(stdout="", stderr="")

    monkeypatch.setattr(coverage.docker_run, "exec_with_inputs", fake_exec)

    coverage._run(SimpleNamespace(platform="linux/amd64"), "", "true")

    assert "eval/run.sh" in captured["command"]
    assert "python3 -m pytest" not in captured["command"]
    # Staged as the branch the packager ships, at the path run.sh expects to find itself in.
    assert captured["inputs"][0][1] == "/workspace/eval"


def test_a_rust_coverage_build_installs_the_tools_that_read_its_counters(monkeypatch, tmp_path):
    """`-C instrument-coverage` writes counters only llvm-profdata can merge, and rustup ships it
    as an opt-in component, so the coverage build has to add it first."""
    from taskgen.authoring import images

    ran: list[str] = []
    monkeypatch.setattr(
        images.docker_run,
        "run",
        lambda args, **k: ran.append(" ".join(str(a) for a in args))
        or type("P", (), {"stdout": "cid", "returncode": 1})(),
    )
    monkeypatch.setattr(images, "ensure_toolchain_image", lambda platform: "toolchain")
    monkeypatch.setattr(images, "gold_docs", lambda cfg: tmp_path)
    monkeypatch.setattr(images, "prepared_tag", lambda cfg, docs: "prepared:test")
    monkeypatch.setattr(images, "copy_into", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(images.docker_run, "copy_into", lambda *a, **k: None)
    monkeypatch.setattr(images, "_record_examples", lambda cid, cfg: None)
    build = tmp_path / "repo" / "build"
    build.mkdir(parents=True)
    (build / "build.sh").write_text("true")
    (build / "build-coverage.sh").write_text("true")
    cfg = SimpleNamespace(
        repo_dir=tmp_path / "repo", checkout=tmp_path / "src", platform="linux/amd64", task_id="t"
    )

    images.ensure_prepared_image(cfg)

    build_step = next(c for c in ran if "chmod +x build.sh" in c)
    assert "rustup component add llvm-tools" in build_step
    assert build_step.index("rustup") < build_step.index("./build-coverage.sh")  # installed first
