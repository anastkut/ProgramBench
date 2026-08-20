"""Stage 5 — coverage-guided test-creator loop (paper §A.3.1).

Shards author one pytest module per behavior family in parallel; the merged suite is then
validated against gold, linted, run against degenerate programs, and measured for coverage,
with each shard fed back only its own findings. Runs until coverage target, plateau or cap.
"""

import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from programbench.eval.eval import parse_test_results

from taskgen import docker_run, live
from taskgen.assertion_lint import guidance, lint_source
from taskgen.authoring.agent import run_agent, save_record
from taskgen.authoring.coverage import measure
from taskgen.authoring.images import WORKSPACE_DOCS, ensure_prepared_image, gold_docs
from taskgen.config import PROMPTS_DIR, TaskConfig
from taskgen.package_tests import GOLD_FAIL, retire, stage_branch
from taskgen.qc import balance_findings

JUNIT_SENTINEL = "__TASKGEN_JUNIT_XML__"


def drop_orphan_modules(tests_dir: Path, behaviors: list[dict]) -> list[str]:
    """Delete modules no behavior in this analysis owns; stage 8 refuses a test mapping to none."""
    if not tests_dir.is_dir():
        return []
    owned = {f"{module_name(b['id'])}.py" for b in behaviors}
    dropped = []
    for orphan in sorted(p for p in tests_dir.glob("*.py") if p.name not in owned):
        print(f"  dropping {orphan.name}: no behavior in this analysis owns it", flush=True)
        orphan.unlink()
        dropped.append(orphan.name)
    return dropped


def module_name(behavior_id: str) -> str:
    """Behavior id -> its pytest module name. Public because stage 6 (`derive_behaviors`)
    has to map the packaged modules back onto behavior families the same way."""
    return "test_" + re.sub(r"[^0-9a-zA-Z]+", "_", behavior_id).strip("_")


@dataclass
class Round:
    iteration: int
    n_tests: int
    gold_failures: list[str]
    lint_high: list[str]
    coverage: float
    cost: float


def _families_block(behaviors: list[dict]) -> str:
    return "\n".join(
        f"- `{b['id']}` [{b['importance']}] → module `{module_name(b['id'])}.py`\n"
        f"  {b['description']}\n  evidence: {b['evidence']}"
        for b in behaviors
    )


def _docs_block(cfg: TaskConfig) -> str:
    """Name the solver's documents; the shard reads them from `WORKSPACE_DOCS` in its own container."""
    listed = ", ".join(f"`{p.name}`" for p in sorted(gold_docs(cfg).iterdir()))
    return f"`{WORKSPACE_DOCS}/` holds exactly those documents: {listed}."


def _harvest_block(paths: list[str]) -> str:
    """Point the shard at the repo's own behavioral tests to port (paper §A.3.1 harvesting)."""
    if not paths:
        return ""
    # Paths arrive repo-relative from `load_analysis`; the source is mounted at /work here.
    listed = "\n".join(f"- `/work/{p}`" for p in paths)
    return (
        "## Existing tests in this repository\n\n"
        "These files hold the project's own behavioral tests. Read them and port any case that "
        "exercises a family you own — an upstream test encodes behavior the maintainers care "
        "about, which is exactly what this suite should check. Re-derive each expected value by "
        "running the program yourself (upstream harnesses differ from ours), and write the "
        "result as a normal pytest test that obeys the assertion rules above. Skip anything "
        "that tests internals rather than observable behavior.\n\n" + listed
    )


def _run_suite_against_gold(cfg: TaskConfig) -> tuple[list[str], int]:
    """Failing test names and the total, from `test_repeats` runs against the gold binary.

    Driven through the same `eval/` tree and `run.sh` the evaluator uses, at the same
    `/workspace/executable` path — programs print `argv[0]`, so any other path bakes the wrong
    string into expected output and the test fails at package time.
    """
    repeats = cfg.test_repeats
    print(f"  running the suite {repeats}x against the reference binary…", flush=True)
    runs = "".join(
        f"bash eval/run.sh >/tmp/run{i}.log 2>&1; cp eval/results.xml /tmp/r{i}.xml 2>/dev/null; "
        for i in range(repeats)
    )
    dump = "".join(f"printf '\\n{JUNIT_SENTINEL}\\n'; cat /tmp/r{i}.xml 2>/dev/null; " for i in range(repeats))
    with tempfile.TemporaryDirectory() as tmp:
        staged = stage_branch(cfg, Path(tmp))
        result = docker_run.exec_with_inputs(
            ensure_prepared_image(cfg),
            f"cd /workspace && {runs}{dump}",
            platform=cfg.platform,
            inputs=[(staged / "eval", "/workspace/eval")],
            timeout=2400,
        )
    return _failures_across_runs(result.stdout)


def _failures_across_runs(stdout: str) -> tuple[list[str], int]:
    """Tests that failed in any run, or that disagreed between runs.

    A test whose result changes between identical runs makes a solver's score depend on luck, so
    it is reported as a failure for the loop to repair.
    """
    parts = stdout.split(f"\n{JUNIT_SENTINEL}\n")[1:]
    runs = []
    for xml in parts:
        if xml.strip():
            parsed = parse_test_results(xml, branch="creator")
            runs.append({t.name: t.is_resolved for t in parsed.test_results})
    if not runs:
        return ["<suite did not run>"], 0
    flaky = {name for name in runs[0] if any(run.get(name) != runs[0][name] for run in runs[1:])}
    failed = {name for run in runs for name, ok in run.items() if not ok} - flaky
    # Labelled, so a shard rewrites the unstable assertion instead of re-asserting the same value.
    labelled = [f"{name}  [UNSTABLE: passed one run and failed an identical rerun]" for name in sorted(flaky)]
    return sorted(failed) + labelled, len(runs[0])


def _dummy_passes(cfg: TaskConfig, tests_dir: Path) -> list[str]:
    """Tests a program implementing nothing still passes, phrased as lint findings so the
    shard that wrote them strengthens them rather than losing them to the prune."""
    from taskgen.prune import DUMMY_CANDIDATES

    if not any(tests_dir.glob("test_*.py")):
        return []
    image = ensure_prepared_image(cfg)
    findings: list[str] = []
    print(f"  checking the suite against {len(DUMMY_CANDIDATES)} degenerate programs…", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        staged = stage_branch(cfg, Path(tmp))
        for name, body in DUMMY_CANDIDATES.items():
            result = docker_run.exec_with_inputs(
                image,
                f"cd /workspace\n{body}\nbash eval/run.sh >/tmp/d.log 2>&1\n"
                f"printf '\\n{JUNIT_SENTINEL}\\n'; cat eval/results.xml 2>/dev/null",
                platform=cfg.platform,
                inputs=[(staged / "eval", "/workspace/eval")],
                timeout=1800,
            )
            parsed = [x for x in result.stdout.split(f"\n{JUNIT_SENTINEL}\n")[1:] if x.strip()]
            if not parsed:
                # No JUnit XML means the suite never ran; returning [] would certify the round
                # clean on a container failure.
                raise RuntimeError(
                    f"{cfg.task_id}: the '{name}' degenerate program produced no test results; "
                    f"the suite did not run. Last output: {result.stdout[-500:]}"
                )
            for xml in parsed:
                for t in parse_test_results(xml, branch="creator").test_results:
                    if t.is_resolved:
                        findings.append(
                            f"{t.name}: passes against a program that only does `{name}` — "
                            "assert on output the real program has to produce"
                        )
    return sorted(set(findings))


def _pull_modules(run, behaviors: list[dict], dest: Path) -> int:
    """Collect one shard's modules. Only this shard's families are replaced, so concurrent
    shards never clobber each other's output."""
    dest.mkdir(parents=True, exist_ok=True)
    written = {b["id"]: run.files.get(f"/work/tests/{module_name(b['id'])}.py") for b in behaviors}
    if not any(written.values()):
        # A shard that produced nothing (cost limit, crash) failed its round; keep the modules it
        # validated in an earlier one.
        return 0
    n = 0
    for b in behaviors:
        name = f"{module_name(b['id'])}.py"
        if written[b["id"]]:
            (dest / name).write_text(written[b["id"]])
            n += 1
        elif (dest / name).exists():
            (dest / name).unlink()  # the shard dropped this family; do not package a stale module
    return n


def _lint(tests_dir: Path) -> list[str]:
    high: list[str] = []
    for path in sorted(tests_dir.glob("test_*.py")):
        high += [f"{path.name}: {f}" for f in lint_source(path.read_text())]
    return high


def _shards(behaviors: list[dict], size: int) -> list[list[dict]]:
    return [behaviors[i : i + size] for i in range(0, len(behaviors), size)] or [behaviors]


def _snapshot(tests_dir: Path) -> dict[str, str]:
    return {p.name: p.read_text() for p in tests_dir.glob("test_*.py")}


def _restore(tests_dir: Path, files: dict[str, str]) -> None:
    for old in tests_dir.glob("test_*.py"):
        old.unlink()
    for name, content in files.items():
        (tests_dir / name).write_text(content)


def _bad_tests(findings: list[str]) -> set[str] | None:
    """The `module.test` each finding names, from either shape (`mod.py: test: rule — why` and
    `eval.tests.mod.test  [UNSTABLE: …]`), or None if one names no test — deletion cannot fix that."""
    names: set[str] = set()
    for finding in findings:
        head = [part.strip() for part in finding.split("  [")[0].split(": ")]
        name = f"{head[0][:-3]}.{head[1]}" if head[0].endswith(".py") and len(head) > 1 else head[0]
        name = ".".join(name.rsplit(".", 2)[-2:])  # `_delete_retired` reads only the last two parts
        if "." not in name or not name.rsplit(".", 1)[-1].startswith("test_"):
            return None
        names.add(name)
    return names


def create_tests(cfg: TaskConfig) -> dict:
    from taskgen.authoring.repo_analysis import load_analysis
    from taskgen.prune import _delete_retired

    analysis = load_analysis(cfg)
    behaviors = analysis["behaviors"]
    # Stage 3's primer saves every shard from rediscovering the basics in its own container. An
    # analysis without one leaves the probe baked into the prepared image to carry it alone.
    primer = str(analysis.get("primer") or "").strip()
    primer_block = f"What the analysis agent learned about driving this program:\n\n{primer}" if primer else ""
    harvest_block = _harvest_block(analysis.get("harvestable_tests") or [])
    # The shard can read the source, the solver cannot; the solver's docs are how a shard judges
    # whether an expected value is discoverable.
    docs_block = _docs_block(cfg)
    tests_dir = cfg.test_src / "tests"
    prompt_tmpl = (PROMPTS_DIR / "test-creation.md").read_text()
    out = cfg.repo_dir / "tests-log"
    out.mkdir(parents=True, exist_ok=True)
    # Round x shard names them, so a shorter or differently sharded re-run orphans the old ones.
    for stale in out.glob("agent-*.traj.json"):
        stale.unlink()
    # Compile once up front; every shard and every check below boots this image.
    image = ensure_prepared_image(cfg)
    shards = _shards(behaviors, cfg.authoring.families_per_shard)

    rounds: list[Round] = []
    records: list[dict] = []
    gold_failures: list[str] = []
    lint_high: list[str] = []
    cov = None
    prefix = ""
    if any(tests_dir.glob("test_*.py")):
        gold_failures, _ = _run_suite_against_gold(cfg)
        lint_high = _lint(tests_dir) + _dummy_passes(cfg, tests_dir)
        cov = measure(cfg) if not gold_failures else None
        prefix = "An existing suite was recovered from an interrupted run. Repair these files in place.\n\n"
    best: dict | None = None  # {"files", "cov", "n_tests"} of the best clean round kept so far
    last_snapshot: dict[str, str] | None = None
    clean_rounds = 0
    # A round that dies must not leave its half-written suite on disk: restore the best validated
    # one before the failure propagates, so the work is still there to resume from.
    try:
        for i in range(cfg.authoring.max_test_iterations):
            # A repair round fixes named defects only, so a shard with none has no work and sits
            # out with its files untouched. If nothing maps to any shard, every shard runs.
            scopes = [_shard_scope(chunk, gold_failures, lint_high) for chunk in shards]
            repair_round = bool(gold_failures or lint_high) and any(f or line for f, line in scopes)
            # A family under its importance share steers the growth round, fixing skew as it is written.
            on_disk = {p.stem: p.read_text().count("\ndef test_") for p in tests_dir.glob("test_*.py")}
            starved = balance_findings(behaviors, {b["id"]: on_disk.get(module_name(b["id"]), 0) for b in behaviors})[0]

            def _shard_run(indexed: tuple[int, list[dict]]):
                k, chunk = indexed
                mine_failures, mine_lint = scopes[k]
                mine_starved = [f for f in starved if f.split(":")[0] in {b["id"] for b in chunk}]
                if repair_round and not (mine_failures or mine_lint):
                    return None
                # A shard is given only the modules it owns, so it cannot overwrite a sibling's
                # work and the suite it runs pytest against is exactly the part that gets merged.
                with tempfile.TemporaryDirectory() as staged:
                    own = [
                        f"{module_name(b['id'])}.py"
                        for b in chunk
                        if (tests_dir / f"{module_name(b['id'])}.py").exists()
                    ]
                    for name in own:
                        shutil.copyfile(tests_dir / name, Path(staged) / name)
                    return run_agent(
                        stage=f"test_creator#{i + 1}.{k + 1}",
                        image=image,
                        platform=cfg.platform,
                        task=prompt_tmpl.format(
                            binary=cfg.builder_output,
                            repository=cfg.repository,
                            primer=primer_block,
                            docs=docs_block,
                            harvest=harvest_block,
                            families=_families_block(chunk),
                            # Rendered from the linter itself, so a rule can never be enforced
                            # without also being taught.
                            assertion_rules=guidance(),
                            feedback=prefix + _feedback(mine_failures, mine_lint, cov, k, len(shards), mine_starved),
                        ),
                        want_files=[f"/work/tests/{module_name(b['id'])}.py" for b in chunk],
                        model_name=cfg.authoring.model,
                        trajectory_path=out / f"agent-{i + 1}.{k + 1}.traj.json",
                        extra_inputs=[(Path(staged), "/work/tests")] if own else None,
                        setup_commands=["mkdir -p /work/tests"],
                        workdir="/work",
                        network="bridge",
                        cost_limit=cfg.authoring.cost_limit_per_stage,
                    )

            # Shards own disjoint behavior families, so they can author concurrently: each keeps a
            # small context and only sees the feedback for its own modules.
            banked = f"{best['n_tests']} tests banked and clean" if best else "no clean suite yet"
            print(f"  round {i + 1}/{cfg.authoring.max_test_iterations} writing tests — {banked}", flush=True)
            # Rows name the behaviors a shard owns; a shard that sits out gets no row.
            working = [k for k, s in enumerate(scopes) if not repair_round or any(s)]
            roster = {f"test_creator#{i + 1}.{k + 1}": ", ".join(b["id"] for b in shards[k]) for k in working}
            with live.shards(roster), ThreadPoolExecutor(max_workers=len(shards)) as pool:
                runs = list(pool.map(_shard_run, enumerate(shards)))
            prefix = ""

            n = 0
            for chunk, run in zip(shards, runs):
                if run is None:
                    continue  # shard sat out a repair round; its modules stay as validated
                records.append(run.record())
                n += _pull_modules(run, chunk, tests_dir)

            snapshot = _snapshot(tests_dir)
            if n and best is not None and snapshot == last_snapshot:
                break  # the shards reproduced the validated suite verbatim; another round cannot improve it
            last_snapshot = snapshot

            if n:
                # Gold and coverage both just run the suite; nothing they do conflicts, so overlap them.
                with ThreadPoolExecutor(max_workers=2) as pool:
                    pending_gold = pool.submit(_run_suite_against_gold, cfg)
                    pending_cov = pool.submit(measure, cfg)
                    gold_failures, n_tests = pending_gold.result()
                    cov = pending_cov.result()
                lint_high = _lint(tests_dir) + _dummy_passes(cfg, tests_dir)
                if gold_failures:
                    cov = None  # coverage of a suite that does not pass gold is not meaningful
            else:
                gold_failures, n_tests, lint_high, cov = (
                    ["<no modules produced>"],
                    0,
                    [],
                    None,
                )
            cov_pct = cov.percent if cov else 0.0
            spent = sum(r.cost for r in runs if r is not None)
            rounds.append(Round(i + 1, n_tests, gold_failures[:20], lint_high[:20], cov_pct, spent))
            # Only a clean round replaces the banked suite, so say whether this one survived.
            dirty = gold_failures or lint_high or n == 0
            outcome = f"{len(gold_failures)} failing, {len(lint_high)} weak — {'discarded' if dirty else 'kept'}"
            print(f"  → {n_tests} tests, {outcome}, ${spent:.2f} spent", flush=True)

            if dirty:
                continue

            # Clean round. Banked only if it is no worse on (coverage, size): a later dirty or
            # weaker round can never lose an earlier suite, and equal coverage must not buy a
            # smaller one — with no coverage signal every round ties at 0.0.
            prev_best = best["cov"] if best else -1.0
            if best is None or (cov_pct, n_tests) >= (prev_best, best["n_tests"]):
                best = {"files": _snapshot(tests_dir), "cov": cov_pct, "n_tests": n_tests}
            clean_rounds += 1
            if lint_high:
                continue
            has_cov = bool(cov and cov.available)
            if has_cov and cov.percent >= cfg.authoring.coverage_target * 100:
                break
            # Plateau: stop only after a prior clean round that this one did not improve on.
            if has_cov and prev_best >= 0.0 and cov_pct <= prev_best + 1.0:
                break
            # No coverage signal for this language: there is nothing to steer the next round with,
            # so stop after a repair round instead of paying the full iteration cap blind.
            if not has_cov and clean_rounds >= 2:
                break

    except BaseException:
        if best:
            _restore(tests_dir, best["files"])
        save_record(records, out / "records.json")
        raise

    # Test granularity (paper §2.2): keep the larger suite minus the tests its findings name, else the best clean round.
    from_gold = _bad_tests(gold_failures) if rounds else None
    from_lint = _bad_tests(lint_high) if rounds else None
    # Only deterministic findings retire a test: gold failures and the assertion linter. No model
    # verdict reaches this path -- `taskgen judge` reports on the finished suite and edits nothing.
    salvaged: set[str] = set()
    if from_gold is not None and from_lint is not None:
        retired = from_gold | from_lint
        kept = rounds[-1].n_tests - len(retired)
        if retired and kept > (best["n_tests"] if best else 0):
            _delete_retired(cfg, retired)
            best = {"files": _snapshot(tests_dir), "cov": rounds[-1].coverage, "n_tests": kept}
            salvaged = retired
    if best is not None:
        _restore(tests_dir, best["files"])
    save_record(records, out / "records.json")
    manifest = {
        "task_id": cfg.task_id,
        "iterations": len(rounds),
        "shards": len(shards),
        "n_tests": best["n_tests"] if best else 0,
        "coverage": best["cov"] if best else 0.0,
        "converged": best is not None,
        # Summed over agent runs, not rounds: an early-breaking round never reaches `rounds`.
        "cost": round(sum(r.get("cost", 0.0) for r in records), 4),
        "retired_gold_fail": [retire(n, GOLD_FAIL) for n in sorted(salvaged & (from_gold or set()))],
        "retired_weak": sorted(salvaged - (from_gold or set())),
        "rounds": [vars(r) for r in rounds],
    }
    (out / "test-creation.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def _finding_module(finding: str) -> str:
    """The module a finding names, from either shape (`eval.tests.mod.test  [UNSTABLE: …]` and
    `mod.py: test: rule — why`), or "" when it names none, which matches no shard."""
    head = finding.split("  [")[0].split(": ")[0].strip()
    if head.endswith(".py"):
        return head[:-3]
    parts = head.split(".")
    return parts[-2] if len(parts) >= 2 else ""


def _shard_scope(chunk: list[dict], gold_failures: list[str], lint_high: list[str]) -> tuple[list[str], list[str]]:
    """The failures and lint findings that belong to this shard's own modules.

    Matched on the module a finding names rather than by substring (`test_cli` is a substring of
    `test_cli_errors`), so a shard is never shown a module it does not own.
    """
    mods = {module_name(b["id"]) for b in chunk}
    return (
        [f for f in gold_failures if _finding_module(f) in mods],
        [line for line in lint_high if _finding_module(line) in mods],
    )


def _feedback(gold_failures: list[str], lint_high: list[str], cov, shard: int = 0, shards: int = 1, starved=()) -> str:
    """Either a repair round or a growth round, never both.

    Growing while repairing does not converge: each new batch of tests introduces fresh
    violations, so anything left to repair withholds the coverage hint.
    """
    if gold_failures or lint_high:
        parts = [
            "This is a REPAIR round. Fix exactly the problems listed below and nothing else. "
            "Do NOT add new tests and do NOT write new test functions this round — adding tests "
            "while repairing is why this suite has not converged. Every listed item must be gone."
        ]
        if gold_failures:
            parts.append(
                "These tests FAILED against the real program — fix or remove them. A test marked "
                "UNSTABLE produced different results on two identical runs: it is asserting on "
                "something the program does not actually guarantee (iteration order of an "
                "unordered collection, a timestamp, a path). Assert only what is guaranteed — "
                "sort the output, or check the set of lines rather than their order:\n  "
                + "\n  ".join(gold_failures[:30])
            )
        if lint_high:
            parts.append(
                "These tests are rejected by the suite linter or the review model. Each line names the "
                "rule it broke; a `judge` rule explains itself, the rest are in the assertion rules above. "
                "Rewrite the test to satisfy it — do not rename or move it:\n  " + "\n  ".join(lint_high[:30])
            )
        return "\n\n".join(parts)
    parts = ["Add tests to raise coverage:\n" + cov.hint(shard, shards)] if cov is not None else []
    if starved:
        # Coverage can be unavailable for a whole language; the importance split still says where to grow.
        parts.append("Grow these families of yours, under-tested for their importance:\n  " + "\n  ".join(starved))
    return "\n\n".join(parts) or "(first round)"
