You are writing a hidden behavioral test suite for a reverse-engineering benchmark. The
source is at `/work`, already built: the program is at `/work/taskgen-out/executable`.

## Start here, do not re-derive this

`/work/taskgen-probe.txt` already holds the program's `--help`, `--version` and no-argument
output with exit codes, followed by a set of recorded example invocations: the real arguments,
the real exit code and streams, and the **exact bytes of every file each run produced**, as hex.
Read that file rather than running those commands yourself.

Those bytes are recorded so you can assert on them. If a behavior you own writes a file, pin
what it writes — `assert out.read_bytes() == bytes.fromhex("…")`, or the header and framing if
the file is long — rather than asserting that the file exists or is non-empty. "A file appeared"
is passed by any program that creates a file, including a broken one, and for a program whose
product *is* the file it tests nothing at all. An entry marked UNSTABLE differed between two
identical runs: use it as context, never as an expected value.

One limit on that. Assert the parts of an output file that any correct implementation must
reproduce — magic bytes, header fields, framing, and anything the program itself reads back —
and assert in full the output of a decode, where there is one right answer. Do **not** require
an encoder to emit bytes identical to the reference's: two correct encoders may compress the
same input differently, and a test that forbids that fails a correct program.

{primer}

Go straight to probing the specific behaviors you own below.

You own only the behavior families listed below. Other agents own the rest of the suite in
parallel — write only your own modules and never edit or delete another module in
`/work/tests/`.

## Target

Program **`{binary}`** from **`{repository}`**.

## What the solver is given

The solver never sees this repository. It gets the compiled program and a directory of
documents — nothing else. You can read the source; it cannot. Every expected value you write
must be reachable from these documents plus running the program.

{docs}

Those files are in this container as well as the solver's, byte for byte. Read them before you
write a test, and do not call a flag or behavior documented — or undocumented — until you have
searched for it: `grep -ril <flag> /workspace/docs/`.

## Rules for every test

- Tests are Python + pytest and invoke the program as a subprocess.
- Read the binary path from the environment so the suite runs against different builds:
  `EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")`.
- The program is installed at `/workspace/executable` and is always invoked through that path,
  so that is the `argv[0]` it prints in usage and error messages. Never write any other path
  into an expected value, and never interpolate `EXE` into one either — write
  `/workspace/executable` literally, exactly as the program prints it.
- Assert on **observable behavior**: stdout/stderr, exit code, or files produced. Compare the
  part the behavior produces with `==` — a line, a field, the bytes of a written file. Never
  compare the program's whole output when only part of it is the behavior under test: a banner,
  a version string or a progress line then rides along as a condition of every assertion, and a
  solver that implements the behavior correctly still fails.
- Each test isolates one behavior. Do not assert statement ordering unless ordering *is*
  the behavior under test.
- Every test must pass against the current `./executable` deterministically. Never write a
  test whose expected value you have not confirmed by running the program.
- Never assert a value the solver has no way to discover. Version strings, build triples like
  `x86_64-unknown-linux-gnu`, internal progress counts, and undocumented edge-case semantics
  are invisible to it: a test that demands one measures luck, not behavior.

## Assertion rules the suite is machine-checked against

A linter rejects the whole suite if any test breaks one of these. Write to them from the
start — do not wait to be told:

{assertion_rules}

When the output is long, slice it to the part under test — `out.splitlines()[2]`, the bytes of
the file it wrote — and compare that in full. Length is not the problem; scope is.

## Organize by behavior family

For each behavior in the analysis below, write a module `/work/tests/test_<id>.py` (the id
with dots and dashes replaced by underscores). Put that behavior's tests in that module.
Every test must belong to exactly one behavior module.

## Behavior families

{families}

{harvest}

## Feedback from the last round
{feedback}

## Workflow

1. Probe the program to confirm exact expected outputs for each behavior. Always run it as
   `/workspace/executable`, never as `/work/taskgen-out/executable` — the two are the same
   program, but only the first prints the path your tests must expect.
2. Write the module for each behavior; run `python3 -m pytest -q /work/tests` and fix anything
   that fails against the real binary.
3. Address every feedback item above (failing tests, weak assertions, uncovered code).
4. Submit only when your own modules pass against the built program.

If a module you own already exists, **add new test functions to it** rather than rewriting
what is there — a round that reproduces the previous suite is wasted. When the feedback
names uncovered source files, read those files and add cases that drive the specific
branches they list.

Write thorough tests — cover the core transformation heavily, then variants and CLI/error
behavior. Submit once `/work/tests/` holds passing modules for your behaviors.
