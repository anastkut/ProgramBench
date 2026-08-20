"""End-to-end: repo URL/config -> ProgramBench task.

Chains the agent-driven construction stages into the existing validation/packaging/QC
back-half. Each stage writes durable artifacts, so a run can be resumed with --start-at.
"""

import re
import shutil
import time
from collections import Counter

import yaml

from taskgen import docker_run
from taskgen.acquire import acquire
from taskgen.authoring.build_recipe import build_recipe
from taskgen.authoring.derive_behaviors import derive_behaviors
from taskgen.authoring.images import TEMPLATE_DIR
from taskgen.authoring.repo_analysis import load_analysis, repo_analysis
from taskgen.authoring.test_creator import create_tests, drop_orphan_modules
from taskgen.build_gold import build_gold
from taskgen.cleanroom import ScanResult, build_cleanroom, scan_cleanroom, write_scan
from taskgen.config import TaskConfig, load_config
from taskgen.package_tests import package_tests
from taskgen.prune import prune_dummy_passing
from taskgen.qc import run_qc

# repo file extension -> (task language, is-code) for language detection and LOC counting.
_LANG_EXT = {
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cc": "c++",
    ".cpp": "c++",
    ".hpp": "c++",
    ".py": "python",
    ".java": "java",
    ".js": "javascript",
    ".ts": "typescript",
}
STAGES = [
    "acquire",
    "build-recipe",
    "analysis",
    "cleanroom",
    "tests",
    "package",
    "prune",
    "behaviors",
    "qc",
]


def _detect_language(cfg: TaskConfig) -> str:
    """The language with the most source lines. Recorded in the task's `language` field."""
    loc: Counter[str] = Counter()
    for p in (cfg.checkout).rglob("*"):
        if p.is_file() and ".git/" not in str(p) and "/vendor/" not in str(p):
            lang = _LANG_EXT.get(p.suffix)
            if lang:
                try:
                    loc[lang] += sum(1 for _ in p.open("rb"))
                except OSError:
                    pass
    return loc.most_common(1)[0][0] if loc else cfg.language


def _refine_config(cfg: TaskConfig) -> TaskConfig:
    """Rewrite the detected language into the config, then reload."""
    raw = yaml.safe_load(cfg.path.read_text())
    raw["language"] = _detect_language(cfg)
    cfg.path.write_text(yaml.safe_dump(raw, sort_keys=False))
    return load_config(cfg.path, root=cfg.root)


# Directories whose docs describe the project's own tests or contribution process. Shipping
# one tells the solver how the suite it is graded by is written. `spec/` is deliberately absent:
# for an assembler or compiler the language spec is usually the best usage doc there is.
# `taskgen-*` is this pipeline's own scratch, left in the checkout by an earlier build.
_DOC_DENY = re.compile(
    r"(^|/)(tests?|benchmarks?|bench|fuzz|\.github)/|(^|/)CONTRIBUTING|(^|/)taskgen-", re.IGNORECASE
)


def docs_destination(doc: str) -> str:
    """The name a doc ships under. Flat, because every reader of the docs directory lists it
    non-recursively; path-derived, because `basename` alone lets two READMEs collide."""
    return doc.replace("/", "_")


def _vet_docs(cfg: TaskConfig, docs: list[str]) -> list[str]:
    """Reject a docs allowlist that would ship the wrong thing, before anything is built."""
    src = cfg.checkout
    problems, seen = [], {"help.txt": "(the binary's own --help output)"}
    for doc in docs:
        if doc.startswith(f"{DOCS_STAGE}/") or f"/{DOCS_STAGE}/" in doc:
            problems.append(
                f"{doc}: {DOCS_STAGE}/ is this pipeline's staging copy from an earlier build, not "
                f"repository content; list the original path instead"
            )
        elif _DOC_DENY.search(doc):
            problems.append(f"{doc}: describes the project's own tests or process, not its usage")
        elif not (src / doc).resolve().is_relative_to(src.resolve()):
            problems.append(f"{doc}: resolves outside the checkout")
        elif not (src / doc).is_file():
            problems.append(f"{doc}: not a file in the checkout")
        elif (dest := docs_destination(doc)) in seen:
            problems.append(f"{doc}: would ship as {dest}, already taken by {seen[dest]}")
        else:
            seen[dest] = doc
    if problems:
        raise RuntimeError(f"{cfg.task_id}: analysis listed docs that cannot ship: {problems}")
    return docs


# Where rendered docs wait inside the build context, under the names they ship as.
DOCS_STAGE = "taskgen-docs"
_FENCE = ("```", "~~~")
_SETEXT = re.compile(r"=+|-+")


def _heading_levels(lines: list[str]) -> list[int]:
    """Heading depth per line, 0 for body, in both Markdown heading syntaxes.

    ATX is `## Title`; setext is the title underlined with `===` (level 1) or `---` (level 2),
    and the level lands on the title line so a redaction cuts the underline with it. A line
    inside a fenced code block is body: a shell comment (`# build it first`) must not be
    mistaken for a section boundary.
    """
    fenced, inside = False, []
    for line in lines:
        if line.lstrip().startswith(_FENCE):
            fenced = not fenced
        inside.append(fenced)
    levels = [0] * len(lines)
    for i, line in enumerate(lines):
        if inside[i]:
            continue
        if hashes := re.match(r"(#{1,6})\s", line):
            levels[i] = len(hashes.group(1))
        # A rule under a non-blank line underlines it; under a blank line it is a thematic break.
        elif line.strip() and i + 1 < len(lines) and not inside[i + 1] and _SETEXT.fullmatch(lines[i + 1].strip()):
            levels[i] = 1 if lines[i + 1].lstrip().startswith("=") else 2
    return levels


def _heading_text(line: str) -> str:
    """A heading line reduced to its words, so a redaction may name it in either syntax."""
    return line.strip().lstrip("#").strip()


def redact_sections(text: str, headings: list[str], where: str) -> str:
    """Drop each listed heading and everything under it, down to the next heading of the same or
    higher level. Deletion only — behaviors.yaml quotes docs as evidence, so a shipped line has
    to be a line of the real document."""
    lines = text.splitlines(keepends=True)
    levels = _heading_levels(lines)
    keep = [True] * len(lines)
    for heading in headings:
        want = _heading_text(heading)
        starts = [i for i, line in enumerate(lines) if levels[i] and _heading_text(line) == want]
        if not starts:
            # Name the headings the document does have, so the agent can correct its redaction.
            have = [_heading_text(line) for i, line in enumerate(lines) if levels[i]]
            raise RuntimeError(f"{where}: no heading {heading!r} to redact; this document has {have}")
        for start in starts:
            end = next((j for j in range(start + 1, len(lines)) if 0 < levels[j] <= levels[start]), len(lines))
            keep[start:end] = [False] * (end - start)
    kept = [line for line, wanted in zip(lines, keep) if wanted]
    survivors = iter(lines)
    if not all(line in survivors for line in kept):
        raise RuntimeError(f"{where}: redaction produced a line that is not in the original doc")
    return "".join(kept)


def _render_docs(cfg: TaskConfig) -> None:
    """Write every allowlisted doc, minus the sections the analysis marked as implementation
    detail, into the staging directory the gold stage copies wholesale into /out/docs."""
    src = cfg.checkout
    analysis = load_analysis(cfg)
    docs = _vet_docs(cfg, analysis.get("docs") or [])
    redactions = analysis.get("doc_redactions") or {}
    if unlisted := sorted(set(redactions) - set(docs)):
        raise RuntimeError(f"{cfg.task_id}: doc_redactions name docs that do not ship: {unlisted}")
    stage = src / DOCS_STAGE
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    for doc in docs:
        # Bytes, untouched, when nothing is cut: a doc must not change just by passing through.
        raw = (src / doc).read_bytes()
        if cuts := redactions.get(doc):
            raw = redact_sections(raw.decode(), cuts, f"{cfg.task_id}:{doc}").encode()
        if not raw.strip():
            raise RuntimeError(f"{cfg.task_id}: {doc} has nothing left after redaction; drop it from docs instead")
        (stage / docs_destination(doc)).write_bytes(raw)


def _stage_build_context(cfg: TaskConfig) -> None:
    """Materialize the uniform Dockerfile and stage the agent build recipe + rendered docs
    into the source tree so build_gold/build_cleanroom (unchanged) can build the task."""
    cfg.cleanroom_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATE_DIR / "Dockerfile", cfg.cleanroom_dir / "Dockerfile")
    shutil.copyfile(cfg.repo_dir / "build" / "build.sh", cfg.checkout / "taskgen-build.sh")
    _render_docs(cfg)


def _scan_after_leakage(cfg: TaskConfig) -> dict:
    """Build the cleanroom, then scan it — including that no coverage-instrumented binary leaked."""
    built = build_cleanroom(cfg)
    print("  scanning the solver image for leaked source, binaries and permissions…", flush=True)
    checks = scan_cleanroom(cfg)
    p = docker_run.container_exec_capture(
        cfg.image_ref,
        "find / -xdev -name '*.gcno' -o -name '*.gcda' -o -name 'covcounters*' 2>/dev/null | head -1",
        platform=cfg.platform,
        network="none",
    )
    leaked = (p.stdout + p.stderr).strip()
    checks.append(ScanResult("no coverage instrumentation", not leaked, leaked or "none"))
    # The allowlist is the only record of what was meant to ship; compare it against what did.
    want = {docs_destination(d) for d in load_analysis(cfg).get("docs") or []}
    got = {f.name for f in (cfg.gold_dir / "docs").iterdir()} - {"help.txt"}
    checks.append(ScanResult("every allowlisted doc shipped", want == got, f"listed {sorted(want)}, shipped {sorted(got)}"))
    report = write_scan(cfg, checks) | {"image": built}
    failed = [c.name for c in checks if not c.ok]
    print(f"  {len(checks) - len(failed)}/{len(checks)} image checks pass" + (f" — FAILED: {failed}" if failed else ""), flush=True)
    if not report["passed"]:
        raise RuntimeError(f"{cfg.task_id}: cleanroom leakage scan failed: {[c.name for c in checks if not c.ok]}")
    return report


def _close(started: list[tuple[str, float]]) -> None:
    """Report the wall time of the stage `active` last announced. At most one runs at a time."""
    while started:
        name, t0 = started.pop()
        print(f"✓ {name}  {time.time() - t0:.0f}s", flush=True)


class StageFailed(RuntimeError):
    """A stage refused its own output. Carries the stage name so the CLI can say which."""

    def __init__(self, stage: str, elapsed: float, cause: BaseException):
        super().__init__(str(cause))
        self.stage, self.elapsed, self.cause = stage, elapsed, cause


def create(cfg: TaskConfig, *, start_at: str = "acquire", stop_after: str = "qc") -> dict:
    order = {name: i for i, name in enumerate(STAGES)}
    lo, hi = order[start_at], order[stop_after]
    started: list[tuple[str, float]] = []

    def active(stage: str) -> bool:
        """Announce each active stage; reaching the next one closes out the previous."""
        _close(started)
        if not lo <= order[stage] <= hi:
            return False
        print(f"▶ stage {order[stage] + 1}/{len(STAGES)}  {stage}", flush=True)
        started.append((stage, time.time()))
        return True

    try:
        return _stages(cfg, active, started)
    except StageFailed:
        raise
    except BaseException as exc:
        # Name the stage that died; a bare traceback's top frame is the CLI.
        name, t0 = started[-1] if started else ("?", time.time())
        print(f"\n✗ stage {order.get(name, 0) + 1}/{len(STAGES)}  {name} FAILED after {time.time() - t0:.0f}s", flush=True)
        raise StageFailed(name, time.time() - t0, exc) from exc


def _stages(cfg: TaskConfig, active, started: list) -> dict:
    done: dict[str, object] = {}
    if active("acquire"):
        acquire(cfg)
        cfg = _refine_config(cfg)
        done["acquire"] = {"language": cfg.language}
    if active("build-recipe"):
        done["build_recipe"] = build_recipe(cfg)
    if active("analysis"):
        done["analysis"] = repo_analysis(cfg)
    if active("cleanroom"):
        _stage_build_context(cfg)
        done["gold"] = build_gold(cfg)
        done["cleanroom"] = _scan_after_leakage(cfg)
    if active("tests"):
        done["tests"] = create_tests(cfg)
    if active("package"):
        # Here rather than in `tests`, so recovering from a stale module is a free restart.
        drop_orphan_modules(cfg.test_src / "tests", load_analysis(cfg)["behaviors"])
        done["package"] = package_tests(cfg)
    if active("prune"):
        # The paper's terminal discard step: package already dropped the tests that fail gold
        # or flip between runs; this drops the ones a degenerate program passes. Runs before
        # `behaviors` so behaviors.yaml describes the tests that actually survive.
        done["prune"] = prune_dummy_passing(cfg)
    if active("behaviors"):
        done["behaviors"] = derive_behaviors(cfg)
    if active("qc"):
        report = run_qc(cfg)
        done["qc"] = {"passed": report["passed"], "gates": [(g["name"], g["ok"]) for g in report["gates"]]}
        # Reported, not raised: `taskgen qc` is where a gate failure sets an exit code.
        for gate in report["gates"]:
            if not gate["ok"]:
                print(f"! QC FAILED — {gate['name']}: {gate['detail']}", flush=True)
        if not report["passed"]:
            raise StageFailed("qc", 0.0, RuntimeError(
                f"{cfg.task_id} is built but does not pass QC: "
                + "; ".join(g["name"] for g in report["gates"] if not g["ok"])
                + ". Fix, then re-run `taskgen qc` (free)."
            ))
    _close(started)
    return done
