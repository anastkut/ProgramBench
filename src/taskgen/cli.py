import os
from pathlib import Path

import typer

from taskgen.config import DEFAULT_SOLVER_MODEL

# pretty_exceptions off: the framed, source-quoting traceback buries the one line that matters.
app = typer.Typer(name="taskgen", no_args_is_help=True, add_completion=False, pretty_exceptions_enable=False)

TASK_HELP = "Task id, or a prefix of it, or a prefix of the binary name"


def _reported(fn):
    """Print an expected failure as one line, not a stack. TASKGEN_TRACEBACK=1 for the stack."""
    import functools

    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except (typer.Exit, typer.Abort):
            raise  # typer.Exit subclasses RuntimeError; it is the normal exit path
        except (RuntimeError, OSError, KeyError) as exc:
            if os.environ.get("TASKGEN_TRACEBACK"):
                raise
            # A missing file here is almost always a stage that has not run yet, not a crash.
            hint = (
                f"missing {exc.filename} — an earlier stage has not run for this task"
                if isinstance(exc, OSError) and exc.filename
                else f"missing key {exc}" if isinstance(exc, KeyError) else str(exc)
            )
            typer.echo(f"\n{hint}\n\nTASKGEN_TRACEBACK=1 for the stack.")
            raise typer.Exit(1) from None

    return wrapper


def _tasks(select: list[str], *, built_only: bool = False) -> list:
    """Every task with a config, or those whose id matches a selector.

    An unparseable config is skipped, not fatal. `built_only` drops tasks with no
    `behaviors.yaml`, which is what "every task" must mean while one is mid-build.
    """
    from taskgen.config import REPO_ROOT, load_config

    found = {}
    for path in sorted((REPO_ROOT / "configs").glob("*.yaml")):
        try:
            cfg = load_config(path)
        except Exception as exc:
            typer.echo(f"skipping {path.name}: {exc}")
            continue
        found[cfg.task_id] = cfg
    if not found:
        raise typer.BadParameter(f"no usable task configs under {REPO_ROOT / 'configs'}")
    if not select:
        usable = [c for c in found.values() if not built_only or (c.task_dir / "behaviors.yaml").exists()]
        if not usable:
            raise typer.BadParameter("no built tasks yet — run `taskgen create <repo-url>` first")
        for cfg in found.values():
            if cfg not in usable:
                typer.echo(f"skipping {cfg.task_id}: not built yet")
        return usable
    chosen = {}
    for want in select:
        # `arithy__packcc.78e65e6` is selectable as itself, as a prefix, or as `packcc` — the
        # name a person actually uses. Never guess: two matches is an error, not a coin flip.
        matches = [t for t in found if t == want or t.startswith(want) or t.split("__")[-1].startswith(want)]
        if len(matches) != 1:
            raise typer.BadParameter(
                f"{want!r} matches {len(matches)} tasks ({', '.join(sorted(matches)) or 'none'}); "
                f"available: {', '.join(sorted(found))}"
            )
        chosen[matches[0]] = found[matches[0]]
    return list(chosen.values())


def _task(select: str):
    return _tasks([select])[0]


def _summary(stage: str, r: object) -> tuple[str, float]:
    """One readable line per stage, and what that stage spent."""
    if not isinstance(r, dict):
        return str(r)[:80], 0.0
    cost = float(r.get("cost") or 0.0)
    n = r.get("n_tests")
    if stage == "acquire":
        return f"{r.get('language')} repository cloned", cost
    if stage == "build_recipe":
        extra = "" if r.get("has_coverage_recipe") else ", no coverage recipe"
        return f"builds on attempt {r.get('attempts')}{extra}", cost
    if stage == "analysis":
        ex = len(r.get("examples") or [])
        warn = "" if ex else " — none capture output bytes"
        return f"{len(r.get('behaviors') or [])} behaviors, {ex} recorded examples{warn}", cost
    if stage == "gold":
        return f"reference binary built, {len(r.get('docs') or [])} docs for the solver", cost
    if stage == "cleanroom":
        ok = sum(1 for c in r.get("checks") or [] if c.get("ok"))
        return f"solver image built, {ok}/{len(r.get('checks') or [])} checks pass", cost
    if stage == "tests":
        cov = f"{r['coverage']:.0f}% covered" if r.get("coverage") else "coverage unavailable"
        kept = "" if r.get("converged") else " — NO CLEAN ROUND"
        return f"{n} tests over {r.get('iterations')} round(s), {cov}{kept}", cost
    if stage == "package":
        retired = r.get("n_retired") or 0
        return f"{n} tests kept" + (f", {retired} retired as unreliable" if retired else ""), cost
    if stage == "prune":
        cut = r.get("n_pruned") or 0
        return f"{r.get('n_after')} tests kept" + (f", {cut} a do-nothing program passed" if cut else ""), cost
    if stage == "behaviors":
        return f"{r.get('n_behaviors')} behavior families over {n} tests", cost
    if stage == "qc":
        gates = r.get("gates") or []
        bad = [g[0] for g in gates if not g[1]]
        return f"{len(gates) - len(bad)}/{len(gates)} gates pass" + (f" — FAILED: {', '.join(bad)}" if bad else ""), cost
    return ", ".join(f"{k}={v}" for k, v in r.items() if isinstance(v, (int, float, str)))[:80], cost


@app.command()
def create(
    target: str = typer.Argument(..., help="GitHub repo URL to build from, or a task id to resume"),
    ref: str = typer.Option("HEAD", "--ref", help="Commit / tag / branch to pin (new tasks only)"),
    binary: str = typer.Option("", "--binary", help="Name of the program the build produces (new tasks only)"),
    start_at: str = typer.Option("acquire", "--start-at", help="Resume from a stage"),
    stop_after: str = typer.Option("qc", "--stop-after", help="Stop after a stage"),
) -> None:
    """Turn a repo into a ProgramBench task, end to end."""
    from taskgen.authoring.create import STAGES
    from taskgen.authoring.create import create as run
    from taskgen.config import generate_config, load_config

    for name, value in (("--start-at", start_at), ("--stop-after", stop_after)):
        if value not in STAGES:
            raise typer.BadParameter(f"{name}: unknown stage {value!r}; stages are {' '.join(STAGES)}")
    # A reversed range selects no stages, which otherwise runs nothing and reports success.
    if STAGES.index(start_at) > STAGES.index(stop_after):
        raise typer.BadParameter(f"--start-at {start_at} is after --stop-after {stop_after}; nothing would run")
    # A repo is the only form with a slash (`owner/repo` or a full URL); everything else selects
    # an existing task, including short names like `customasm`.
    cfg = load_config(generate_config(target, ref=ref, binary=binary)) if "/" in target else _task(target)
    from taskgen.authoring.create import StageFailed

    typer.echo(f"Building task {cfg.task_id} from {cfg.repository}")
    try:
        done = run(cfg, start_at=start_at, stop_after=stop_after)
        typer.echo("")
        spent = 0.0
        for stage, result in done.items():
            line, cost = _summary(stage, result)
            spent += cost
            typer.echo(f"  {stage:13s} {line}" + (f"   ${cost:.2f}" if cost else ""))
        if spent:
            typer.echo(f"  {'total':13s} {'':<52}${spent:.2f}")
        typer.echo(f"\nTask at tasks/{cfg.task_id}/ — details under artifacts/")
    except StageFailed as failed:
        # An expected outcome, not a crash. TASKGEN_TRACEBACK=1 for the stack.
        typer.echo(f"\n{failed}\n")
        typer.echo(
            f"Resume with:  taskgen create {cfg.task_id.split('__')[-1].split('.')[0]} --start-at {failed.stage}"
        )
        if os.environ.get("TASKGEN_TRACEBACK"):
            raise failed.cause
        raise typer.Exit(1) from None


@app.command()
@_reported
def preflight(
    task: str = typer.Argument(..., help=TASK_HELP),
    model: str = typer.Option("anthropic/claude-sonnet-4-5-20250929", "--model", "-m", help="litellm gate model"),
    solver_model: str = typer.Option(
        DEFAULT_SOLVER_MODEL, "--solver-model", help="Model the task will be scored against; the memorization gate asks this one"
    ),
    cost_limit: float = typer.Option(0.50, "--cost-limit", help="Cap per gate call"),
) -> None:
    """Refuse a repo the solver environment or the model already covers. Run before paying."""
    from taskgen.preflight import preflight as run

    report = run(_task(task), model, solver_model=solver_model, cost_limit=cost_limit)
    for gate in report["gates"]:
        typer.echo(f"[{'ok' if gate['ok'] else 'BLOCK'}] {gate['name']}: {gate['detail']}")
    typer.echo(f"cost ${report['cost']}")
    raise typer.Exit(0 if report["passed"] else 1)


@app.command()
@_reported
def qc(task: str = typer.Argument(..., help=TASK_HELP)) -> None:
    """Check a built task against every quality gate."""
    from taskgen.qc import run_qc

    report = run_qc(_task(task))
    for gate in report["gates"]:
        typer.echo(f"[{'ok' if gate['ok'] else 'FAIL'}] {gate['name']}: {gate['detail']}")
    raise typer.Exit(0 if report["passed"] else 1)


@app.command()
@_reported
def judge(
    task: str = typer.Argument(..., help=TASK_HELP),
    model: str = typer.Option("anthropic/claude-sonnet-4-5-20250929", "--model", "-m", help="litellm judge model"),
    cost_limit: float = typer.Option(8.0, "--cost-limit", help="Stop the sweep past this spend (0 = unlimited)"),
    family: list[str] = typer.Option(None, "--family", help="Judge only these behavior ids (repeatable)"),
    per_family: float = typer.Option(0.5, "--per-family", help="Spend cap for one family"),
) -> None:
    """Review each behavior family's tests from inside the solver's image. Advisory; blocks nothing."""
    from taskgen.judge import judge_cleanroom

    report = judge_cleanroom(_task(task), model, families=family, cost_limit=cost_limit, per_family=per_family)
    typer.echo(
        f"{report['n_flagged']} of {report['n_reviewed']} test(s) flagged across "
        f"{report['n_families']} families (cost ${report['cost']})"
    )
    if report["skipped_over_budget"]:
        typer.echo(f"  {len(report['skipped_over_budget'])} families skipped at the ${cost_limit} cap")
    if report["no_verdict"]:
        typer.echo(f"  {len(report['no_verdict'])} families reviewed nothing: {', '.join(report['no_verdict'])}")
    for line in report["findings"][:20]:
        typer.echo(f"  {line}")


@app.command()
@_reported
def eval(
    task: list[str] = typer.Argument(None, help=f"{TASK_HELP}. Default: every built task"),
    model: str = typer.Option(..., "--model", "-m", help="litellm solver model, e.g. gemini/gemini-3.5-flash"),
    trials: int = typer.Option(1, "--trials", "-n", help="Runs per task; raise only after one has worked"),
    cost_limit: float = typer.Option(3.0, "--cost-limit", help="Cost cap per run (0 = unlimited); a backstop"),
    step_limit: int = typer.Option(
        250, "--step-limit", help="Model calls per run. This is the limit meant to bind: the solver is warned as it nears one"
    ),
    runs_dir: Path = typer.Option(None, "--runs-dir", file_okay=False, help="Where runs land; default per model"),
    redo: bool = typer.Option(False, "--redo", help="Discard the selected runs and roll them again"),
    compare: list[str] = typer.Option(
        None, "--compare", help="Also draw compare.png: a column per extra model id or runs dir"
    ),
) -> None:
    """Run a solver model against built tasks, score it, and draw the per-family figure.

    `--trials 0` runs nothing and just re-scores what is already on disk.
    """
    import shutil

    from taskgen.report import build_report, report_dir
    from taskgen.rollout import _reap_scoring_scrap, rollout_dir
    from taskgen.rollout import rollout as run

    cfgs = _tasks(task or [], built_only=True)
    # Resolved once: derived separately, --redo, the rollout and the report can pick three dirs.
    runs = runs_dir or rollout_dir(model, [c.task_id for c in cfgs])
    for cfg in cfgs if redo else []:
        # Both the archive and the eval result pin a run: rollout skips on one, report reuses
        # the other, so half a deletion silently keeps the old score.
        for k in range(1, trials + 1):
            done = runs / f"trial-{k}" / cfg.task_id
            if done.exists():
                shutil.rmtree(done)
                typer.echo(f"discarded {done}")
    # `--trials 0` rolls nothing, so it must not demand a provider key or sweep a live run's containers.
    for d in (
        run(
            model,
            trials=trials,
            task_ids={c.task_id for c in cfgs},
            cost_limit=cost_limit,
            step_limit=step_limit,
            runs_dir=runs,
        )
        if trials
        else []
    ):
        typer.echo(f"finished: {d.name}")
    # Scored once, after every run in this invocation: a per-trial report is stale on write.
    summary = build_report(cfgs, model, runs, trials=trials or None, compare=compare or ())
    _reap_scoring_scrap()  # scoring commits an image per submission, after rollout's own sweep ran
    for task_id, s in summary["tasks"].items():
        accuracy = s.get("mean_accuracy")
        # A task with no runs carries the same keys and no accuracy, so it reports rather than raises.
        scored = "WITHDRAWN" if s.get("disqualified") else f"{accuracy:.1%}" if accuracy is not None else s["error"]
        typer.echo(f"{task_id}: {scored} over {s['n_trials']} trials")
        # An accuracy alone hides whether the model implemented behaviors or only the CLI around them.
        fams = s.get("families_scored") or {}
        hit = sorted(((p, n, k) for k, (p, n) in fams.items() if p), key=lambda r: -r[0] / r[1])
        typer.echo(f"  scored {len(hit)}/{len(fams)} families: " + ", ".join(f"{k} {p}/{n}" for p, n, k in hit[:5]))
        if miss := sorted(k for k, (p, _) in fams.items() if not p):
            typer.echo(f"  zero on {len(miss)}: {', '.join(miss[:6])}{' …' if len(miss) > 6 else ''}")
    # Listed from what is on disk: a run where no test executed is tabled but not drawn.
    out = report_dir(model, runs, [c.task_id for c in cfgs])
    figures = [f"{s}.png+pdf" for s in ("heatmap", "compare") if (out / f"{s}.png").exists()]
    drawn = ",".join([*figures, "matrix.csv", "summary.json"])
    typer.echo(f"scored {summary['runs_dir']}; wrote {summary['report_dir']}/{{{drawn}}}")


@app.command()
@_reported
def clean(
    task: list[str] = typer.Argument(None, help=f"{TASK_HELP}. Default: every built task"),
    solver_image: bool = typer.Option(False, "--solver-image", help="Also drop the image evals run in"),
    purge: bool = typer.Option(False, "--purge", help="Also delete the task's files: config, checkout, task dir, artifacts"),
) -> None:
    """Delete the containers, images and build cache a task left behind."""
    import shutil

    from taskgen import docker_run
    from taskgen.authoring.images import TOOLCHAIN_IMAGE
    from taskgen.rollout import _reap_scoring_scrap

    # Purging every task at once is never what someone means, and it is not undoable.
    if purge and not task:
        raise typer.BadParameter("--purge needs a task name; it will not remove every task")
    _reap_scoring_scrap()
    for cfg in _tasks(task or []):
        docker_run.remove_containers(ancestor=cfg.image_ref)
        # The cleanroom judge builds one image per behavior family, so enumerate rather than name them.
        # Both are tagged per content, so enumerate rather than name them.
        judged = docker_run.run(
            ["images", "--filter", f"reference=taskgen-judge/{cfg.task_id}:*", "--format", "{{.Repository}}:{{.Tag}}"],
            check=False,
        ).stdout.split()
        prepared = docker_run.run(
            ["images", "--filter", f"reference=taskgen-prepared/{cfg.task_id}:*", "--format", "{{.Repository}}:{{.Tag}}"],
            check=False,
        ).stdout.split()
        dropped = [
            tag
            for tag in (f"taskgen-gold/{cfg.task_id}:latest", *prepared, *judged)
            if docker_run.remove_image(tag)
        ]
        if solver_image and docker_run.remove_image(cfg.image_ref):
            dropped.append(cfg.image_ref)
        typer.echo(f"{cfg.task_id}: removed {len(dropped)} image(s)")
        if purge:
            gone = []
            for path in (cfg.task_dir, cfg.repo_dir, cfg.gold_dir, cfg.blob_dir, cfg.qc_dir, cfg.path):
                if path.exists():
                    shutil.rmtree(path) if path.is_dir() else path.unlink()
                    gone.append(path.name if path.is_file() else f"{path.name}/")
            typer.echo(f"{cfg.task_id}: purged {', '.join(gone) or 'nothing on disk'}")
    # Shared across tasks, so only swept when no single task was named.
    if task:
        return
    if docker_run.remove_image(TOOLCHAIN_IMAGE):
        typer.echo(f"removed {TOOLCHAIN_IMAGE}")
    docker_run.run(["builder", "prune", "-f"], check=False, timeout=600)
    typer.echo("pruned the buildx cache")


if __name__ == "__main__":
    app()
