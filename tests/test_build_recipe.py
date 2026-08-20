"""Regression tests for the clean-source build-recipe validator."""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from taskgen.authoring import build_recipe as build_recipe_module


def test_validation_builds_somewhere_the_recipe_has_never_seen(tmp_path, monkeypatch):
    """Validation builds at a third path, so a recipe that hardcodes /src or /work fails here."""
    src = tmp_path / "artifacts" / "repos" / "task" / "checkout"
    src.mkdir(parents=True)
    cfg = SimpleNamespace(repo_dir=src.parent, checkout=src, platform="linux/amd64")
    captured = {}

    monkeypatch.setattr(build_recipe_module, "ensure_toolchain_image", lambda platform: "toolchain")

    def fake_exec(image, command, *, platform, inputs, timeout):
        captured.update(
            image=image,
            command=command,
            platform=platform,
            inputs=[(host, dest) for host, dest in inputs],
            script=inputs[1][0].read_text(),
            timeout=timeout,
        )
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(build_recipe_module.docker_run, "exec_with_inputs", fake_exec)

    assert build_recipe_module._validate(cfg, "#!/bin/sh\nexit 0\n") == (True, "ok")
    where = build_recipe_module.VALIDATION_DIR
    assert where not in ("/src", "/work")
    assert captured["command"].startswith(f"cd {where} ")
    assert captured["inputs"][0] == (src, where)
    assert captured["inputs"][1][1] == f"{where}/taskgen-build.sh"
    assert captured["script"] == "#!/bin/sh\nexit 0\n"


def _analysis_run(tmp_path, monkeypatch, analysis, *, with_recipe: bool = True) -> tuple[object, dict]:
    """Run the analysis stage against a fake agent; `analysis` is one dict, or one per attempt.

    `prompts` collects every task string the agent was handed, so a test can assert what the
    repair round was told. `captured` holds the last call's kwargs.
    """
    from taskgen.authoring import repo_analysis as ra
    from taskgen.authoring.agent import AgentRun

    cfg = SimpleNamespace(
        task_id="acme__tool.abc1234",
        repository="acme/tool",
        builder_output="tool",
        platform="linux/amd64",
        repo_dir=tmp_path / "repo",
        checkout=tmp_path / "repo" / "checkout",
        qc_dir=tmp_path / "qc" / "acme__tool.abc1234",
        authoring=SimpleNamespace(model="stub/model", cost_limit_per_stage=1.0),
    )
    cfg.checkout.mkdir(parents=True)
    (cfg.checkout / "README.md").write_text("# Tool\n\n## Usage\n\nrun it\n\n## Internals\n\ntwo passes\n")
    (cfg.checkout / "GUIDE.md").write_text("# Guide\n\n## Flags\n\n-x does x\n\n## Internals\n\nthree passes\n")
    (cfg.checkout / "tests").mkdir()
    (cfg.checkout / "tests" / "harness.c").write_text("int main(void){return 0;}\n")
    if with_recipe:
        (cfg.repo_dir / "build").mkdir(parents=True)
        (cfg.repo_dir / "build" / "build.sh").write_text('#!/bin/bash\ncd "$(dirname "$0")" && make\n')
    replies = list(analysis) if isinstance(analysis, list) else [analysis]
    captured: dict = {"prompts": []}
    monkeypatch.setattr(ra, "ensure_toolchain_image", lambda platform: "toolchain")

    def fake_run_agent(**kwargs):
        prompts = captured["prompts"]
        captured.update(kwargs)
        captured["prompts"] = prompts + [kwargs["task"]]
        # Read now: an input the stage cleans up afterwards cannot be inspected after the run.
        captured["extra_contents"] = [h.read_text() if h.is_file() else None for h, _ in kwargs["extra_inputs"]]
        return AgentRun(
            stage="repo_analysis",
            exit_status="submitted",
            cost=0.0,
            n_calls=1,
            files={ra.ANALYSIS: json.dumps(replies[min(len(captured["prompts"]) - 1, len(replies) - 1)])},
            model="stub/model",
            run_at="now",
            trajectory_path=kwargs["trajectory_path"],
        )

    monkeypatch.setattr(ra, "run_agent", fake_run_agent)
    return cfg, captured


_ONE_BEHAVIOR = [{"id": "alpha", "importance": "core", "description": "a", "evidence": "--help line"}]
_PRIMER = "line one\nline two\nline three\nline four\nline five\n"
# An analysis the stage accepts: a real primer, a shippable doc, one recorded example.
_EXAMPLES = [
    {"id": "basic", "note": "default run", "setup": [{"path": "in.txt", "text": "hi"}],
     "argv": ["in.txt", "out.bin"], "captures": ["out.bin"]}
]
_GOOD = {"primer": _PRIMER, "behaviors": _ONE_BEHAVIOR, "docs": ["README.md"], "examples": _EXAMPLES}


def test_the_analysis_agent_is_handed_the_gold_recipe_and_a_top_level_copy(tmp_path, monkeypatch):
    """The analysis agent is handed `build/build.sh` itself — the cleanroom stage stages
    `taskgen-build.sh` only later — so it inventories the gold binary, not one it built itself."""
    from taskgen.authoring import repo_analysis as ra

    cfg, captured = _analysis_run(tmp_path, monkeypatch, _GOOD)

    ra.repo_analysis(cfg)

    assert captured["extra_inputs"] == [(cfg.repo_dir / "build" / "build.sh", "/src/taskgen-build.sh")]
    copy, build = captured["setup_commands"]
    assert copy == "cp -a /src/. /work/"  # the contents, so the build runs at /work and not /work/src
    assert build.startswith("set -o pipefail; cd /work && chmod +x taskgen-build.sh && ./taskgen-build.sh")
    assert "|| true" not in build and ra.BUILD_LOG in build
    # The prompt names both paths, and formats without a KeyError on its JSON braces.
    assert "/work/taskgen-out/executable" in captured["task"] and ra.BUILD_LOG in captured["task"]


def test_analysis_refuses_to_start_without_a_build_recipe(tmp_path, monkeypatch):
    """The stage refuses to spend on an agent that has no built binary to probe."""
    from taskgen.authoring import repo_analysis as ra

    cfg, _ = _analysis_run(tmp_path, monkeypatch, {"behaviors": _ONE_BEHAVIOR}, with_recipe=False)

    with pytest.raises(RuntimeError, match="run build-recipe before analysis"):
        ra.repo_analysis(cfg)


@pytest.mark.parametrize(
    "redactions, kept",
    [
        ({"README.md": "## Architecture", "GUIDE.md": ["## Internals"]}, {"GUIDE.md": ["## Internals"]}),
        (["## Architecture"], {}),
    ],
)
def test_a_malformed_doc_redactions_costs_the_docs_not_the_run(tmp_path, monkeypatch, redactions, kept):
    """Malformed doc_redactions entries are dropped — that doc ships whole — the usable ones
    stay, and analysis.json is still written."""
    from taskgen.authoring import repo_analysis as ra

    analysis = _GOOD | {"docs": ["README.md", "GUIDE.md"], "doc_redactions": redactions}
    cfg, _ = _analysis_run(tmp_path, monkeypatch, analysis)

    data = ra.repo_analysis(cfg)

    assert data["doc_redactions"] == kept
    assert json.loads((cfg.repo_dir / "analysis" / "analysis.json").read_text())["doc_redactions"] == kept
    # The drop is recorded as a warning, so failing open is still visible.
    qc = json.loads((cfg.qc_dir / "analysis.json").read_text())
    assert any("doc_redactions" in p for p in qc["accepted_with_warnings"])


def test_every_bad_heading_reaches_the_one_repair_round_at_once(tmp_path, monkeypatch):
    """redact_sections stops at the first unfindable heading, so the dry render reports all of
    them at once — the single repair round only gets one try."""
    from taskgen.authoring import repo_analysis as ra

    bad = _GOOD | {"doc_redactions": {"README.md": ["## Nope", "## Also Nope", "## Internals"]}}
    cfg, captured = _analysis_run(tmp_path, monkeypatch, bad)

    with pytest.raises(RuntimeError, match="analysis.json invalid after 2 attempt"):
        ra.repo_analysis(cfg)

    repair = captured["prompts"][1]
    assert "'## Nope'" in repair and "'## Also Nope'" in repair
    assert "'## Internals'" not in repair  # that one resolves; do not send the agent after it
    # A fatal stage still records why, in the QC file the other stages write to.
    assert len(json.loads((cfg.qc_dir / "analysis.json").read_text())["fatal"]) == 2


def test_a_repaired_analysis_is_written_and_costs_one_extra_run(tmp_path, monkeypatch):
    """A rejected analysis is repaired by one extra agent run, and the repaired file is written."""
    from taskgen.authoring import repo_analysis as ra

    broken = _GOOD | {"docs": ["tests/harness.c"]}
    cfg, captured = _analysis_run(tmp_path, monkeypatch, [broken, _GOOD])

    data = ra.repo_analysis(cfg)

    assert data["docs"] == ["README.md"]
    assert len(captured["prompts"]) == 2 and "was rejected" in captured["prompts"][1]
    assert "own tests or process" in captured["prompts"][1]
    assert (cfg.repo_dir / "analysis" / "analysis.json").is_file()
    # Attempt-numbered, or the second run overwrites the trajectory that shows why the first failed.
    records = json.loads((cfg.repo_dir / "analysis" / "records.json").read_text())
    assert [Path(r["trajectory"]).name for r in records] == ["agent-1.traj.json", "agent-2.traj.json"]
    assert records[0]["problems"] and not records[1]["problems"]
    qc = json.loads((cfg.qc_dir / "analysis.json").read_text())
    assert (qc["attempts"], qc["fatal"], qc["accepted_with_warnings"]) == (2, [], [])
    assert qc["per_attempt_problems"][0] and not qc["per_attempt_problems"][1]


def test_the_dry_render_agrees_with_the_render_it_rehearses(tmp_path):
    """The dry render must agree with _render_docs on the two cases where they could drift: a doc
    empty in the repo rather than emptied by redaction, and a doc that is not UTF-8."""
    from taskgen.authoring import create
    from taskgen.authoring.repo_analysis import _dry_render

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "README.md").write_text("# Tool\n\n## Usage\n\nrun it\n")
    (checkout / "EMPTY.md").write_text("   \n\n")
    (checkout / "LATIN1.md").write_bytes(b"# Tool\n\ncaf\xe9\n")
    cfg = SimpleNamespace(task_id="t", repo_dir=tmp_path, checkout=checkout)

    for docs, redactions in [(["README.md", "EMPTY.md"], {}), (["README.md", "LATIN1.md"], {})]:
        analysis = {"docs": docs, "doc_redactions": redactions, "behaviors": []}
        dry = _dry_render(cfg, analysis)
        (tmp_path / "analysis").mkdir(exist_ok=True)
        (tmp_path / "analysis" / "analysis.json").write_text(json.dumps(analysis))
        try:
            create._render_docs(cfg)
            real = []
        except RuntimeError as exc:
            real = [str(exc)]
        assert bool(dry) == bool(real), f"{docs}: dry render said {dry}, _render_docs said {real}"

    # An empty doc is caught here, where a repair round can still drop it from the list.
    assert _dry_render(cfg, {"docs": ["README.md", "EMPTY.md"], "behaviors": []}) == [
        "EMPTY.md: nothing left after redaction; drop it from docs instead"
    ]


def test_a_shippable_attempt_survives_a_repair_round_that_comes_back_worse(tmp_path, monkeypatch):
    """The repair round is a fresh agent and can regress, so an attempt accepted with warnings is
    banked and kept."""
    from taskgen.authoring import repo_analysis as ra

    warned = _GOOD | {"primer": "one line only"}
    regressed = _GOOD | {"docs": ["tests/harness.c"], "behaviors": []}
    cfg, _ = _analysis_run(tmp_path, monkeypatch, [warned, regressed])

    data = ra.repo_analysis(cfg)

    assert data["primer"] == "one line only"  # attempt 1 banked, attempt 2 discarded
    assert json.loads((cfg.repo_dir / "analysis" / "analysis.json").read_text())["docs"] == ["README.md"]
    qc = json.loads((cfg.qc_dir / "analysis.json").read_text())
    assert qc["fatal"] == [] and len(qc["accepted_with_warnings"]) == 1
    assert len(qc["per_attempt_problems"][1]) > 1  # the discarded attempt is still on the record


def test_the_repair_round_is_handed_the_analysis_it_is_asked_to_edit(tmp_path, monkeypatch):
    """`run_agent` builds a fresh container per attempt, so the rejected analysis is copied back
    in for the repair round to edit."""
    from taskgen.authoring import repo_analysis as ra

    broken = _GOOD | {"docs": ["tests/harness.c"]}
    cfg, captured = _analysis_run(tmp_path, monkeypatch, [broken, _GOOD])

    ra.repo_analysis(cfg)

    assert captured["extra_inputs"][-1][1] == ra.ANALYSIS
    assert json.loads(captured["extra_contents"][-1])["docs"] == ["tests/harness.c"]
    assert "start the analysis again" in captured["prompts"][1]
    assert not (cfg.repo_dir / "analysis" / "analysis.rejected.json").exists()  # cleaned on success


def test_an_agent_that_wrote_nothing_gets_the_repair_round_it_needs(tmp_path, monkeypatch):
    """An attempt that submits no analysis file still gets the repair round, and both attempts
    are recorded."""
    from taskgen.authoring import repo_analysis as ra
    from taskgen.authoring.agent import AgentRun

    cfg, captured = _analysis_run(tmp_path, monkeypatch, _GOOD)
    real = ra.run_agent
    calls = []

    def first_attempt_writes_nothing(**kwargs):
        run = real(**kwargs)
        calls.append(run)
        return run if len(calls) > 1 else AgentRun(**{**vars(run), "files": {ra.ANALYSIS: ""}})

    monkeypatch.setattr(ra, "run_agent", first_attempt_writes_nothing)

    ra.repo_analysis(cfg)

    assert len(captured["prompts"]) == 2 and "was not written" in captured["prompts"][1]
    assert (cfg.repo_dir / "analysis" / "analysis.json").is_file()
    assert len(json.loads((cfg.repo_dir / "analysis" / "records.json").read_text())) == 2


def test_evidence_naming_a_file_the_solver_never_sees_is_recorded_not_fatal(tmp_path, monkeypatch):
    """A repo file that is not in `docs` is not discoverable, whatever the behavior claims, so
    evidence citing one is warned about rather than rejected."""
    from taskgen.authoring import repo_analysis as ra

    cited = [
        {"id": "alpha", "importance": "core", "description": "a", "evidence": "see tests/harness.c"},
        {"id": "alpha2", "importance": "core", "description": "a", "evidence": "and tests/harness.c again"},
        {"id": "beta", "importance": "cli", "description": "b", "evidence": "GUIDE.md, the Flags section"},
        {"id": "gamma", "importance": "cli", "description": "c", "evidence": "the `-x does x` line of README.md"},
        {"id": "delta", "importance": "cli", "description": "d", "evidence": "probe: run with --help and no args"},
        # An example file, named the way a quoted doc line names one: the check covers
        # documents only, so an unshipped fixture goes unflagged.
        {"id": "eps", "importance": "cli", "description": "e", "evidence": "as in examples/demo.asm"},
    ]
    cfg, captured = _analysis_run(tmp_path, monkeypatch, _GOOD | {"behaviors": cited})
    (cfg.checkout / "examples").mkdir()
    (cfg.checkout / "examples" / "demo.asm").write_text("nop\n")

    data = ra.repo_analysis(cfg)

    assert data["behaviors"] == cited  # advisory: nothing is rewritten or dropped
    flagged = json.loads((cfg.qc_dir / "analysis.json").read_text())["accepted_with_warnings"]
    # One line per cited file naming every behavior that cites it, not one line per behavior.
    assert [p.split(" cites ")[1].split(",")[0] for p in flagged] == ["GUIDE.md", "tests/harness.c"]
    assert "['alpha', 'alpha2']" in flagged[1] and all(p.endswith(ra.SOFT) for p in flagged)
    # A shipped doc, a probe and an example fixture are evidence, not defects. demo.asm is the
    # deliberate blind spot: widen _DOC_SUFFIX to cover it and this assertion is what fails.
    assert not any(x in " ".join(flagged) for x in ("README.md,", "demo.asm", "gamma", "delta", "eps"))
    assert "was rejected" in captured["prompts"][1]  # soft, but still worth one repair round


def test_a_one_line_primer_earns_a_repair_and_then_ships_anyway(tmp_path, monkeypatch):
    """A primer shorter than the 5-15 lines asked for earns a repair round and still ships."""
    from taskgen.authoring import repo_analysis as ra

    cfg, captured = _analysis_run(tmp_path, monkeypatch, _GOOD | {"primer": "it takes a file and prints a diff"})

    ra.repo_analysis(cfg)

    assert len(captured["prompts"]) == 2 and "the prompt asks for 5-15" in captured["prompts"][1]
    assert (cfg.repo_dir / "analysis" / "analysis.json").is_file()


def test_text_fixtures_are_not_treated_as_unshippable_assets(tmp_path):
    """Only genuinely binary files count as unsynthesizable; a text fixture a solver could
    retype does not."""
    from types import SimpleNamespace

    from taskgen.authoring.repo_analysis import _unsynthesizable_assets

    src = tmp_path / "repo" / "checkout"
    (src / "testdata").mkdir(parents=True)
    (src / "testdata" / "test.data").write_text("alice 10\nbob 20\n")
    (src / "testdata" / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00binary")
    cfg = SimpleNamespace(repo_dir=tmp_path / "repo", checkout=src)

    listed = ["/src/testdata/test.data", "/src/testdata/logo.png", "/src/testdata/absent.bin"]

    assert _unsynthesizable_assets(cfg, listed) == ["/src/testdata/logo.png"]


def test_analysis_paths_are_normalised_to_the_repository_root():
    """The stages mount the repo at different paths, so an absolute path is only valid in the
    container that wrote it: analysis paths are normalised to repository-relative on read."""
    from taskgen.authoring.repo_analysis import normalize_paths

    data = normalize_paths(
        {
            "docs": ["/src/README.md", "docs/manual.md"],
            "harvestable_tests": ["/src/testdata/T.builtin", "/work/testdata/T.re"],
            "assets": [],
        }
    )

    assert data["docs"] == ["README.md", "docs/manual.md"]
    assert data["harvestable_tests"] == ["testdata/T.builtin", "testdata/T.re"]


def test_a_real_src_directory_survives_normalisation(tmp_path):
    """Only the `/src` mount point is stripped; a real `src/` directory inside the repo survives."""
    from taskgen.authoring.repo_analysis import normalize_paths

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "usage_help.md").write_text("usage")
    (tmp_path / "README.md").write_text("readme")

    data = normalize_paths({"docs": ["/src/README.md", "src/usage_help.md"]}, tmp_path)

    assert data["docs"] == ["README.md", "src/usage_help.md"]


def test_normalisation_without_a_checkout_still_strips_the_mount_point():
    """An archived task has no checkout; the absolute form is unambiguous without one."""
    from taskgen.authoring.repo_analysis import normalize_paths

    assert normalize_paths({"docs": ["/src/README.md", "src/usage_help.md"]})["docs"] == [
        "README.md",
        "src/usage_help.md",
    ]


def test_docs_that_would_collide_or_leak_the_test_suite_are_rejected(tmp_path):
    from taskgen.authoring.create import _vet_docs, docs_destination

    cfg = SimpleNamespace(task_id="t", repo_dir=tmp_path, checkout=tmp_path / "checkout")
    for rel in ("README.md", "import/README.md", "tests/README.md", "help.txt"):
        (cfg.checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (cfg.checkout / rel).write_text("x")

    # Same basename, different directory: distinct destinations, so both ship.
    assert docs_destination("import/README.md") == "import_README.md"
    assert _vet_docs(cfg, ["README.md", "import/README.md"]) == ["README.md", "import/README.md"]

    for bad, why in [
        (["tests/README.md"], "own tests"),
        (["help.txt"], "already taken"),
        (["nope.md"], "not a file"),
    ]:
        with pytest.raises(RuntimeError):
            _vet_docs(cfg, bad)


def test_a_harvestable_directory_under_a_real_src_survives(tmp_path):
    """harvestable_tests and assets name directories, so the guard cannot ask for a file."""
    from taskgen.authoring.repo_analysis import normalize_paths

    (tmp_path / "src" / "test" / "opcodes").mkdir(parents=True)

    data = normalize_paths({"harvestable_tests": ["src/test/opcodes"]}, tmp_path)

    assert data["harvestable_tests"] == ["src/test/opcodes"]


def test_docs_resolving_outside_the_checkout_are_rejected(tmp_path):
    from taskgen.authoring.create import _vet_docs

    (tmp_path / "checkout").mkdir()
    cfg = SimpleNamespace(task_id="t", repo_dir=tmp_path, checkout=tmp_path / "checkout")
    with pytest.raises(RuntimeError, match="outside the checkout"):
        _vet_docs(cfg, ["../../../etc/hosts"])


def test_the_dockerfile_ships_the_docs_python_rendered():
    """Python names and redacts the docs and the Dockerfile copies that directory whole; the two
    halves of the rule have to agree."""
    from taskgen.authoring.create import DOCS_STAGE, docs_destination
    from taskgen.authoring.images import TEMPLATE_DIR

    dockerfile = (TEMPLATE_DIR / "Dockerfile").read_text()

    assert f"cp -R {DOCS_STAGE}/. /out/docs/" in dockerfile
    assert docs_destination("import/char/README.md") == "import_char_README.md"


def _analysed(tmp_path, files: dict[str, str], analysis: dict) -> SimpleNamespace:
    """A checkout plus the analysis.json that `_render_docs` reads its allowlist from."""
    cfg = SimpleNamespace(task_id="t", repo_dir=tmp_path, checkout=tmp_path / "checkout")
    for rel, text in files.items():
        (cfg.checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (cfg.checkout / rel).write_text(text)
    (tmp_path / "analysis").mkdir()
    (tmp_path / "analysis" / "analysis.json").write_text(json.dumps(analysis))
    return cfg


def test_a_doc_with_nothing_redacted_ships_byte_for_byte(tmp_path):
    """An analysis.json with no doc_redactions key ships the doc byte for byte; the built tasks
    depend on it."""
    from taskgen.authoring.create import DOCS_STAGE, _render_docs

    readme = "# Tool\n\n## Usage\n\nrun it\n\n## Architecture\n\nthree passes"
    cfg = _analysed(tmp_path, {"doc/README.md": readme}, {"docs": ["doc/README.md"]})

    _render_docs(cfg)

    assert (cfg.checkout / DOCS_STAGE / "doc_README.md").read_bytes() == readme.encode()


def test_a_redacted_section_disappears_and_every_other_line_survives_verbatim(tmp_path):
    from taskgen.authoring.create import DOCS_STAGE, _render_docs

    readme = (
        "# Tool\n\n## Usage\n\n```sh\n# build it first\ntool -x\n```\n\n"
        "## Architecture\n\nthree passes\n\n### Lexer\n\nhand written\n\n## Options\n\n-x does x\n"
    )
    cfg = _analysed(
        tmp_path,
        {"README.md": readme},
        {"docs": ["README.md"], "doc_redactions": {"/src/README.md": ["## Architecture"]}},
    )

    _render_docs(cfg)
    shipped = (cfg.checkout / DOCS_STAGE / "README.md").read_text()

    # The section goes, subsections and all; a `#` comment inside a fence does not end it.
    assert "Architecture" not in shipped and "three passes" not in shipped and "hand written" not in shipped
    assert "# build it first" in shipped and "-x does x" in shipped
    original = iter(readme.splitlines(keepends=True))
    assert all(line in original for line in shipped.splitlines(keepends=True)), "shipped a line the doc never had"


def test_a_heading_that_is_not_in_the_doc_stops_the_build(tmp_path):
    """A redaction naming a heading the doc does not have fails the build instead of redacting
    nothing in silence."""
    from taskgen.authoring.create import _render_docs

    cfg = _analysed(
        tmp_path,
        {"README.md": "# Tool\n\n## Usage\n\nrun it\n"},
        {"docs": ["README.md"], "doc_redactions": {"README.md": ["## Internals"]}},
    )

    with pytest.raises(RuntimeError, match="no heading '## Internals' to redact"):
        _render_docs(cfg)


def test_redacting_a_doc_that_does_not_ship_is_rejected(tmp_path):
    from taskgen.authoring.create import _render_docs

    cfg = _analysed(
        tmp_path,
        {"README.md": "# Tool\n", "INTERNALS.md": "# Tool\n"},
        {"docs": ["README.md"], "doc_redactions": {"INTERNALS.md": ["# Tool"]}},
    )

    with pytest.raises(RuntimeError, match="do not ship"):
        _render_docs(cfg)


def test_a_doc_redacted_to_nothing_is_refused(tmp_path, monkeypatch):
    """A doc redacted down to nothing is refused rather than shipped empty."""
    from taskgen.authoring import create

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "README.md").write_text("## All Of It\n\ninternals\n")
    cfg = SimpleNamespace(task_id="t", repo_dir=tmp_path, checkout=checkout)
    monkeypatch.setattr(
        create, "load_analysis", lambda _: {"docs": ["README.md"], "doc_redactions": {"README.md": ["## All Of It"]}}
    )

    with pytest.raises(RuntimeError, match="nothing left after redaction"):
        create._render_docs(cfg)


def test_a_setext_heading_is_a_heading(tmp_path):
    """Setext (underlined) headings count as headings, so a redaction can name a section of a
    doc that uses that syntax."""
    from taskgen.authoring.create import _heading_levels, redact_sections

    doc = "Title\n=====\n\nintro\n\nWhy\n---\n\nsecret\n\nUsage\n-----\n\nrun it\n"
    assert _heading_levels(doc.splitlines(keepends=True)) == [1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 0, 0]

    out = redact_sections(doc, ["Why"], "t")
    assert "secret" not in out and "---" not in out.split("Usage")[0].split("intro")[1]
    assert "intro" in out and "run it" in out


def test_a_redaction_may_name_a_setext_heading_in_atx_form(tmp_path):
    """Headings match on their words, not their punctuation, so a setext section may be named in
    ATX form."""
    from taskgen.authoring.create import redact_sections

    doc = "Title\n=====\n\nWhy BriefLZ?\n------------\n\nsecret\n\nUsage\n-----\n\nrun it\n"

    assert "secret" not in redact_sections(doc, ["## Why BriefLZ?"], "t")
    assert "secret" not in redact_sections(doc, ["Why BriefLZ?"], "t")


def test_an_unfindable_heading_names_the_headings_the_document_does_have(tmp_path):
    """A bare 'no heading X' gives the one repair round nothing to correct towards."""
    import pytest

    from taskgen.authoring.create import redact_sections

    with pytest.raises(RuntimeError, match=r"this document has \['Title', 'Why'\]"):
        redact_sections("Title\n=====\n\nWhy\n---\n\nbody\n", ["## Nope"], "t")


def test_a_rule_under_a_blank_line_is_a_thematic_break_not_a_heading(tmp_path):
    """`---` after a blank line separates sections; treating it as a heading would let a
    redaction swallow from a horizontal rule to the end of the document."""
    from taskgen.authoring.create import _heading_levels

    assert _heading_levels("intro\n\n---\n\nmore\n".splitlines(keepends=True)) == [0, 0, 0, 0, 0]


def test_a_table_separator_row_is_not_a_setext_underline(tmp_path):
    """A benchmark table's `| --- |` row sits directly under its header row, which is exactly
    the shape of a setext heading."""
    from taskgen.authoring.create import _heading_levels

    table = "| name | ratio |\n| ---- | ----- |\n| brieflz | 30.17 |\n"
    assert _heading_levels(table.splitlines(keepends=True)) == [0, 0, 0]


def test_an_analysis_with_no_examples_earns_a_repair_but_still_ships(tmp_path, monkeypatch):
    """Without recorded examples a shard can only assert that an output file exists, which every
    broken program satisfies; that earns a repair round but still ships."""
    from taskgen.authoring import repo_analysis as ra

    thin = {k: v for k, v in _GOOD.items() if k != "examples"}
    cfg, captured = _analysis_run(tmp_path, monkeypatch, [thin, thin])

    ra.repo_analysis(cfg)  # ships rather than raising

    assert "no `examples`" in captured["prompts"][1]


def test_an_example_that_captures_nothing_is_flagged(tmp_path, monkeypatch):
    """`examples` must name at least one captured output file; a list of stream-only runs is
    flagged."""
    from taskgen.authoring import repo_analysis as ra

    streams_only = _GOOD | {"examples": [{"id": "help", "argv": ["--help"]}]}
    cfg, captured = _analysis_run(tmp_path, monkeypatch, [streams_only, streams_only])

    ra.repo_analysis(cfg)

    assert "captures an output file" in captured["prompts"][1]


def test_recorded_bytes_reach_the_transcript_and_unstable_output_is_marked():
    """The transcript carries the recorded bytes a shard may pin, and marks any output that is
    not reproducible."""
    from taskgen.authoring.probe_record import record

    steady = record(
        [{"id": "copy", "setup": [{"path": "in.txt", "text": "abc"}], "argv": ["in.txt", "out.txt"],
          "captures": ["out.txt"]}],
        "/bin/cp",
    )
    assert "616263" in steady  # the bytes themselves, ready to paste into an assertion
    assert 'bytes.fromhex("616263")' in steady

    # /bin/sh writing $RANDOM differs per run; the recorder must refuse to offer it as truth.
    churn = record(
        [{"id": "random", "argv": ["-c", "echo $RANDOM > out.txt"], "captures": ["out.txt"]}],
        "/bin/sh",
    )
    assert "UNSTABLE" in churn


def test_a_hex_setup_entry_becomes_real_bytes_on_disk():
    """A `hex` setup entry is written to disk as raw bytes, which is how a decode example gets
    encoder output as its input."""
    from taskgen.authoring.probe_record import record

    out = record([{"id": "decode", "setup": [{"path": "ref.bin", "hex": "62 6c 7a 1a"}],
                   "argv": ["ref.bin"], "captures": []}], "/bin/cat")

    assert "blz" in out  # cat echoed the bytes the hex decoded to


def test_a_doc_listed_from_the_pipelines_own_staging_copy_is_refused(tmp_path, monkeypatch):
    """A doc listed from the pipeline's own staging directory is refused: _render_docs empties
    that directory before reading it, so the file would be deleted on its way to shipping."""
    from taskgen.authoring import repo_analysis as ra
    from taskgen.authoring.create import DOCS_STAGE

    cfg, captured = _analysis_run(tmp_path, monkeypatch, _GOOD | {"docs": [f"{DOCS_STAGE}/README.md"]})
    stage = cfg.checkout / DOCS_STAGE
    stage.mkdir()
    (stage / "README.md").write_text("# Tool\n\n## Usage\n\nrun it\n")

    with pytest.raises(RuntimeError, match="analysis.json invalid after 2 attempt"):
        ra.repo_analysis(cfg)

    assert "staging copy from an earlier build" in captured["prompts"][1]


def test_the_stale_staging_copy_is_gone_before_the_agent_looks(tmp_path, monkeypatch):
    """The stale staging directory is removed before the analysis agent sees the checkout."""
    from taskgen.authoring import repo_analysis as ra
    from taskgen.authoring.create import DOCS_STAGE

    cfg, _ = _analysis_run(tmp_path, monkeypatch, _GOOD)
    stage = cfg.checkout / DOCS_STAGE
    stage.mkdir()
    (stage / "README.md").write_text("left over from the last build\n")

    ra.repo_analysis(cfg)

    assert not stage.exists()


@pytest.mark.skipif(shutil.which("timeout") is None, reason="GNU timeout; present in the container")
@pytest.mark.parametrize(
    "recipe, expect_ok",
    [
        # A program that takes only file arguments: exits non-zero on every flag, but runs.
        ("mkdir -p taskgen-out; printf '#!/bin/sh\\nexit 1\\n' > taskgen-out/executable; chmod +x taskgen-out/executable", True),
        ("exit 1", False),                                                    # the build itself failed
        ("mkdir -p taskgen-out; printf 'not-an-elf' > taskgen-out/executable; chmod +x taskgen-out/executable", False),
        ("mkdir -p taskgen-out; printf '#!/bin/sh\\n' > taskgen-out/executable; chmod 644 taskgen-out/executable", False),
    ],
)
def test_validation_accepts_a_binary_that_runs_however_it_exits(tmp_path, recipe, expect_ok):
    """Validation requires only that the binary starts: 126/127 is the OS refusing to run it,
    and any other exit code is the program's own opinion."""
    import subprocess

    from taskgen.authoring.build_recipe import VALIDATION_DIR

    command = (
        "&& test -x taskgen-out/executable "
        "&& { timeout 10 ./taskgen-out/executable </dev/null >/dev/null 2>&1; test $? -lt 126; }"
    )
    (tmp_path / "build.sh").write_text(f"#!/bin/sh\n{recipe}\n")
    done = subprocess.run(
        ["bash", "-c", f"cd {tmp_path} && chmod +x build.sh && ./build.sh {command}"],
        capture_output=True,
    )
    assert (done.returncode == 0) is expect_ok
    # The clause must be joined with `&&`; a `;` would stop a failed build from failing validation.
    assert VALIDATION_DIR not in ("/src", "/work")


def test_no_flag_is_required_of_the_built_binary():
    """The validation command must not require a help or version flag of the built binary."""
    from taskgen.authoring import build_recipe as br

    source = Path(br.__file__).read_text()
    validate = source[source.index("def _validate"):source.index("def build_recipe")]
    for flag in ("--help", "--version", '"-h"', " -h)"):
        assert flag not in validate, f"_validate still requires {flag}"
