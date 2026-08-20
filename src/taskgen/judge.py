"""LLM-as-judge QC (take-home step 5): advisory review of each behavior family's tests.

One agent per family, inside the solver's own image and as the solver's own user: the docs
are files it can grep and the binary is a program it can run, so "is this documented?" and
"could a solver discover this?" are commands rather than guesses. It flags tests that look
unfair or prescriptive. Advisory only -- it blocks no gate and edits no test; the
deterministic gates in qc.py stay the authority.
"""

import hashlib
import json
import tempfile
from pathlib import Path

from taskgen import docker_run
from taskgen.authoring.repo_analysis import load_analysis
from taskgen.authoring.test_creator import module_name
from taskgen.config import TaskConfig
from taskgen.llm import parse_json_reply

JUDGE_TAG = "v1"


def _verdict(family: dict, reply: str, why: str) -> dict:
    """One family's verdict. A family that produced nothing carries an `error` and no `tests`,
    so the report counts it as unreviewed instead of as reviewed-and-clean."""
    parsed = parse_json_reply(reply) if reply.strip() else {"error": why}
    tests = parsed.get("tests")
    if "tests" in parsed and not (isinstance(tests, list) and all(isinstance(t, dict) for t in tests)):
        # A malformed `tests` marks the family unreviewed rather than raising mid-sweep.
        parsed = {k: v for k, v in parsed.items() if k != "tests"}
        parsed["error"] = f"tests is not a list of objects: {str(tests)[:120]}"
    return {"family": family["id"], "importance": family["importance"], **parsed}


def _axis(test: dict) -> str:
    """Which of the three questions this test failed, so a finding says what to do about it."""
    failed = [
        name
        for name, hit in (
            ("unfair", test.get("fair") is False),
            ("prescriptive", test.get("prescriptive")),
            ("unstable", test.get("unstable")),
        )
        if hit
    ]
    return "+".join(failed) or "judge"


# The rubric asks three questions per test; a key the model omitted was never answered.
_AXES = ("fair", "prescriptive", "unstable")


def unanswered_axes(tests: list) -> dict[str, int]:
    """How many reviewed tests left each rubric axis unanswered."""
    return {a: sum(1 for t in tests if isinstance(t, dict) and a not in t) for a in _AXES}


def _no_verdict(verdicts: list[dict]) -> list[str]:
    """The families whose review produced no test list at all."""
    return [v["family"] for v in verdicts if "tests" not in v]


CLEANROOM_RUBRIC = """\
You are reviewing behavioral tests for a reverse-engineering benchmark from inside the solver's
own container: `/workspace/executable` and `/workspace/docs/`, no source, no tests.

The program is the specification. Undocumented does not mean undiscoverable -- if running the
program reveals a value, a test may pin it, including the exact bytes it writes to stdout,
stderr or an output file.

Establish every claim before making it: search `/workspace/docs/` before calling something
undocumented, run the command before calling a value undiscoverable.

The family's evidence below must resolve in those docs or that output. Evidence naming
something absent makes the family unfair however its tests are written; check it first.

Judge each test function in `{module}.py`:
- fair: can you reach this expected value from the docs plus the program? Say which command
  or document revealed it.
- prescriptive: does it pin something unobservable from outside -- source layout, names, the
  algorithm chosen, memory or speed? Emitted bytes never are.
- unstable: could the value differ on a second run or a busier machine -- elapsed time,
  timestamps, pids, temp paths, addresses?
- note: one line, the evidence you checked; "" if fine.

## Behavior family
id: {fam_id}
description: {description}
discoverability evidence: {evidence}

Write `{workdir}/verdict.json` as {{"evidence_resolves": bool, "evidence_note": str,
"tests": [{{"name": str, "fair": bool, "prescriptive": bool, "unstable": bool, "note": str}}]}}
covering every test function, then submit.
"""


def _judge_image(cfg: TaskConfig, module: Path, workdir: str, base_digest: str) -> str:
    """The cleanroom defaulting to the solver's user; as root the judge could read the binary.

    The module is baked in `--chown=agent` so the judge owns it. The tag keys on the module
    bytes and the base image, so an edited test or a rebuilt cleanroom is not reused.
    """
    key = hashlib.sha256(module.read_bytes() + base_digest.encode()).hexdigest()[:12]
    tag = f"taskgen-judge/{cfg.task_id}:{JUDGE_TAG}-{module.stem}-{key}"
    if docker_run.run(["image", "inspect", tag], check=False).returncode == 0:
        return tag
    with tempfile.TemporaryDirectory() as ctx:
        (Path(ctx) / module.name).write_bytes(module.read_bytes())
        dockerfile = Path(ctx) / "Dockerfile"
        dockerfile.write_text(
            f"FROM {cfg.image_ref}\n"
            f"COPY --chown=agent:agent {module.name} {workdir}/{module.name}\n"
            f"USER agent\nWORKDIR {workdir}\n"
        )
        docker_run.build_image(Path(ctx), dockerfile, tag, platform=cfg.platform, label=f"judge {module.stem}")
    return tag


def judge_cleanroom(
    cfg: TaskConfig, model: str, *, families: list[str] | None = None, cost_limit: float = 3.0, per_family: float = 0.5
) -> dict:
    """Run the rubric as an agent in the solver's image; write and return the report.

    The module is mounted rather than pasted, so neither the docs nor the tests pass through
    a prompt that something could truncate.
    """
    from taskgen.authoring.agent import run_agent

    behaviors = [b for b in load_analysis(cfg)["behaviors"] if not families or b["id"] in families]
    tests_dir = cfg.test_src / "tests"
    workdir = "/home/agent/review"
    # Read once: the same digest keys the per-family images and is recorded as what judged them.
    base_digest = docker_run.image_digest(cfg.image_ref)
    log = cfg.repo_dir / "judge-log"
    verdicts, findings, records, cost, skipped = [], [], [], 0.0, []
    out = cfg.qc_dir / "judge.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    def save() -> dict:
        """Written after every family, so a sweep that dies part-way keeps the verdicts so far."""
        no_verdict = _no_verdict(verdicts)
        report = {
            "task_id": cfg.task_id,
            "model": model,
            "mode": "cleanroom",
            # An agentic judge is not reproducible, so record what produced this verdict.
            "image": cfg.image_ref,
            "image_digest": base_digest,
            # Which families were asked for: a filtered sweep must not read as a full one.
            "families_requested": sorted(families) if families else "all",
            "n_families": len(verdicts) - len(no_verdict),
            "n_reviewed": sum(len(v.get("tests") or []) for v in verdicts),
            "axes_unanswered": unanswered_axes([t for v in verdicts for t in (v.get("tests") or [])]),
            "n_flagged": len(findings),
            "findings": findings,
            # Kept apart: evidence the judge resolved as absent, versus evidence it never answered.
            "evidence_unresolved": [v["family"] for v in verdicts if v.get("evidence_resolves") is False],
            "evidence_unchecked": [v["family"] for v in verdicts if "evidence_resolves" not in v],
            "cost": round(cost, 4),
            "cost_limit": cost_limit,
            "per_family_limit": per_family,
            "skipped_over_budget": skipped,
            "no_verdict": no_verdict,
            "runs": records,
            "verdicts": verdicts,
        }
        out.write_text(json.dumps(report, indent=2))
        return report

    for b in behaviors:
        module = tests_dir / f"{module_name(b['id'])}.py"
        if not module.exists():
            continue
        if cost_limit and cost >= cost_limit:
            skipped.append(b["id"])
            continue
        run = run_agent(
            stage=f"judge#{module_name(b['id'])}",
            image=_judge_image(cfg, module, workdir, base_digest),
            platform=cfg.platform,
            task=CLEANROOM_RUBRIC.format(
                module=module_name(b["id"]),
                fam_id=b["id"],
                description=b["description"],
                evidence=b["evidence"],
                workdir=workdir,
            ),
            want_files=[f"{workdir}/verdict.json"],
            model_name=model,
            trajectory_path=log / f"{module_name(b['id'])}.traj.json",
            workdir=workdir,
            # The model call is host-side; the container needs no egress and must not fetch docs.
            network="none",
            cost_limit=per_family,
        )
        cost += run.cost
        records.append({"family": b["id"], "cost": round(run.cost, 4), "calls": run.n_calls, "exit": run.exit_status})
        verdicts.append(
            _verdict(
                b,
                run.files.get(f"{workdir}/verdict.json") or "",
                f"the judge wrote no verdict.json (exit_status={run.exit_status})",
            )
        )
        findings += [
            # Which axis failed, because they call for different repairs: an unfair test needs
            # deleting, a prescriptive one rewriting, an unstable one only its brittle value relaxed.
            f"{module_name(b['id'])}.py: {t.get('name')}: {_axis(t)} — {t.get('note')}"
            for t in verdicts[-1].get("tests", [])
            if t.get("fair") is False or t.get("prescriptive") or t.get("unstable")
        ]
        print(f"  {len(verdicts)}/{len(behaviors)} {b['id']}: {len(findings)} flagged, ${cost:.2f} spent", flush=True)
        save()
    return save()
