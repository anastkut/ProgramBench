"""Regression tests for the prepared image the whole test-creator loop runs inside."""

from types import SimpleNamespace

from taskgen.authoring import images as images_module


def test_gold_binary_is_installed_before_the_coverage_build_runs(tmp_path, monkeypatch):
    """A coverage recipe may clean and rebuild in place, which leaves nothing to install and
    would give the loop an image with no reference binary at all."""
    docs = tmp_path / "gold" / "docs"
    docs.mkdir(parents=True)
    (docs / "help.txt").write_text("usage\n")
    build = tmp_path / "repo" / "build"
    build.mkdir(parents=True)
    for name in ("build.sh", "build-coverage.sh", "taskgen-coverage.sh"):
        (build / name).write_text(f"# {name}\n")
    cfg = SimpleNamespace(
        task_id="owner__prog.abc1234",
        platform="linux/amd64",
        gold_dir=tmp_path / "gold",
        repo_dir=tmp_path / "repo",
        checkout=tmp_path / "repo" / "checkout",
    )
    commands = []

    def fake_run(args, **kwargs):
        if args[0] == "image":
            return SimpleNamespace(returncode=1, stdout="")
        if args[0] == "exec":
            commands.append(args[-1])
        return SimpleNamespace(returncode=0, stdout="container-id")

    monkeypatch.setattr(images_module.docker_run, "run", fake_run)
    monkeypatch.setattr(images_module.docker_run, "copy_into", lambda *a, **k: None)
    monkeypatch.setattr(images_module, "ensure_toolchain_image", lambda platform: "toolchain")

    images_module.ensure_prepared_image(cfg)

    build_cmd = next(c for c in commands if "build.sh" in c)
    assert build_cmd.index(images_module.WORKSPACE_EXECUTABLE) < build_cmd.index("build-coverage.sh")
