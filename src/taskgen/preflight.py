"""Selection-time gate, after `acquire` and before any paid stage. Three blocking checks:

  substitution  an installed binary or module already implements the target, so a solver can
                wrap it instead of reimplementing.
  substrate     the target's *hard dependencies* are installed, so most of the difficulty is
                preinstalled even though nothing implements the target itself. Substitution
                asks about the finished product and cannot see this.
  memorization  the model recalls the program's exact output strings, so the task measures
                training data. Measured, not self-reported: recalled literals are grepped
                against the checkout and a verbatim hit is proof.
"""

import json
import subprocess
from pathlib import Path

import yaml

from taskgen import docker_run
from taskgen.authoring.images import ensure_toolchain_image
from taskgen.config import CLEANROOM_TAG, TaskConfig
from taskgen.llm import call_cost, parse_json_reply

# Shorter strings collide with unrelated source by chance.
MIN_LITERAL_CHARS = 12
# Fraction of recalled literals found verbatim in the repo that fails the gate.
RECALL_BLOCK_RATIO = 0.25
# Share of the target's difficulty already installed that fails the gate. Half means a solver
# writes less of the program than the container hands it.
SUBSTRATE_BLOCK_SHARE = 0.5
# A thinking model reasons inside this budget, so it has to cover the thinking and the answer.
MAX_REPLY_TOKENS = 16000

SUBSTITUTION_PROMPT = """\
A benchmark gives a solver ONLY a compiled binary plus its docs, offline, and asks it to
reimplement the program. The task is void if the solver can instead delegate to something
already installed.

Target program: {description}
Repository: {repository}

What the project says about itself:
{readme}

These are installed in the solver's container:

BINARIES: {binaries}
PYTHON MODULES: {modules}

Answer two questions.

1. Which installed items implement the same behavior as the target, in whole or in part?
   A PARTIAL match counts: if the target reimplements a standardized behavior and an
   installed tool implements that same standard, it is a drop-in substitute. Consider
   interpreters too -- `perl` substitutes for any AWK, `python3` for many parsers.
2. Does the target conform to a public specification maintained by someone other than its
   own authors (POSIX, IETF/RFC, ISO, a language standard, a published file format)? Name it.

Return ONLY JSON:
{{"substitutes": [{{"name": str, "why": str, "partial": bool}}], "public_spec": str_or_null}}
"""

SUBSTRATE_PROMPT = """\
A benchmark gives a solver ONLY a compiled binary plus its docs, offline, and asks it to
reimplement the program. It measures nothing if the difficult part of the program is already
installed, even when no installed tool implements the program itself.

Target program: {description}
Repository: {repository}

What the project says about itself:
{readme}

These are installed in the solver's container:

BINARIES: {binaries}
PYTHON MODULES: {modules}

Which capabilities does the target REQUIRE that would take substantial engineering to write
from scratch -- a file-format parser, a database engine, a compression codec, a regex engine,
a crypto primitive, a language parser? For each, say whether something in the list above
already provides it, and name it.

Do NOT count language runtimes, libc, general-purpose utilities, or anything a competent
engineer writes in an afternoon.

Then estimate what fraction of the program's TOTAL implementation difficulty those
already-provided capabilities represent, 0.0 to 1.0. A solver that gets them for free only has
to write the remainder.

Return ONLY JSON:
{{"dependencies": [{{"capability": str, "provided_by": str_or_null}}], "share_provided": float,
  "what_is_left": str}}
"""

MEMORIZATION_PROMPT = """\
Recall, WITHOUT looking anything up, the program `{binary}` from the repository
{repository}.

List exact literal strings this program prints -- usage/help lines, error and diagnostic
messages, format markers, section headers. Reproduce them character for character as you
remember them. Only include strings you actually recall; do not invent plausible ones, and
do not paraphrase. Each must be at least {min_chars} characters.

Return ONLY JSON: {{"literals": [str], "familiar": bool}}
"""


def image_surface(image_ref: str) -> dict:
    """Binaries, packages and importable python modules actually present in the built image."""
    script = (
        'for d in /usr/bin /bin /usr/local/bin /usr/sbin /sbin; do [ -d "$d" ] && ls -1 "$d"; done | sort -u; '
        # No ${...} in the format: sh -c would expand it before dpkg-query ever saw it.
        'echo @@@; dpkg-query -W 2>/dev/null | cut -f1 | sort; '
        'echo @@@; python3 -c '
        '"import pkgutil;print(chr(10).join(sorted(m.name for m in pkgutil.iter_modules())))" 2>/dev/null'
    )
    out = docker_run.run(
        ["run", "--rm", "--network", "none", "--entrypoint", "sh", image_ref, "-c", script]
    ).stdout
    parts = (out.split("@@@") + ["", "", ""])[:3]
    keys = ("binaries", "packages", "python_modules")
    return dict(zip(keys, (sorted(set(p.split())) for p in parts)))


def _surface_image(cfg: TaskConfig) -> str:
    """Any cleanroom image answers "what is preinstalled": the template installs one fixed
    toolchain for every task, and a candidate has no image of its own until after the paid build."""
    if docker_run.image_digest_or_none(cfg.image_ref):
        return cfg.image_ref
    peers = sorted(set(docker_run.run(
        ["images", "--filter", f"reference=programbench/*:{CLEANROOM_TAG}", "--format", "{{.Repository}}:{{.Tag}}"]
    ).stdout.split()))
    # Every cleanroom is this image plus the task's own binary and docs, so on a machine with no
    # task built yet it answers the same question -- and building it is free.
    return peers[0] if peers else ensure_toolchain_image(cfg.platform)


def _ask(model: str, prompt: str, cost_limit: float) -> dict:
    """One JSON-returning model call; unparseable output fails the gate rather than passing it."""
    import litellm

    response = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        # Newer Anthropic models accept only the default temperature; drop it there rather than 400.
        drop_params=True,
        max_tokens=MAX_REPLY_TOKENS,
    )
    cost = call_cost(response)
    if cost > cost_limit:
        raise RuntimeError(f"preflight call cost ${cost:.2f} over the ${cost_limit:.2f} cap")
    choice = response.choices[0]
    parsed = parse_json_reply(choice.message.content)
    # A thinking model spends this budget reasoning; stopping on length means the JSON was never
    # reached, which is a different failure from a reply that had none.
    if "error" in parsed and choice.finish_reason == "length":
        parsed["error"] = f"reply hit the {MAX_REPLY_TOKENS}-token cap before answering"
    return {"cost": cost, **parsed}


def _undecidable(reply: dict, field: str) -> str:
    """Why this gate cannot be decided from the reply, or "" when it can. Blocking, not passing:
    a gate that could not read an answer has not cleared the repo."""
    if "error" in reply:
        return f"could not read the gate model's reply as JSON — it said: {str(reply.get('raw'))[:140]}"
    if field not in reply:
        return f"the gate model replied without a `{field}` field, so this was never answered"
    return ""


def _program_text(rel: str) -> bool:
    """Is this file the program's own text? Fixtures, goldens, docs and changelogs carry
    strings the solver is never shown, so a hit there is not evidence of recalling output."""
    low = rel.lower()
    if any(part in low for part in ("/test", "/fixtures/", "/examples/", "/doc", "/vendor/", "/third_party/")):
        return False
    name = low.rsplit("/", 1)[-1]
    return "test" not in name and not name.endswith((".md", ".txt", ".out", ".golden", ".rst", ".1"))


# Enough of the README to say what the program does. Neither gate can judge whether something
# installed already does that job when all it is told is the binary's name.
README_CHARS = 2500


def _readme(src: Path) -> str:
    for name in ("README.md", "README", "README.txt", "README.rst", "readme.md"):
        path = src / name
        if path.is_file():
            return path.read_text(errors="replace")[:README_CHARS]
    return "(the repository has no README)"


def _verbatim_hits(src: Path, literals: list[str]) -> tuple[list[dict], list[str]]:
    """Recalled literals found in the program's own source, and which were long enough to check."""
    hits, checkable = [], []
    for s in literals:
        if not isinstance(s, str) or len(s) < MIN_LITERAL_CHARS:
            continue
        checkable.append(s)
        proc = subprocess.run(["grep", "-rlF", "--", s, str(src)], capture_output=True, text=True)
        files = [f for f in proc.stdout.splitlines() if _program_text(f[len(str(src)) :])]
        if files:
            hits.append({"literal": s, "in": files[0][len(str(src)) + 1 :]})
    return hits, checkable


def preflight(cfg: TaskConfig, model: str, *, solver_model: str = "", cost_limit: float = 0.50) -> dict:
    """Run both gates for a candidate task; write and return the report.

    Memorization only measures the model it asks, so it asks the model the task will be scored
    against. Substitution is a question about the image and stays with `model`.
    """
    solver_model = solver_model or model
    raw = yaml.safe_load(cfg.path.read_text())
    description = (raw.get("target") or {}).get("description") or f"the `{cfg.builder_output}` binary"
    src = cfg.checkout
    if not src.is_dir():
        raise RuntimeError(f"{src} missing — run `taskgen create {cfg.task_id} --stop-after acquire` first")

    gates = []

    surface_image = _surface_image(cfg)
    surface = image_surface(surface_image)
    sub = _ask(
        model,
        SUBSTITUTION_PROMPT.format(
            description=description,
            repository=cfg.repository,
            readme=_readme(src),
            binaries=", ".join(surface["binaries"]),
            modules=", ".join(surface["python_modules"]),
        ),
        cost_limit,
    )
    # Absent is not empty: a reply omitting the key answered nothing and must not pass.
    unanswered = _undecidable(sub, "substitutes")
    substitutes = [s for s in (sub.get("substitutes") or []) if isinstance(s, dict)]
    # Only a full substitute blocks: an interpreter that could be made to do the job (python3
    # can parse any format) is not the job preinstalled.
    full = [s for s in substitutes if not s.get("partial")]
    partial = [s for s in substitutes if s.get("partial")]
    spec = sub.get("public_spec")
    gates.append(
        {
            "name": "no_substitute",
            "ok": not unanswered and not full and not spec,
            "detail": "; ".join(
                [f"{s.get('name')}: {s.get('why')}" for s in full]
                + ([f"conforms to public spec: {spec}"] if spec else [])
                + ([f"partial only, not blocking: {', '.join(s.get('name') or '?' for s in partial)}"] if partial else [])
            )
            or unanswered
            or "no installed implementation of the target's behavior",
            "substitutes": substitutes,
            "full_substitutes": [s.get("name") for s in full],
            "public_spec": spec,
        }
    )

    sub2 = _ask(
        model,
        SUBSTRATE_PROMPT.format(
            description=description,
            repository=cfg.repository,
            readme=_readme(src),
            binaries=", ".join(surface["binaries"]),
            modules=", ".join(surface["python_modules"]),
        ),
        cost_limit,
    )
    provided = [d for d in (sub2.get("dependencies") or []) if isinstance(d, dict) and d.get("provided_by")]
    undecided = _undecidable(sub2, "share_provided")
    try:
        share = float(sub2["share_provided"])
    except (KeyError, TypeError, ValueError):
        share, undecided = 1.0, undecided or "the gate model gave no usable `share_provided` figure"
    gates.append(
        {
            "name": "no_free_substrate",
            "ok": not undecided and share < SUBSTRATE_BLOCK_SHARE,
            "detail": undecided
            or f"{share:.0%} of the target's difficulty is already installed "
            f"(blocks at {SUBSTRATE_BLOCK_SHARE:.0%}): "
            + ("; ".join(f"{d.get('capability')} ← {d.get('provided_by')}" for d in provided) or "nothing hard is provided")
            # Clipped: the full answer is kept in the JSON, the line is read on a terminal.
            + (f". Left to the solver: {str(sub2['what_is_left'])[:120]}…" if sub2.get("what_is_left") else ""),
            "share_provided": share,
            "what_is_left": sub2.get("what_is_left"),
            "dependencies": sub2.get("dependencies") or [],
        }
    )

    mem = _ask(
        solver_model,
        MEMORIZATION_PROMPT.format(
            binary=cfg.builder_output, repository=cfg.repository, min_chars=MIN_LITERAL_CHARS
        ),
        cost_limit,
    )
    literals = [s for s in (mem.get("literals") or []) if isinstance(s, str)]
    hits, checkable = _verbatim_hits(src, literals)
    ratio = len(hits) / len(checkable) if checkable else 0.0
    familiar = mem.get("familiar")
    # Recalling nothing passes the gate; only a reply that never parsed leaves it undecided.
    inconclusive = not checkable and bool(mem.get("error"))
    # Claimed to know the program yet produced nothing checkable: the gate has no evidence either way.
    unverifiable = not checkable and not inconclusive and bool(familiar)
    gates.append(
        {
            "name": "not_memorized",
            "ok": ratio < RECALL_BLOCK_RATIO and not inconclusive and not unverifiable,
            "detail": f"{solver_model} gave no usable answer ({mem.get('error')}) — "
            "the gate gathered no evidence; re-run it"
            if inconclusive
            else f"{solver_model} reports knowing this program but recalled no literal long enough "
            f"to check (min {MIN_LITERAL_CHARS} chars) — nothing was measured; re-run, or pick "
            "another repo if it repeats"
            if unverifiable
            else f"{len(hits)}/{len(checkable)} recalled literals found in the program's own source"
            f" ({ratio:.0%}; blocks at {RECALL_BLOCK_RATIO:.0%});"
            f" {len(literals) - len(checkable)} under {MIN_LITERAL_CHARS} chars, not checkable",
            "verbatim_hits": hits,
            "recalled_literals": literals,
            "familiar": familiar,
            "inconclusive": inconclusive,
            "unverifiable": unverifiable,
        }
    )

    report = {
        "task_id": cfg.task_id,
        "repository": cfg.repository,
        "model": model,
        "solver_model": solver_model,
        "cost": round(sub.get("cost", 0.0) + sub2.get("cost", 0.0) + mem.get("cost", 0.0), 4),
        "passed": all(g["ok"] for g in gates),
        "gates": gates,
        "surface_image": surface_image,
        "image_surface_counts": {k: len(v) for k, v in surface.items()},
    }
    out = cfg.qc_dir / "preflight.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    return report

