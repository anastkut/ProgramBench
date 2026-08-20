"""Config generation from a repo URL. Network (git ls-remote) is stubbed."""

from taskgen import config as cfgmod
from taskgen.config import generate_config, load_config

FULL_SHA = "2f3f5e36d9b0f8f14c998d50aa20a28832205ae8"


def _stub_resolve(monkeypatch, sha=FULL_SHA):
    monkeypatch.setattr(cfgmod, "resolve_commit", lambda url, ref: sha)


def test_generates_a_loadable_config(tmp_path, monkeypatch):
    _stub_resolve(monkeypatch)
    monkeypatch.setattr(cfgmod, "REPO_ROOT", tmp_path)
    path = generate_config("https://github.com/mvdan/sh", ref="v3.13.1", binary="shfmt")
    assert path == tmp_path / "configs" / "mvdan-shfmt.yaml"
    cfg = load_config(path, root=tmp_path)
    assert cfg.task_id == f"mvdan__shfmt.{FULL_SHA[:7]}"
    assert cfg.repository == "mvdan/sh"
    assert cfg.commit == FULL_SHA
    assert cfg.builder_output == "shfmt"
    assert cfg.authoring.model == cfgmod.DEFAULT_MODEL
    assert cfg.authoring.coverage_target == 0.8


def test_task_id_uses_commit_prefix(tmp_path, monkeypatch):
    _stub_resolve(monkeypatch, "abcdef1234567890abcdef1234567890abcdef12")
    monkeypatch.setattr(cfgmod, "REPO_ROOT", tmp_path)
    cfg = load_config(generate_config("https://github.com/o/r.git"), root=tmp_path)
    assert cfg.task_id.endswith(".abcdef1")
    assert cfg.builder_output == "r"  # defaults to repo name


def test_binary_distinguishes_tasks_from_the_same_repo(tmp_path, monkeypatch):
    _stub_resolve(monkeypatch)
    monkeypatch.setattr(cfgmod, "REPO_ROOT", tmp_path)
    sqlite_path = generate_config("https://github.com/sqlite/sqlite", binary="sqlite3")
    sqldiff_path = generate_config("https://github.com/sqlite/sqlite", binary="sqldiff")
    # One config file per binary, so two tasks from the same repo cannot overwrite each other.
    assert sqlite_path != sqldiff_path
    assert load_config(sqlite_path, root=tmp_path).task_id == f"sqlite__sqlite3.{FULL_SHA[:7]}"
    assert load_config(sqldiff_path, root=tmp_path).task_id == f"sqlite__sqldiff.{FULL_SHA[:7]}"


def test_url_forms_are_normalized(tmp_path, monkeypatch):
    _stub_resolve(monkeypatch)
    monkeypatch.setattr(cfgmod, "REPO_ROOT", tmp_path)
    for url in ("https://github.com/mvdan/sh", "https://github.com/mvdan/sh.git", "github.com/mvdan/sh"):
        cfg = load_config(generate_config(url, binary="shfmt"), root=tmp_path)
        assert cfg.repository == "mvdan/sh"


def test_authoring_defaults_applied_to_existing_configs():
    from taskgen.config import REPO_ROOT

    for path in sorted((REPO_ROOT / "configs").glob("*.yaml")):
        cfg = load_config(path)
        assert cfg.authoring.model and cfg.authoring.max_test_iterations >= 1
