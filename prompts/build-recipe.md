You are preparing a reverse-engineering benchmark task from a source repository. The
repository is checked out at `/src`. Your job is to work out how to build its program and
capture that as reproducible shell scripts.

## Target

Build the program **`{binary}`** from the `{repository}` repository.

## Both scripts must work from any directory

The checkout is at `/src` **for you, right now**. Later stages copy the same tree to other
paths and run your scripts there, so a script that says `cd /src` breaks the moment it leaves
your container. Never write an absolute path to the source tree. Operate on the working
directory you are started in, or anchor to the script itself:

```sh
cd "$(dirname "$0")"     # if you need to be sure
```

Your recipe is validated by running it from a directory that is *not* `/src`, so a hardcoded
path fails immediately and comes back to you as a repair.

## What you must produce (all paths relative to the source tree root)

1. **`taskgen-build.sh`** — builds the program and leaves exactly:
   - `taskgen-out/executable` — the built program, executable.

2. **`taskgen-build-coverage.sh`** — builds a **coverage-instrumented** version of the same
   program at `taskgen-out/executable-cov`, so line coverage can be measured while running
   it (`gcc/clang --coverage` for C/C++, `go build -cover` for Go, `-C instrument-coverage`
   for Rust, etc.). If instrumentation is genuinely impossible, still create the file and
   have it copy the normal binary to `taskgen-out/executable-cov` so the pipeline continues.

3. **`taskgen-coverage.sh`** — reads the counters the instrumented binary just wrote and
   prints **one line of JSON on stdout**, nothing else on that line:

   ```json
   {{"percent": 98.8, "uncovered": [["sqldiff.c:1120-1141", 21], ["sqldiff.c:880-889", 10]]}}
   ```

   - `percent` — total line coverage across the program's own source, 0-100.
   - `uncovered` — `[region, uncovered_line_count]` pairs, **most-uncovered first**. A region
     must be *finer than a whole file* (a line range or a function), because different agents
     are handed different regions of the same file to write tests for.
   - Exclude build directories and vendored third-party code; count the program's own source.

   This script is run with `bash`, **after** the test suite, in the same container, with the
   working directory set to the source tree root. `GOCOVERDIR=/cov` is already exported, so Go builds
   find their counters there; toolchains that write counters beside their own notes files
   (e.g. gcov's `.gcda` next to `.gcno`) need nothing extra. Use whatever your toolchain
   provides (`gcov`, `go tool covdata textfmt`, `llvm-cov export`, ...) and reduce its output
   to the JSON line above. The rest of the pipeline parses only that line, so the shape is
   identical for every language.

## How to work

1. Read `README`, `INSTALL`, `CONTRIBUTING`, `.github/workflows`, and the build files
   (`Makefile`, `configure`, `Cargo.toml`, `go.mod`, `CMakeLists.txt`) to learn the build.
2. Install any missing build dependencies with `apt-get`/the language toolchain (network is
   available **now**, during construction).
3. Write `taskgen-build.sh`, run it, and confirm `taskgen-out/executable` exists and starts.
   Never put a smoke test inside the script: many programs take only file arguments and exit
   non-zero on `--help`, and under `set -e` that fails the build everywhere it is later run.
4. Write and run `taskgen-build-coverage.sh`, confirm `taskgen-out/executable-cov` exists.
5. Exercise the instrumented binary a few times, then write `taskgen-coverage.sh` and run it.
   Confirm it prints one parseable JSON line with a plausible `percent` and a non-empty
   `uncovered` list.

Only submit once all three scripts exist and `taskgen-out/executable` runs. Keep the scripts
minimal and deterministic (pin versions where the build allows), and build in parallel
where the build system supports it (`make -j"$(nproc)"`, `cargo build -j "$(nproc)"`) —
these scripts are on the critical path of every later stage.
