"""Failure-mode report over solver rollouts: mean pass rate and worst-to-best trials by family.

Scores any submission that has no `EvaluationResult` JSON yet, then builds the figure and tables
from those verdicts. Scoring is the only part that starts a container, and it is skipped once the
JSON exists, so re-running the report is free.
"""

import csv
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import yaml

matplotlib.use("Agg")  # figures are written to files; a GUI backend crashes a headless run

from matplotlib.colors import LinearSegmentedColormap, Normalize

from taskgen.config import ARTIFACTS_DIR, TaskConfig
from taskgen.evaluate import evaluate_archive
from taskgen.package_tests import read_branch
from taskgen.rollout import is_unfinished, is_void, rollout_dir, traj_info

REPORT_DIR = ARTIFACTS_DIR / "report"


def report_dir(model: str, runs_dir: Path | None = None, task_ids: Iterable[str] = ()) -> Path:
    """Named after the rollout dir actually scored, so neither a second model, a second run
    configuration of the same model, nor a second task overwrites the first's figures."""
    return REPORT_DIR / (runs_dir or rollout_dir(model, task_ids)).name


IMPORTANCE_ORDER = {"core": 0, "variant": 1, "cli": 2}
SURFACE, INK, MUTED = "#fcfcfb", "#0b0b0b", "#52514e"
# Both ramps are sequential: a pass fraction and a range have no meaningful midpoint. Two hues,
# because one colour channel cannot carry accuracy and variability at once.
PASS_STOPS = ["#dceafb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SPREAD_STOPS = ["#fdefe0", "#fbd7ac", "#f7b878", "#ef9645", "#dc751d", "#b4570f", "#87400b"]
UNAVAILABLE = "#e4e3dd"
# Figure geometry in inches: the figure grows with the family count, so fractions cannot size it.
ROW_H, COL_W, LABEL_W, GAP, TOP, BOTTOM, CAPTION_W = 0.205, 0.86, 3.05, 0.6, 1.1, 1.3, 2.5
# Width of one heading character at the tick font, so a long model name widens its column
# instead of running into its neighbour's.
HEAD_CHAR_W = 0.062
# Points above the three-line headings, so neither the subtitle nor the title lands on one.
SUBTITLE_PAD, TITLE_PAD = 30, 14
SPREAD_TITLE = "Trial results: worst → best"
SPREAD_SUBTITLE = "Darker orange = greater disagreement between trials."
SPREAD_CAPTION = "A single trial shows its one result, grey and unarrowed."
# The strip-plot outputs a previous renderer wrote here. Named, never globbed.
STALE_FIGURES = ("families.png", "families.pdf", "families.md")


@dataclass
class Run:
    """One scored execution of one submission: a test-name -> pytest status map."""

    label: str
    statuses: dict[str, str]
    exit_status: str | None = None
    cost: float | None = None
    api_calls: int | None = None
    step_limit: int | None = None
    # Set only when the verdict predates the shipped branch, so a stale score reaches the artifact.
    scored_against_branch: str | None = None


@dataclass
class Cell:
    """One behavior family under one run."""

    total: int
    passed: int = 0
    not_run: int = 0

    @property
    def rate(self) -> float:
        """Pass fraction over every test in the family: one that never ran counts as a failure.

        Dropping it from the denominator would score a submission that did not build above one
        that built and failed the hard tests.
        """
        return self.passed / self.total if self.total else 0.0


@dataclass
class TaskData:
    cfg: TaskConfig
    families: list[dict]
    runs: list[Run] = field(default_factory=list)
    # Trials that cannot stand as a sample, counted by why. The figure never sees them.
    excluded: dict[str, int] = field(default_factory=dict)

    @property
    def tests(self) -> list[str]:
        return [t for fam in self.families for t in fam["tests"]]

    def cell(self, fam: dict, run: Run) -> Cell:
        c = Cell(total=len(fam["tests"]))
        for t in fam["tests"]:
            s = run.statuses.get(t)
            c.passed += s == "passed"
            c.not_run += s in (None, "not_run")
        return c


@dataclass(frozen=True)
class Column:
    """One run configuration as the figure draws it: already collected, already validated."""

    label: str
    model: str
    runs_dir: str
    n_trials: int
    step_limit: int | None
    family_trial_rates: dict[str, list[float]]
    excluded: dict[str, int]
    mean_accuracy: float | None

    @property
    def heading(self) -> str:
        """Three lines: the model, the accuracy it reached, then the configuration it was drawn under.

        The accuracy is the test-weighted one `summary.json` records, not an average of the family
        cells below it. The limit is what binds, so the same model at two limits must not head two
        columns alike.
        """
        lines = [self.label]
        if self.mean_accuracy is not None:
            lines.append(f"Overall accuracy: {self.mean_accuracy * 100:.1f}%")
        trials = f"{self.n_trials} trial{'' if self.n_trials == 1 else 's'}"
        lines.append(f"{trials} · {self.step_limit} steps" if self.step_limit else trials)
        return "\n".join(lines)

    @property
    def spread_available(self) -> bool:
        """One trial is not evidence of consistency, so its spread is unavailable, not zero."""
        return self.n_trials >= 2

    def mean(self, family_id: str) -> float | None:
        """Mean pass rate over the valid trials; None when none of them covered this family."""
        rates = self.family_trial_rates.get(family_id) or []
        return sum(rates) / len(rates) if rates else None

    def endpoints(self, family_id: str) -> tuple[float, float] | None:
        """Worst and best trial pass rate; None when no trial covered this family."""
        rates = self.family_trial_rates.get(family_id) or []
        return (min(rates), max(rates)) if rates else None

    def spread(self, family_id: str) -> float | None:
        rates = self.family_trial_rates.get(family_id) or []
        return max(rates) - min(rates) if len(rates) > 1 else None


def model_label(model: str) -> str:
    """A model id as a heading: `gemini/gemini-3.5-flash` -> `Gemini 3.5 Flash`."""
    return " ".join(w if w[:1].isdigit() else w.capitalize() for w in model.split("/")[-1].split("-"))


def to_column(data: TaskData, model: str, runs_dir: Path, label: str | None = None) -> Column:
    """The one aggregation: per-family per-trial pass rates, which JSON, CSV and the figure share."""
    limits = {r.step_limit for r in data.runs if r.step_limit is not None}
    tests = data.tests
    accuracy = [sum(r.statuses.get(t) == "passed" for t in tests) / len(tests) for r in data.runs] if tests else []
    return Column(
        label=label or model_label(model),
        model=model,
        runs_dir=runs_dir.name,
        n_trials=len(data.runs),
        # Trials that disagree on the limit are two experiments; the column claims neither.
        step_limit=next(iter(limits)) if len(limits) == 1 else None,
        family_trial_rates={f["id"]: [data.cell(f, r).rate for r in data.runs] for f in data.families},
        excluded=dict(data.excluded),
        mean_accuracy=round(sum(accuracy) / len(accuracy), 4) if accuracy else None,
    )


def _traj_facts(info: dict) -> tuple[str | None, float | None, int | None, int | None]:
    """Exit status, cost, call count and step limit out of what a rollout recorded about itself."""
    stats = info.get("model_stats") or {}
    agent = ((info.get("config") or {}).get("agent")) or {}
    return info.get("exit_status"), stats.get("instance_cost"), stats.get("api_calls"), agent.get("step_limit")


def _scored_branch(eval_json: Path) -> str | None:
    """The test branch this score was measured against, or None if it recorded no results."""
    branches = {t.get("branch") for t in json.loads(eval_json.read_text()).get("test_results") or []}
    return next(iter(branches), None) if len(branches) == 1 else None


def _trials(root: Path, wanted: int | None) -> list[Path]:
    """The trial directories to score, lowest-numbered first.

    `wanted` scopes to trial-1..N. Without it every directory present is counted, so a run of
    `--trials 2` after a `--trials 4` would silently average four trials and report n=4.
    """
    found = sorted(
        (p for p in root.glob("trial-*") if p.name.removeprefix("trial-").isdigit()),
        key=lambda p: int(p.name.removeprefix("trial-")),
    )
    if not wanted:
        return found
    keep = [p for p in found if int(p.name.removeprefix("trial-")) <= wanted]
    if dropped := [p.name for p in found if p not in keep]:
        print(f"excluded from this report: {', '.join(dropped)} (beyond --trials {wanted})", flush=True)
    return keep


def collect(cfg: TaskConfig, model: str, runs_dir: Path | None = None, trials: int | None = None) -> TaskData:
    """Gather every scored run for one task, newest-numbered trial last.

    Validity is decided here and nowhere else: the renderer is handed trials that already count.
    """
    families = yaml.safe_load((cfg.task_dir / "behaviors.yaml").read_text())["behaviors"]
    families.sort(key=lambda b: (IMPORTANCE_ORDER.get(b["importance"], 9), b["id"]))
    data = TaskData(cfg=cfg, families=families)
    for trial in _trials(runs_dir or rollout_dir(model, [cfg.task_id]), trials):
        out = trial / cfg.task_id / f"{cfg.task_id}.eval.json"
        archive = trial / cfg.task_id / "submission.tar.gz"
        info = traj_info(trial, cfg.task_id)
        # Checked before scoring, so a run that stopped part-way costs neither a container nor a
        # place in the mean. `taskgen eval` rolls it again rather than resuming past it.
        if is_unfinished(info):
            void = is_void(info)
            reason = "void_provider" if void else "unfinished"
            data.excluded[reason] = data.excluded.get(reason, 0) + 1
            why = "no model call was made" if void else f"stopped at {info.get('exit_status') or 'no exit status'}"
            print(f"! {trial.name}/{cfg.task_id}: {why}; not scored", flush=True)
            continue
        # Scored on demand, and re-scored when the suite changed under an existing verdict.
        if out.exists() and _scored_branch(out) not in (None, read_branch(cfg)[0]):
            if not archive.exists():
                # Without a submission there is nothing to re-score from; keep the old verdict.
                print(
                    f"WARNING {trial.name}/{cfg.task_id}: scored against an older suite and "
                    "its submission is gone — counted as measured, not re-scored",
                    flush=True,
                )
            else:
                print(f"re-scoring {trial.name}/{cfg.task_id}: the suite changed since it was scored", flush=True)
                out.unlink()
        if not out.exists() and archive.exists():
            print(f"scoring {trial.name}/{cfg.task_id} ...", flush=True)
            evaluate_archive(cfg, archive, out)
        if not out.exists():
            data.excluded["unscored"] = data.excluded.get("unscored", 0) + 1
            continue
        exit_status, cost, calls, step_limit = _traj_facts(info)
        current, scored_on = read_branch(cfg)[0], _scored_branch(out)
        data.runs.append(
            Run(
                trial.name,
                {t["name"]: t["status"] for t in json.loads(out.read_text())["test_results"]},
                exit_status,
                cost,
                calls,
                step_limit,
                None if scored_on in (None, current) else scored_on,
            )
        )
    return data


# A flag family is identified by its flag: "With --summary flag, show X" -> "--summary: X".
FLAG_LEAD = re.compile(r"^with (.+?) flags?,\s*", re.IGNORECASE)
# Openers half the descriptions share and none is identified by; the phrase after them is the label.
VERB_LEAD = re.compile(
    r"^(?:correctly |properly |and |the |a )*"
    r"(?:exits? with code \d+ and error message|reports? error"
    r"|detects?|outputs?|displays?|shows?|renders?|handles?|supports?|provides?|prints?|generates?|process(?:es)?)"
    r"(?: and (?:output|display|show)s?)?(?: when| for)?\b",
    re.IGNORECASE,
)
# Trailing qualifiers: the head noun phrase names the family, what follows one of these elaborates it.
CLAUSE = re.compile(
    r"\s(?:for|when|with|without|using|in|into|between|to|that|as|from|at|across|on|by|per|including|instead|based)\s"
)


def short_label(description: str, limit: int = 56) -> str:
    """A row label out of a family's description: the slug is invented taxonomy, not a proper noun.

    Dropped whole: the generic opener, then trailing qualifier clauses. Never an ellipsis -- a
    truncated description loses the half that tells two rows apart, which is the label's only job.
    """
    text = re.sub(r"\s*\([^)]*\)", "", description)
    head = ""
    if m := FLAG_LEAD.match(text):
        head, text = m.group(1) + ": ", text[m.end() :]
    text = head + VERB_LEAD.sub("", text).strip(" ,")
    if len(text) > limit:
        cuts = [m.start() for m in CLAUSE.finditer(text) if len(head) < m.start() <= limit]
        # A clause cut that leaves a stub says less than the words themselves do; trim words then.
        text = text[: cuts[-1]] if cuts and cuts[-1] >= limit // 2 else text[: limit + 1].rsplit(" ", 1)[0]
    return text[:1].upper() + text[1:]


def _slots(families: list[dict], columns: list[Column]) -> list[tuple[str, str | None]]:
    """Figure rows in one order both panels use: each importance group's header, then its families.

    Worst first inside a group -- the lowest mean any displayed column reached, family id to break
    the tie. A header carries no family, so it also supplies the gap between the blocks.
    """

    def worst(fam: dict) -> float:
        means = [m for c in columns if (m := c.mean(fam["id"])) is not None]
        return min(means) if means else -1.0

    rows: list[tuple[str, str | None]] = []
    for importance in sorted({f["importance"] for f in families}, key=lambda i: IMPORTANCE_ORDER.get(i, 9)):
        group = sorted((f for f in families if f["importance"] == importance), key=lambda f: (worst(f), f["id"]))
        rows.append((f"{importance} ({len(group)} families)", None))
        rows += [(short_label(f["description"]), f["id"]) for f in group]
    return rows


def _ramp(stops: list[str]):
    return LinearSegmentedColormap.from_list("ramp", stops)


PASS_RAMP, SPREAD_RAMP = _ramp(PASS_STOPS), _ramp(SPREAD_STOPS)
# Fixed, never fitted to the data: a scale that tracked its own maximum would make two figures
# look alike while measuring different things.
PASS_NORM, SPREAD_NORM = Normalize(0, 1), Normalize(0, 1)


def _ink(rgba) -> str:
    """Black or white annotation, whichever the cell it sits on leaves readable."""
    r, g, b = rgba[:3]
    return "#ffffff" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55 else INK


def _cell(column: Column, family_id: str, spread: bool) -> tuple[float | None, str]:
    """The one cell renderer's input: a 0-1 value to colour by, or None for a neutral fill."""
    mean = column.mean(family_id)
    if mean is None:
        return None, "NR"
    if not spread:
        return mean, f"{round(mean * 100)}"
    worst, best = column.endpoints(family_id)
    value = column.spread(family_id)
    # A lone trial has no second endpoint: its one result, unarrowed and neutral, cannot read as agreement.
    if value is None:
        return None, f"{round(worst * 100)}"
    return value, f"{round(worst * 100)} → {round(best * 100)}"


def _panel(
    ax, slots, columns: list[Column], ramp, spread: bool, title: str, labelled: bool, subtitle: str = ""
) -> None:
    from matplotlib.colors import to_rgba
    from matplotlib.patches import Rectangle

    for i, (_, family_id) in enumerate(slots):
        if family_id is None:
            continue
        for j, column in enumerate(columns):
            value, text = _cell(column, family_id, spread)
            face = ramp(value) if value is not None else UNAVAILABLE
            ax.add_patch(Rectangle((j + 0.03, i - 0.43), 0.94, 0.86, facecolor=face, edgecolor="none"))
            ax.text(j + 0.5, i, text, ha="center", va="center", fontsize=6, color=_ink(to_rgba(face)))
    ax.set_xlim(0, len(columns))
    ax.set_ylim(len(slots) - 0.5, -0.5)
    ax.set_facecolor(SURFACE)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelcolor=MUTED)
    ax.xaxis.set_ticks_position("top")
    ax.set_xticks([j + 0.5 for j in range(len(columns))], [c.heading for c in columns], fontsize=6.5)
    ax.set_yticks(range(len(slots)), [label if labelled else "" for label, _ in slots], fontsize=6.5)
    for tick, (_, family_id) in zip(ax.get_yticklabels(), slots):
        if family_id is None:
            tick.set(fontweight="bold", color=INK)
    ax.set_title(title, fontsize=7.5, color=INK, pad=TITLE_PAD)
    if subtitle:
        # Offset from the axes top in points, so it clears the headings whatever the row count is.
        ax.annotate(
            subtitle,
            (0.5, 1),
            xycoords="axes fraction",
            xytext=(0, SUBTITLE_PAD),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=6,
            color=MUTED,
        )


def _legend(fig, ax, ramp, norm, label: str, ticklabels: list[str], caption: str = "") -> None:
    """A short horizontal key under its own panel, not a full-height strip beside the grid.

    One tick per label: worded endpoints need the room that a five-tick ruler does not leave them.
    """
    from matplotlib.cm import ScalarMappable

    w, h = fig.get_size_inches()
    box = ax.get_position()
    ticks = [i / (len(ticklabels) - 1) for i in range(len(ticklabels))]
    cax = fig.add_axes((box.x0, 0.74 / h, max(box.width, 1.25 / w), 0.085 / h))
    bar = fig.colorbar(ScalarMappable(norm, ramp), cax=cax, orientation="horizontal", ticks=ticks)
    bar.ax.set_xticklabels(ticklabels, fontsize=6, color=MUTED)
    bar.ax.set_title(label, fontsize=6.5, color=MUTED, pad=3)
    bar.ax.tick_params(length=0, pad=1)
    bar.outline.set_visible(False)
    if caption:
        fig.text(box.x0, 0.36 / h, caption, fontsize=6, color=MUTED)


def _figure(subtitle: str, families: list[dict], columns: list[Column]):
    """The two aligned panels, one row per family and one column per run configuration."""
    import matplotlib.pyplot as plt

    slots = _slots(families, columns)
    widest = max(len(line) for c in columns for line in c.heading.split("\n"))
    panel_w = len(columns) * max(COL_W, widest * HEAD_CHAR_W + 0.14)
    fig_w = LABEL_W + max(2 * panel_w + GAP, panel_w + GAP + CAPTION_W) + 0.15
    fig_h = TOP + len(slots) * ROW_H + BOTTOM
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor=SURFACE)
    y, height = BOTTOM / fig_h, len(slots) * ROW_H / fig_h
    ax_mean = fig.add_axes((LABEL_W / fig_w, y, panel_w / fig_w, height))
    ax_spread = fig.add_axes(((LABEL_W + panel_w + GAP) / fig_w, y, panel_w / fig_w, height))
    _panel(ax_mean, slots, columns, PASS_RAMP, False, "Mean pass rate", True)
    _panel(ax_spread, slots, columns, SPREAD_RAMP, True, SPREAD_TITLE, False, SPREAD_SUBTITLE)
    _legend(fig, ax_mean, PASS_RAMP, PASS_NORM, "mean pass rate", ["0", "25", "50", "75", "100%"])
    spread_ticks = ["same result", "50", "100-point swing"]
    spread_label = "worst-to-best gap, percentage points"
    _legend(fig, ax_spread, SPREAD_RAMP, SPREAD_NORM, spread_label, spread_ticks, SPREAD_CAPTION)
    fig.text(LABEL_W / fig_w, 1 - 0.19 / fig_h, subtitle, fontsize=7, color=MUTED)
    return fig, ax_mean, ax_spread


def _replace(write, out: Path) -> None:
    """Written beside its destination, then moved onto it: a reader never sees a half-written file."""
    tmp = out.with_name(f".{out.name}.tmp")
    write(tmp)
    tmp.replace(out)


def render_heatmap(
    subtitle: str, families: list[dict], columns: list[Column], out_dir: Path, stem: str = "heatmap"
) -> None:
    """The one renderer. `heatmap` is its own run directory; `compare` is the same call with more
    columns, so a comparison cannot drift from the figures it compares."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, _, _ = _figure(subtitle, families, columns)
    for suffix in ("png", "pdf"):
        _replace(
            lambda tmp, suffix=suffix: fig.savefig(
                tmp, dpi=220, format=suffix, facecolor=SURFACE, bbox_inches="tight", pad_inches=0.06
            ),
            out_dir / f"{stem}.{suffix}",
        )
    plt.close(fig)


MATRIX_FIELDS = (
    "model",
    "runs_dir",
    "n_trials",
    "step_limit",
    "mean_pass_rate_pct",
    "worst_pass_rate_pct",
    "best_pass_rate_pct",
    "trial_spread_pp",
)


def write_matrix(families: list[dict], columns: list[Column], out_dir: Path) -> Path:
    """One row per behavior family: the figure's own numbers, as percentages and without a `%`."""
    header = ["importance", "family_id", "family_description"]
    for column in columns:
        header += [f"{column.runs_dir}.{f}" for f in MATRIX_FIELDS]

    def write(path: Path) -> None:
        with path.open("w", newline="") as fh:
            # csv defaults to CRLF; git reads those as trailing whitespace in a text file.
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            for fam in families:
                row = [fam["importance"], fam["id"], fam["description"]]
                for column in columns:
                    mean, spread = column.mean(fam["id"]), column.spread(fam["id"])
                    ends = column.endpoints(fam["id"])
                    row += [
                        column.model,
                        column.runs_dir,
                        column.n_trials,
                        "" if column.step_limit is None else column.step_limit,
                        "" if mean is None else round(mean * 100, 1),
                        *(["", ""] if ends is None else [round(e * 100, 1) for e in ends]),
                        "" if spread is None else round(spread * 100, 1),
                    ]
                w.writerow(row)

    out = out_dir / "matrix.csv"
    _replace(write, out)
    return out


def _column_record(column: Column) -> dict:
    """What the figure drew, serialized. Not a second calculation of it."""
    return {
        "label": column.label,
        "model": column.model,
        "runs_dir": column.runs_dir,
        "n_trials": column.n_trials,
        "excluded_trials": column.excluded,
        "step_limit": column.step_limit,
        "mean_accuracy": column.mean_accuracy,
        "spread_unavailable": not column.spread_available,
        "families": {
            fid: {
                "mean_pass_rate": None if (m := column.mean(fid)) is None else round(m, 4),
                # The endpoints the figure prints, as percentages: the `_pct` names carry the unit.
                "worst_pass_rate_pct": None if (e := column.endpoints(fid)) is None else round(e[0] * 100, 1),
                "best_pass_rate_pct": None if e is None else round(e[1] * 100, 1),
                "trial_spread": None if (s := column.spread(fid)) is None else round(s, 4),
            }
            for fid in column.family_trial_rates
        },
    }


def _compare_column(cfg: TaskConfig, spec: str, trials: int | None) -> Column:
    """A model id or a runs directory (rolls under a custom --runs-dir are not derivable from the id)."""
    runs = Path(spec) if Path(spec).is_dir() else ARTIFACTS_DIR / "rollouts" / spec
    if not runs.is_dir():
        runs = rollout_dir(spec, [cfg.task_id])
    model = ((traj_info(runs / "trial-1", cfg.task_id).get("config") or {}).get("model") or {}).get("model_name")
    return to_column(collect(cfg, spec, runs, trials), model or spec, runs)


def _clear_stale(out_dir: Path) -> None:
    """Named, never globbed: a previous renderer's outputs go, anything unrecognised stays."""
    for name in STALE_FIGURES:
        (out_dir / name).unlink(missing_ok=True)


def build_report(
    cfgs: list[TaskConfig],
    model: str,
    runs_dir: Path | None = None,
    trials: int | None = None,
    compare: Iterable[str] = (),
) -> dict:
    """Write matrix.csv, summary.json and heatmap.*, plus compare.* when --compare adds columns."""
    ids = [c.task_id for c in cfgs]
    out_dir = report_dir(model, runs_dir, ids)
    out_dir.mkdir(parents=True, exist_ok=True)
    _clear_stale(out_dir)
    tasks = [collect(cfg, model, runs_dir, trials) for cfg in cfgs]
    where = (runs_dir or rollout_dir(model, ids)).resolve()
    summary: dict = {
        "model": model,
        "runs_dir": where.name,
        "report_dir": str(out_dir.relative_to(ARTIFACTS_DIR.parent)),
        "columns": [],
        "tasks": {},
    }

    # Only the tasks with runs are scored, drawn and written; the rest are recorded as unrolled.
    drawn = [d for d in tasks if d.runs]
    if not drawn:
        raise RuntimeError(f"no scored rollout under {where} for any of {[d.cfg.task_id for d in tasks]}")
    # Rows are behavior families, so two tasks cannot share them.
    if len(drawn) > 1:
        raise RuntimeError(f"the figure draws one task; {[d.cfg.task_id for d in drawn]} were scored")
    for data in tasks:
        scored = data.runs
        if not scored:
            # One unrolled task must not destroy the report for the tasks that did run. Same
            # shape as a scored task, with no accuracy: every reader branches on one key.
            print(f"! {data.cfg.task_id}: no scored rollout under {where}; not scored", flush=True)
            summary["tasks"][data.cfg.task_id] = {
                "n_tests": len(data.tests),
                "n_families": len(data.families),
                "n_trials": 0,
                "step_limits": [],
                "mean_accuracy": None,
                "per_trial": {},
                "failed_by_every_trial": [],
                "never_executed_in_any_trial": [],
                "families_scored": {},
                "error": "no scored rollout",
            }
            continue
        per_trial = {}
        for r in scored:
            counts = {"passed": 0, "failure": 0, "not_run": 0, "other": 0}
            for t in data.tests:
                s = r.statuses.get(t, "not_run")
                counts[s if s in counts else "other"] += 1
            per_trial[r.label] = {
                "accuracy": round(counts["passed"] / len(data.tests), 4),
                **counts,
                "exit_status": r.exit_status,
                "instance_cost_usd": r.cost,
                "api_calls": r.api_calls,
                "step_limit": r.step_limit,
                **({"scored_against_branch": r.scored_against_branch} if r.scored_against_branch else {}),
            }
        # Trials under different step limits are different experiments; only a kept trajectory says.
        budgets = {r.step_limit for r in scored if r.step_limit is not None}
        if len(budgets) > 1:
            print(
                f"! {data.cfg.task_id}: trials disagree on --step-limit {sorted(budgets)}; "
                f"they are not one sample of n={len(scored)}. Re-roll into separate --runs-dir.",
                flush=True,
            )
        failed_everywhere, never_executed = [], []
        for fam in data.families:
            for t in fam["tests"]:
                if all(r.statuses.get(t, "not_run") == "not_run" for r in scored):
                    never_executed.append(t)
                elif not any(r.statuses.get(t) == "passed" for r in scored):
                    failed_everywhere.append({"test": t, "family": fam["id"], "evidence": fam["evidence"]})
        summary["tasks"][data.cfg.task_id] = {
            "n_tests": len(data.tests),
            "n_families": len(data.families),
            "n_trials": len(scored),
            # The configuration the mean is a mean over. `[]` means no trial kept a trajectory
            # to say, which is not the same as agreeing.
            "step_limits": sorted(budgets),
            "mean_accuracy": round(sum(v["accuracy"] for v in per_trial.values()) / len(scored), 4),
            "per_trial": per_trial,
            # Named, not counted: a test no rollout passes is a fairness suspect, and arguing
            # fair-or-not needs the test and the evidence its family claims discoverability from.
            # A test nothing executed says the submission did not build, which is not the same
            # claim, so the two lists partition the non-passing tests rather than overlapping.
            "failed_by_every_trial": failed_everywhere,
            "never_executed_in_any_trial": never_executed,
            # [best trial's passes, size] per family: which behaviors the model got traction on.
            "families_scored": {
                f["id"]: [max(sum(r.statuses.get(t) == "passed" for t in f["tests"]) for r in scored), len(f["tests"])]
                for f in data.families
            },
        }

    data = drawn[0]
    columns = [to_column(data, model, where)] + [_compare_column(data.cfg, spec, trials) for spec in compare]
    summary["columns"] = [_column_record(c) for c in columns]
    write_matrix(data.families, columns, out_dir)
    subtitle = f"{data.cfg.task_id} · {len(data.families)} families, {len(data.tests)} tests"
    render_heatmap(subtitle, data.families, columns[:1], out_dir)
    if compare:
        render_heatmap(subtitle, data.families, columns, out_dir, stem="compare")
    _replace(lambda tmp: tmp.write_text(json.dumps(summary, indent=2) + "\n"), out_dir / "summary.json")
    return summary
