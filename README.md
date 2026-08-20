# programbench-taskgen

Turns an open-source repository into a [ProgramBench](https://programbench.com) task,
automatically. A ProgramBench task hands a model a compiled program and its documentation, no
source, and asks it to rebuild the program from observed behaviour.

Given a repository URL and a commit, the pipeline works out how the repo compiles, catalogues what
the compiled program does, writes a pytest suite against that behaviour, and packages a task in
the native format. Nothing in `src/taskgen/` is specific to any repository.

## What is in here

Two tasks satisfy the exercise; keifu is a supplementary run of the same pipeline. All three were
scored with the native harness:

| task | role | tests | families | best measured accuracy |
| --- | --- | ---: | ---: | --- |
| `jibsen__blzpack.ad89acf` | required: novel repository | 228 | 31 | 78.7% (n=5, Gemini 3.5 Flash) |
| `sqlite__sqldiff.839433d` | required: ProgramBench repository, new binary | 215 | 32 | 87.7% (n=5, Gemini 3.5 Flash) |
| `trasta298__keifu.3331426` | supplementary comparison | 253 | 31 | 93.9% (n=3, Gemini 3.5 Flash) |

[REPORT.md](REPORT.md) is the failure-mode analysis; its first section argues why each repository
was selected, from the recorded `preflight` gates. Raw results are under `artifacts/rollouts/`,
scored tables under `artifacts/report/`, final figures under `figures/`, and gate results under
`artifacts/qc/`.

## Requirements

Python 3.11 or newer, [uv](https://docs.astral.sh/uv/), and Docker with BuildKit and
`linux/amd64`. On Apple silicon:

```bash
brew install uv colima docker docker-buildx
colima start --vm-type vz --vz-rosetta --cpu 8 --memory 12 --disk 80
```

Provider keys are read from mini-swe-agent's `.env`, whose path is printed on every run; an
exported shell variable takes precedence. `ANTHROPIC_API_KEY` drives the authoring stages.
The solver's own key is needed from the first paid stage, because preflight asks that model too.

## Install

```bash
uv sync --locked --no-editable
.venv/bin/taskgen --help
```

`--locked` reproduces the versions in `uv.lock`; `--no-editable` installs `taskgen` as a normal
package instead of linking it to the checkout. After an edit under `src/`, re-run the command with
`--reinstall-package programbench-taskgen`, or run the CLI as
`PYTHONPATH=$PWD/src .venv/bin/python -m taskgen.cli ...` with the same arguments.

## Build a task

Nine stages run in order. Three are paid.

```
acquire → build-recipe → analysis → cleanroom → tests → package → prune → behaviors → qc
  free       PAID          PAID       free      PAID     free      free     free      free
```

`--start-at` and `--stop-after` take any stage name, so you can run the whole thing or a slice.
There is no skip-if-done: a paid stage in range is charged again, so always pass both flags.

```bash
# 1. Clone at a pinned commit. Writes configs/OWNER-NAME.yaml.
taskgen create https://github.com/OWNER/REPO --binary NAME --ref SHA --stop-after acquire

# 2. Gate the repo. Non-zero exit means pick a different repo.
taskgen preflight NAME --solver-model gemini/gemini-3.5-flash

# 3. Work out the build and catalogue the behaviour.
taskgen create NAME --start-at build-recipe --stop-after analysis

# 4. Set the test budget in configs/OWNER-NAME.yaml (see below), then:
taskgen create NAME --start-at cleanroom --stop-after qc
```

Between steps 3 and 4, set `authoring.cost_limit_per_stage`. It is charged per shard per round,
and shards are `ceil(families / families_per_shard)`, so one round can reach several times the
limit; `max_test_iterations` caps the rounds and multiplies it again. Re-running step 1 after
this regenerates the config and discards the edit.

Before paying for the test stage, confirm nothing under `artifacts/gold/<task-id>/docs/` is
source — that directory is what the solver is handed.

## Evaluate a task

```bash
taskgen eval NAME -m gemini/gemini-3.5-flash -n 1 --cost-limit 25   # one trial first
taskgen eval NAME -m gemini/gemini-3.5-flash -n 5 --cost-limit 25   # then five
taskgen eval NAME -m gemini/gemini-3.5-flash -n 0                   # free: re-score from disk
```

`-n` tops a run directory up to that many trials rather than adding that many; a trial that
already submitted is skipped, one that stopped early is rolled again. `--runs-dir` keeps two
configurations of one model apart and `--compare` draws a column per model. Ctrl-C is safe.

## Outputs

```text
configs/<owner>-<name>.yaml        task definition
tasks/<task-id>/                   published task: task.yaml, tests.json, behaviors.yaml, tests
artifacts/repos/<task-id>/         checkout, build recipe, analysis, test-creation log
artifacts/qc/<task-id>/            quality-gate results
artifacts/rollouts/<runs-dir>/     one directory per experiment, one per trial inside
artifacts/report/<runs-dir>/       heatmap.png+pdf, matrix.csv, summary.json
```

Blue shows mean family pass rate. Orange shows each family's worst and best trial, `0 → 100`,
coloured by the gap between them; darker orange means the trials disagreed more. A single trial
shows its one result, grey and unarrowed. Every column heading carries the overall test accuracy.
`--compare` adds a column per run directory and writes the same figure as `compare.png+pdf`.

## Commands

Every command takes a task by its id, a prefix of it, or a prefix of the binary name. `configs/`
also holds two candidates that were gated and never built, so commands that act on built tasks
name them and skip them.

| | |
|---|---|
| `taskgen create <repo-url\|task>` | build a task from a repo, or resume one by name |
| `taskgen preflight <task> --solver-model <model>` | reject a repo before spending on it |
| `taskgen qc <task>` | free — check a built task against every quality gate |
| `taskgen eval <task> -m <model>` | run a solver, score it, draw `heatmap.png` |
| `taskgen judge <task>` | advisory — an agent in the solver's image reviews each family's tests |
| `taskgen clean <task>` | delete the images and caches a build left behind |

## Safety

- **Pin `--ref`.** Without it you build whatever `HEAD` is today, and the task is not reproducible.
- **`--cost-limit` is per run, not per batch.** `-n 5 --cost-limit 20` authorises $100.
- **A run cut off by cost scores zero.** The solver is warned as the step limit nears, never as
  cost runs out, so it submits whatever was on disk. Keep the cost limit above what the step limit
  buys.
- **Name the task on `eval` and `clean`.** Without one they cover every task ever built, and
  `clean` with no task also empties the daemon's whole build cache.
- **Run one command against a task at a time.** `eval` and `clean` force-remove containers by
  image, so a second one started while a rollout is live kills the running solver.

## Development

`uv sync` installs the development dependencies too:

```bash
.venv/bin/python -m pytest -q      # needs neither Docker nor an API key
```

## Documentation

- [REPORT.md](REPORT.md) — what the tasks measured, and which results are valid
- [docs/architecture.md](docs/architecture.md) — stages, boundaries, invariants, known gaps

## Licence

The pipeline is MIT (`LICENSE`). Tasks under `tasks/` are derived works built against pinned
upstream commits: they redistribute no upstream source, shipping tests written against observed
behaviour plus a Dockerfile that clones the pinned commit at image-build time.

Each licence below was read from the pinned checkout, not from the project's web page.

| task | upstream | commit | licence |
| --- | --- | --- | --- |
| `jibsen__blzpack.ad89acf` | jibsen/brieflz | `ad89acf` | zlib |
| `sqlite__sqldiff.839433d` | sqlite/sqlite | `839433d` | public domain |
| `trasta298__keifu.3331426` | trasta298/keifu | `3331426` | MIT |

The approach follows ProgramBench (arXiv 2605.03546, §A.3.4), which treats the gold executable as
the complete specification.
