"""Stage 3 — the repo-analysis agent.

Explores the source, docs, existing tests and the built binary, and emits `analysis.json`:
the behavior families (with importance and discoverability evidence), the docs to ship to
the solver (and the implementation sections to cut out of them), and any binary assets a
solver could not synthesize. Stages 4 (cleanroom docs) and 6 (behaviors.yaml) consume it.
Behavior *analysis* lives here; behavior *grouping and weighting* is the deterministic
derive step.

Stage 4's doc checks are rehearsed here as a dry render, so a rejected analysis is repaired
by the agent that wrote it.
"""

import json
import re
import shutil
from pathlib import Path

from taskgen.authoring.agent import run_agent, save_record
from taskgen.authoring.images import ensure_toolchain_image
from taskgen.config import PROMPTS_DIR, TaskConfig

ANALYSIS = "/work/analysis.json"
# The gold build recipe and its log, at the paths the prompt names.
BUILD_SH = "/src/taskgen-build.sh"
BUILD_LOG = "/work/taskgen-build.log"
_IMPORTANCE = {"core", "variant", "cli"}
MAX_REPAIRS = 1
# A problem the stage records and prints but does not raise on; anything else is fatal.
SOFT = "(warning)"
# The prompt asks the primer for 5-15 lines.
_PRIMER_MIN_LINES = 5


def _text(value) -> str:
    """Evidence/description may arrive as a string or a list of strings."""
    if isinstance(value, list):
        return " ".join(str(v) for v in value).strip()
    return str(value or "").strip()


def _drop_malformed_redactions(data: dict) -> list[str]:
    """Keep the doc -> heading-lines entries in the documented shape and drop the rest, in place.

    A dropped entry ships the doc whole, which is safe; failing here would throw away the paid
    run over a format slip, and a heading that does not exist still stops _render_docs.
    """
    redactions = data.get("doc_redactions")
    if redactions is None:
        return []
    if not isinstance(redactions, dict):
        data["doc_redactions"] = {}
        return [f"doc_redactions is a {type(redactions).__name__}, not a map of doc path to headings {SOFT}"]
    kept = {k: v for k, v in redactions.items() if isinstance(v, list) and all(isinstance(h, str) for h in v)}
    data["doc_redactions"] = kept
    dropped = sorted(str(k) for k in set(redactions) - set(kept))
    warn = f"doc_redactions {dropped} are not lists of heading lines; those docs would ship whole {SOFT}"
    return [warn] if dropped else []


def _validate(data: dict) -> list[str]:
    # First, so the dry render never iterates a shape nobody sanitized.
    problems: list[str] = _drop_malformed_redactions(data)
    # Soft: the test-creator falls back to the baked probe, so a thin primer costs re-exploration
    # rather than the stage. It still earns a repair round, because every later shard reads it.
    raw_primer = data.get("primer")
    lines = len(raw_primer) if isinstance(raw_primer, list) else len(_text(raw_primer).splitlines())
    if not _text(raw_primer):
        problems.append(f"missing primer {SOFT}")
    elif lines < _PRIMER_MIN_LINES:
        problems.append(
            f"primer is {lines} line(s); the prompt asks for {_PRIMER_MIN_LINES}-15 "
            f"with a real command and its real output {SOFT}"
        )
    behaviors = data.get("behaviors")
    if not isinstance(behaviors, list) or not behaviors:
        return problems + ["analysis.json has no behaviors list"]
    for b in behaviors:
        if not isinstance(b, dict):
            problems.append(f"behavior {b!r} is a {type(b).__name__}, not an object")
            continue
        bid = b.get("id", "<no id>")
        if b.get("importance") not in _IMPORTANCE:
            problems.append(f"{bid}: importance must be one of {sorted(_IMPORTANCE)}")
        if not _text(b.get("evidence")):
            problems.append(f"{bid}: missing discoverability evidence")
        if not _text(b.get("description")):
            problems.append(f"{bid}: missing description")
    ids = [b.get("id") for b in behaviors if isinstance(b, dict)]
    if len(set(ids)) != len(ids):
        problems.append("behavior ids are not unique")
    # Unique ids can still share a module: punctuation folds to `_`, so one shard overwrites the other.
    from taskgen.authoring.test_creator import module_name

    mods = [module_name(i) for i in ids if i]
    if len(set(mods)) != len(mods):
        clashing = sorted({m for m in mods if mods.count(m) > 1})
        problems.append(f"behavior ids differ only in punctuation and share a module: {clashing}")
    return problems + _validate_examples(data)


# Soft throughout: a task still builds without examples, so they earn a repair round, not a death.
def _validate_examples(data: dict) -> list[str]:
    """Examples must be runnable and must capture what the program writes."""
    examples = data.get("examples")
    if not isinstance(examples, list) or not examples:
        return [
            "no `examples`; shards would get --help output only and would assert that an output "
            f"file merely exists, which any broken program satisfies {SOFT}"
        ]
    problems = []
    for i, ex in enumerate(examples):
        where = ex.get("id") if isinstance(ex, dict) else f"examples[{i}]"
        if not isinstance(ex, dict) or not isinstance(ex.get("argv"), list):
            problems.append(f"{where}: each example needs an `argv` list {SOFT}")
            continue
        for item in ex.get("setup") or []:
            if not isinstance(item, dict) or not item.get("path"):
                problems.append(f"{where}: each setup entry needs a `path` {SOFT}")
            elif "hex" in item and set("".join(str(item["hex"]).split())) - set("0123456789abcdefABCDEF"):
                problems.append(f"{where}: setup {item['path']} has non-hex characters in `hex` {SOFT}")
    # A program whose product is a file is untestable without its bytes.
    if not any((ex.get("captures") if isinstance(ex, dict) else None) for ex in examples):
        problems.append(f"no example captures an output file; only streams would be recorded {SOFT}")
    return problems


def _unsynthesizable_assets(cfg: TaskConfig, paths: list[str]) -> list[str]:
    """Listed assets whose bytes a solver could not recreate, so only genuinely binary ones —
    shipping assets to the cleanroom is unimplemented, and text fixtures a solver can write."""
    src = cfg.checkout
    unsynthesizable = []
    for path in paths:
        candidate = src / _repo_relative(str(path), src)
        try:
            blob = candidate.read_bytes()
        except OSError:
            continue  # nothing there to ship; the agent named a path that does not exist
        try:
            blob.decode()
        except UnicodeDecodeError:
            unsynthesizable.append(path)
            continue
        if b"\0" in blob:
            unsynthesizable.append(path)
    return unsynthesizable


def _dry_render(cfg: TaskConfig, data: dict) -> list[str]:
    """Rehearse stage 4's doc pipeline against the checkout, reporting every problem at once.

    `_vet_docs` and `redact_sections` are pure functions of the checkout plus the analysis, so
    the render can be rehearsed with no container and no spend. Imported here because stage 4
    imports this module.
    """
    from taskgen.authoring.create import _vet_docs, redact_sections

    problems: list[str] = []
    normalized = normalize_paths(json.loads(json.dumps(data)), cfg.checkout)
    docs = normalized.get("docs") or []
    if not isinstance(docs, list) or not docs:
        return ["docs is empty; the solver would get only the binary's own --help"]
    try:
        _vet_docs(cfg, docs)
    except RuntimeError as exc:
        problems.append(str(exc))
    redactions = normalized.get("doc_redactions") or {}
    if unlisted := sorted(set(redactions) - set(docs)):
        problems.append(f"doc_redactions name docs that are not in `docs`: {unlisted}")
    root = cfg.checkout.resolve()
    for doc in docs:
        path = cfg.checkout / doc
        if not path.is_file() or not path.resolve().is_relative_to(root):
            continue  # already reported by _vet_docs
        # Bytes and strict decoding, exactly as _render_docs does it.
        raw = path.read_bytes()
        cuts = redactions.get(doc) or []
        if cuts and isinstance(cuts, list):
            try:
                text = raw.decode()
            except UnicodeDecodeError as exc:
                problems.append(f"{doc}: is not UTF-8 text, so its sections cannot be cut ({exc})")
                continue
            # One heading at a time: redact_sections raises on the first it cannot find.
            found = []
            for cut in cuts:
                try:
                    redact_sections(text, [cut], doc)
                    found.append(cut)
                except RuntimeError as exc:
                    problems.append(str(exc))
            raw = redact_sections(text, found, doc).encode()
        if not raw.strip():
            problems.append(f"{doc}: nothing left after redaction; drop it from docs instead")
    return problems + _unresolved_evidence(cfg, normalized, docs)


# Extensions that make a token a citation of a document rather than a mention of a file. An
# example or fixture the docs name in passing is not evidence and must not cost a repair round.
_DOC_SUFFIX = re.compile(r"\.(md|markdown|txt|rst|adoc|asciidoc|man|[1-9])$", re.IGNORECASE)


def _unresolved_evidence(cfg: TaskConfig, data: dict, docs: list[str]) -> list[str]:
    """Flag evidence citing a document the solver never receives.

    A shipped doc linking to another doc does not exempt it. Narrowed to documentation-shaped
    tokens and to paths nothing can ship from, because a false positive costs a paid repair
    round. help.txt counts as shipped: it does not exist until stage 4, so whether a quoted
    --help line resolves is the cleanroom judge's call.
    """
    from taskgen.authoring.create import _DOC_DENY

    shipped = set(docs) | {"help.txt"}
    behaviors = data.get("behaviors")
    root = cfg.checkout.resolve()
    # Grouped by file: one unshipped doc cited many times is one problem.
    cited: dict[str, list[str]] = {}
    for b in behaviors if isinstance(behaviors, list) else []:
        if not isinstance(b, dict):
            continue
        for raw in re.split(r"[\s,;:()\[\]{}`'\"<>]+", _text(b.get("evidence"))):
            token = _repo_relative(raw.strip(".").lstrip("./"), cfg.checkout)
            if not token or token in shipped:
                continue
            if not _DOC_SUFFIX.search(token) and not _DOC_DENY.search(token):
                continue
            path = cfg.checkout / token
            if path.is_file() and path.resolve().is_relative_to(root):
                cited.setdefault(token, []).append(str(b.get("id", "<no id>")))
    return [
        f"evidence for {sorted(set(ids))} cites {token}, a document the solver never receives; "
        f"add it to `docs`, or cite one of {sorted(shipped)}, the program's output, or a probe {SOFT}"
        for token, ids in sorted(cited.items())
    ]


def _check(cfg: TaskConfig, data: dict) -> list[str]:
    """Every problem the stage can see without spending: schema, docs render, evidence, assets.

    All of them every time: a partial report wastes the repair round.
    """
    problems = _validate(data) + _dry_render(cfg, data)
    if binary_assets := _unsynthesizable_assets(cfg, data.get("assets") or []):
        problems.append(
            f"analysis lists binary assets {binary_assets} the solver could not synthesize, but "
            "shipping assets to the cleanroom is not implemented — list only files nobody could "
            "write by hand, and describe a fixture in that behavior's evidence instead"
        )
    return problems


def _prompt(cfg: TaskConfig, problems: list[str]) -> str:
    base = (PROMPTS_DIR / "repo-analysis.md").read_text().format(binary=cfg.builder_output, repository=cfg.repository)
    if problems:
        listed = "\n".join(f"- {p}" for p in problems)
        base += (
            f"\n\n## Your previous `analysis.json` was rejected\n\nIt has been restored to {ANALYSIS} for "
            "you: edit it in place, fixing every problem below and changing nothing else. Do not start "
            f"the analysis again.\n\n{listed}\n"
        )
    return base


def repo_analysis(cfg: TaskConfig) -> dict:
    out = cfg.repo_dir / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    build_sh = cfg.repo_dir / "build" / "build.sh"
    if not build_sh.is_file():
        raise RuntimeError(f"{cfg.task_id}: run build-recipe before analysis ({build_sh} missing)")
    # An earlier build leaves rendered docs in the checkout, where they read as repo content.
    from taskgen.authoring.create import DOCS_STAGE

    shutil.rmtree(cfg.checkout / DOCS_STAGE, ignore_errors=True)
    # Attempt-numbered, so a run that repairs less than the last one leaves the extras behind.
    for stale in out.glob("agent-*.traj.json"):
        stale.unlink()
    rejected = out / "analysis.rejected.json"
    rejected.unlink(missing_ok=True)
    records: list[dict] = []
    data: dict = {}
    problems: list[str] = []
    best: tuple[dict, list[str]] | None = None
    for attempt in range(MAX_REPAIRS + 1):
        run = run_agent(
            stage=f"repo_analysis#{attempt + 1}",
            image=ensure_toolchain_image(cfg.platform),
            platform=cfg.platform,
            task=_prompt(cfg, problems),
            want_files=[ANALYSIS],
            model_name=cfg.authoring.model,
            trajectory_path=out / f"agent-{attempt + 1}.traj.json",
            source_dir=cfg.checkout,
            # Copied after the checkout, so the recipe that built gold wins over any stale copy in
            # it. The container is new each attempt, so a repair round only edits its predecessor's
            # analysis if that file is put back in front of it.
            extra_inputs=[(build_sh, BUILD_SH)] + ([(rejected, ANALYSIS)] if rejected.is_file() else []),
            # The tree, then the gold binary the agent probes; the recipe cds to its own directory,
            # so it has to run from the root of the copy. A failed build leaves its log for the agent.
            setup_commands=[
                "cp -a /src/. /work/",
                f"set -o pipefail; cd /work && chmod +x taskgen-build.sh && ./taskgen-build.sh 2>&1 | tee {BUILD_LOG}",
            ],
            workdir="/work",
            network="bridge",
            cost_limit=cfg.authoring.cost_limit_per_stage,
        )
        records.append(run.record())
        save_record(records, out / "records.json")  # saved first, so a failed attempt leaves its cost
        try:
            # Unwritten, unparseable or wrongly shaped is a repairable problem, not a dead stage.
            data = json.loads(run.files[ANALYSIS] or "")
            if not isinstance(data, dict):
                raise ValueError(f"top level is a {type(data).__name__}, not the documented object")
            problems = _check(cfg, data)
        except (ValueError, AttributeError, TypeError) as exc:  # JSONDecodeError is one
            reason = f"exit_status={run.exit_status}" if not run.files[ANALYSIS] else exc
            data, problems = {}, [f"{ANALYSIS} was not written, or is not the documented object: {reason}"]
        records[-1]["problems"] = problems
        save_record(records, out / "records.json")
        for problem in problems:
            print(f"  ! analysis.json: {problem}", flush=True)
        # Banked whenever it would ship, so a repair round that comes back worse cannot destroy
        # an analysis that was already good enough. Ties go to the later, cleaner attempt.
        if not _fatal(problems) and (best is None or len(problems) <= len(best[1])):
            best = (data, problems)
        if not problems:
            break
        if attempt < MAX_REPAIRS:
            rejected.write_text(run.files[ANALYSIS] or "")
            print(f"  repairing analysis.json ({len(problems)} problem(s))…", flush=True)
    if best is not None:
        data, problems = best
    _write_qc(cfg, records, problems)
    if fatal := _fatal(problems):
        raise RuntimeError(f"{cfg.task_id}: analysis.json invalid after {len(records)} attempt(s): {fatal}")
    rejected.unlink(missing_ok=True)
    (out / "analysis.json").write_text(json.dumps(normalize_paths(data, cfg.checkout), indent=2))
    return data


def _fatal(problems: list[str]) -> list[str]:
    return [p for p in problems if not p.endswith(SOFT)]


def _write_qc(cfg: TaskConfig, records: list[dict], problems: list[str]) -> None:
    """What the dry render found, kept whether or not the stage went on to fail."""
    cfg.qc_dir.mkdir(parents=True, exist_ok=True)
    (cfg.qc_dir / "analysis.json").write_text(
        json.dumps(
            {
                "task_id": cfg.task_id,
                "attempts": len(records),
                "cost": round(sum(r.get("cost", 0.0) for r in records), 4),
                "fatal": _fatal(problems),
                "accepted_with_warnings": [p for p in problems if p.endswith(SOFT)],
                # Which attempt was kept: a later one can be discarded for coming back worse.
                "per_attempt_problems": [r.get("problems") for r in records],
            },
            indent=2,
        )
    )


_PATH_FIELDS = ("docs", "harvestable_tests", "assets")


def normalize_paths(data: dict, repo_root: Path | None = None) -> dict:
    """Rewrite recorded paths relative to the repo root: later stages mount the same tree at a
    different place, so an absolute path is valid only in the container that recorded it."""
    for field in _PATH_FIELDS:
        values = data.get(field) or []
        if isinstance(values, list):
            data[field] = [_repo_relative(str(v), repo_root) for v in values]
    # Keyed by doc path, so it needs the same treatment as the `docs` list it refers to.
    redactions = data.get("doc_redactions")
    if isinstance(redactions, dict):
        data["doc_redactions"] = {_repo_relative(str(k), repo_root): v for k, v in redactions.items()}
    return data


def _repo_relative(path: str, repo_root: Path | None = None) -> str:
    """Drop the container's mount point, but never a repo directory that happens to share its
    name -- `src/` is the mount for the analysis agent and a real directory in most repos."""
    absolute = path.startswith("/")
    rel = path.lstrip("/")
    for prefix in ("src/", "work/"):
        # exists(), not is_file(): harvestable_tests and assets are routinely directories.
        if rel.startswith(prefix) and (absolute or (repo_root is not None and not (repo_root / rel).exists())):
            return rel[len(prefix) :]
    return rel


def load_analysis(cfg: TaskConfig) -> dict:
    path = cfg.repo_dir / "analysis" / "analysis.json"
    if not path.exists():
        raise RuntimeError(f"{cfg.task_id}: run repo_analysis first ({path} missing)")
    # Normalised on read as well as on write, so a resumed run gets the same guarantee. An
    # archived task has no checkout, and then only absolute paths are rewritten.
    src = cfg.checkout
    return normalize_paths(json.loads(path.read_text()), src if src.is_dir() else None)
