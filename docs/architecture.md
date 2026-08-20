# Architecture

`taskgen create` turns a repository URL into a ProgramBench task. It works out how the repo
compiles, catalogues what the compiled program does, writes a pytest suite against that observed
behaviour, and packages the result in the native task format.

Nine stages run in order. Three call a model; the rest are deterministic. A model proposes and a
gate disposes — no stage's output is trusted because a model produced it.

## Stages

| stage | paid | inputs | outputs | invalidated by |
| --- | --- | --- | --- | --- |
| acquire | — | repo URL, commit | source checkout | a different commit |
| build-recipe | ✔ | checkout | `build.sh`, coverage build, `taskgen-coverage.sh` | changed checkout |
| analysis | ✔ | checkout, built binary | behavior families, importance, probe examples, docs allowlist | changed recipe |
| cleanroom | — | recipe, docs allowlist | source-free solver image | changed recipe or allowlist |
| tests | ✔ | probe transcript, families | one pytest module per family | changed analysis or prompts |
| package | — | suite | `task.yaml`, `tests.json`, branch archive | changed suite |
| prune | — | packaged task | `ignored_tests` | changed suite |
| behaviors | — | suite, families | `behaviors.yaml` | changed suite |
| qc | — | packaged task | three gate results | any of the above |

Each stage validates its own output before the next begins. `build-recipe` is re-run in a fresh
container from clean source and allowed at most two repairs. `analysis` must cite a document,
a help string, or a probe for every family it claims. `package` runs the suite against the
reference binary several times and retires anything that fails or flips.

## Agent boundaries

Three different models appear, and conflating them invalidates a result.

- **Authoring agents** write the build recipe, the behavior analysis, and the tests. They see
  source. Their output is gated, never shipped directly.
- **The judge** reviews a family's tests from inside the solver image and reports whether a
  solver could discover the behaviour. It is advisory and blocks nothing.
- **The solver under measurement** sees only the cleanroom image. Nothing it can read was
  produced by an authoring agent that had source access, beyond the allowlisted documents.

## The cleanroom boundary

The solver image contains the compiled reference binary, an allowlisted subset of the repo's
documentation, and a toolchain. It contains no source, no tests, and no build recipe. A
thirteen-check leakage scan runs against the built image and fails the task if any of them fires.

The image mirrors the published ProgramBench base so that a score measured here is comparable to
a published one: the same crate and module seeds and the same development libraries. The seeds are
fixed and task-independent, so they reveal nothing about any particular target.

Four divergences are deliberate. A newer Ubuntu base, for its Python version; a pinned
`pytest-timeout` the frozen test config requires; Go proxy settings so a seeded module cache
resolves with networking disabled; and no sudo for the solver, because a package manager running
as root can fetch the target's own upstream source and the scoring phase is not network-isolated
the way inference is.

## Coverage

Coverage is language-agnostic. The build agent writes a per-repo script that prints one JSON line
naming the covered percentage and the uncovered regions. The test loop deals those regions
round-robin across shards so no two agents chase the same lines.

The instrumented binary is told where to write its counters, and they are staged beside the script
that reads them. A script that runs and prints no summary is an error, not a zero.

## Workspace

```text
configs/            task definitions, one per repo
prompts/            authoring prompts
src/taskgen/        the pipeline
tasks/<id>/         published task: task.yaml, tests.json, behaviors.yaml, test blob
artifacts/
  repos/<id>/       checkout, build recipe, analysis, test-creation log
  qc/<id>/          gate results
  rollouts/<dir>/   one run directory per experiment, one subdirectory per trial
  report/<dir>/     heatmap.png+pdf, matrix.csv, summary.json
```

`tasks/` is published output. Everything under `artifacts/` is reproducible from it plus the
pipeline, except the rollouts, which record model calls that were paid for once.

## Resume rules

There is no skip-if-done. A stage runs whenever it falls in the range `--start-at` and
`--stop-after` name, and a paid stage in range is charged again. Each stage reads what its
predecessors left on disk, so resuming past a stage that never ran fails immediately and for
free, naming the stage to go back to. A trial whose submission archive exists is not
re-rolled, unless its trajectory shows it stopped before the agent recorded a terminal status —
an interrupted run leaves an archive indistinguishable from a finished one, and banking it would
record a provider's bad day as a solver's score.

## Evaluation and reporting

A rollout runs the solver in a container built from the task image, with networking disabled, and
copies out a submission archive. Scoring extracts that archive into a fresh container, deletes any
prebuilt binary, runs the submission's `compile.sh`, and executes the packaged suite. Results are
written per trial as `eval.json`; the report reads those, never the trajectory, to compute
accuracy. One aggregation — per-family pass rate per trial, counting a test that never ran as a
failure — feeds `summary.json`, `matrix.csv` and the figure.

## Invariants

1. **Validate an artifact by executing it the way it is consumed.** Where the same entry point
   cannot be reused, make the assumption impossible to rely on — build recipes are validated at a
   path nothing else uses.
2. **A suite must fit the grader's budget.** Per-test timeout times test count must stay under the
   harness limit, or a wrong submission hangs and scores nothing, which is indistinguishable from
   a submission that never existed.
3. **A mitigation applied to the subject of a measurement must be retired with the fault that
   motivated it**, or it becomes the thing being measured.
4. **A stage that runs the program hands on what it saw, not a summary of it.** Recorded bytes,
   exit codes and streams go to the test writers; prose descriptions do not.
5. **No behavior may lose every test.** Retirement is bounded by that floor.

## Deviations from ProgramBench

1. **Repair first, then retire.** ProgramBench discards failing tests. This loop feeds failures back
   to the owning shard, then writes whatever still fails to `ignored_tests` with the harness's own
   reason tags.
2. **Executable permissions** are root-owned `711` rather than `111`; identical for the
   unprivileged solver, since the other bit is execute-only either way.
3. **Selection is gated, not manual.** `taskgen preflight` blocks a repo whose behaviour the
   solver image already supplies, or whose output a model can recall without running it.

## Pins

| component | pin |
| --- | --- |
| ProgramBench harness | v1.2.4, installed from git; the PyPI name is a reservation |
| mini-swe-agent | pinned commit in `pyproject.toml` |
| cleanroom tag | `task_cleanroom_v6`, the Evaluator default |
| platform | linux/amd64; published images are amd64-only |

## Known gaps

| gap | behaviour |
| --- | --- |
| verification coverage | nothing measures what fraction of recorded observations the suite asserts on. Line coverage stands in for it. |
| per-behavior coverage | coverage is per line of source, not per behavior, so a behavior can hold thin tests and still show covered. |
| flaky-test detection | packaging runs the suite three times against gold, but does not repeat it against submitted implementations; submission-specific flakiness is not detected. |
| over-redaction | document rendering refuses only a document left completely empty, so a model that cuts the section a solver needs passes every gate. |
| memorization gate scope | preflight greps the whole checkout rather than the target program, overstating how much a model recalls. |
| unhelpful `--help` | a program that errors on `--help` ships that error as the solver's main document, and nothing refuses it. |
| coverage region routing | uncovered regions are dealt round-robin without regard to which families a shard owns, so a shard can be handed a region it cannot write a test for. |
| documentation leakage | nothing greps the shipped documents for a competitor's name; a document that names an installed equivalent gives away the shortcut. |
| eval-phase networking | inference runs with networking disabled, but the vendor's scoring phase does not. Never select a repo whose fairness depends on the scoring phase being closed. |
| build recipe paths | the recipe runs from several roots; a shared helper is blocked by the Dockerfile being unable to import Python. |
| git submodules | `acquire` shallow-fetches without initialising submodules; a repo needing them fails at build rather than at acquire. |
| binary test assets | detected and refused with a clear message. |
