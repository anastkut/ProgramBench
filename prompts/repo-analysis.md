You are analyzing a program to plan a behavioral test suite for a reverse-engineering
benchmark. The source repository is at `/src`; your working directory `/work` holds a copy
built for you with the same recipe the graded binary comes from, `/work/taskgen-build.sh`,
which puts the program at `/work/taskgen-out/executable`. If that path is missing the build
failed: read `/work/taskgen-build.log`, and if you build the program some other way, say so
in your primer — your flags are not the ones the solver is graded against.

## Target

Program **`{binary}`** from **`{repository}`**.

## Produce `/work/analysis.json`

A single JSON object:

```json
{{
  "primer": "how to drive the program: invocation shape, what its output looks like, how to build inputs, and any gotcha that cost you time",
  "behaviors": [
    {{
      "id": "short.kebab-id",
      "description": "one line: what observable behavior this is",
      "importance": "core | variant | cli",
      "evidence": "a --help line, a man-page section, or a probe that reveals it"
    }}
  ],
  "examples": [
    {{
      "id": "short-kebab-id",
      "note": "one line: what this invocation demonstrates",
      "setup": [{{"path": "in.txt", "text": "file contents to create before the run"}}],
      "argv": ["in.txt", "out.bin"],
      "captures": ["out.bin"]
    }}
  ],
  "harvestable_tests": ["repo-relative paths to existing behavioral tests worth reusing"],
  "docs": ["repo-relative paths to usage docs to ship to the solver (README, man pages, help)"],
  "doc_redactions": {{"<a path from docs above>": ["## Heading line whose section must not ship"]}},
  "assets": ["repo-relative paths to BINARY files a solver could not possibly recreate (images, archives, compiled artifacts) — never text"]
}}
```

## Guidance

- **primer**: 5–15 lines, written for an engineer who has never seen this program and must
  start writing tests immediately. Give the exact invocation form, a real command with its
  real output, how to construct input files, and anything that wasted your time (a flag that
  needs an argument, output that goes to stderr, an exit code that is not what you expect).
  Several agents later start from this instead of rediscovering it one by one, so what you
  write here is read many times — be concrete and quote real output, never summarize.
- **importance**: `core` = what the program is fundamentally for (its main transformation);
  `variant` = options and flags that modify core behavior; `cli` = argument handling and
  error reporting. Aim for roughly 60% core / 25% variant / 15% cli across the behaviors.
- **evidence** must be real: quote the `--help` line or man-page section, or give the exact
  probe command (e.g. "probe: run with two files differing in one line"). Every behavior a
  test later checks must be discoverable this way by someone who only has the binary + docs.
  So cite only a file you listed in `docs`, the program's own output, or a probe — the solver
  never sees the repository, and evidence naming any other repo file is rejected.
- **docs**: only usage documentation — never source files. Prefer README, `*.1`/`*.scd` man
  pages, and generated help. Exclude anything that reveals the implementation. A path under
  `tests/`, `bench*/`, `fuzz/` or `.github/`, or named `CONTRIBUTING*`, is rejected: it
  describes the project's own process, not how to use the program.
- **doc_redactions**: a doc is rarely all usage, and the solver must *rediscover* the design,
  not read it. Name the sections to cut: architecture, internal design, "how it works",
  algorithms and data structures, file-by-file source tours, contributing and dev setup. Keep
  everything a user needs: invocation, flags, input/output formats, examples, exit codes, error
  messages, installation. Give each heading line exactly as it appears in the file, `#` marks
  and all — that line and everything under it down to the next heading of the same or higher
  level is deleted, and a heading that is not found **stops the pipeline**, so copy it character
  for character. Both markdown heading styles work — `## Heading`, and a title underlined with
  `===` or `---` — and you may name either by its words alone. A closed `## Heading ##` and a
  roff `.SH NAME` are still unredactable, so leave such a doc out of `docs` rather than listing
  sections of it. Leave the key out, or map a doc to `[]`, when the whole file is usage.
- **assets**: almost always empty. List a file ONLY if a behavior *in your own inventory above*
  cannot be exercised at all without that exact file, and its bytes are ones nobody could write
  by hand — a PNG, a zip, a compiled object. A file merely existing in the repo is not enough:
  demo inputs, example programs and fixtures for features you did not inventory must not be
  listed. Plain-text fixtures (sample CSV, input records, scripts) are never assets — whoever
  writes the tests creates those in three lines of Python. **Listing a file here stops the
  pipeline and rejects the repo**, so if a behavior can be exercised with a fixture you could
  describe in words, leave this empty and say so in that behavior's evidence instead.
- **examples**: the invocations you ran that a test should be built from. You are the only
  stage that runs the program while knowing what its arguments mean; whoever writes the tests
  gets your descriptions and nothing else, so anything you do not record here has to be
  guessed at. Each entry is
  `{{"id": "...", "note": "...", "setup": [...], "argv": [...], "stdin": "...", "captures": [...]}}`.
  `setup` creates input files before the run — `{{"path": "in.txt", "text": "..."}}`, or
  `{{"path": ..., "hex": "0a1b2c"}}` for binary, or
  `{{"path": ..., "repeat": {{"text": "ab", "count": 5000}}}}` for a large or highly compressible
  one. `argv` is everything after the program name, `captures` names the files the run should
  produce. Paths are relative; each example runs in its own empty directory.

  These get executed against the reference binary and their real exit codes, streams and
  **output-file bytes** are recorded for the test authors. That matters most when the program's
  product is a file rather than text on a stream: "an output file exists" is a test any broken
  program passes, and only recorded bytes let someone write a real one. So for anything that
  writes a file, capture it.

  Where the program reads a format it also writes, one example is worth more than all the
  others: **make the reference produce an artifact, then feed those exact bytes back in.** Run
  the encode yourself, `xxd -p` the result, and put that string in a `setup` entry's `hex` with
  the decode in `argv`. Without it, a candidate that invents its own format compresses and
  decompresses its own files perfectly and passes everything — round-tripping a program against
  itself only proves it agrees with itself. This is the one example that proves it read *this*
  format. Include it for any codec, archiver, encoder, or assembler with a matching disassembler.

  Recorded bytes are for *reading* the format, not for demanding the program re-derive it byte
  for byte. A test may assert the header, the magic, the framing, and anything the reference
  decodes; it must not require a candidate's encoder to emit output identical to the reference's,
  because two correct encoders may legitimately choose differently and the benchmark passes both.

  Aim for 10–25 examples covering your core behaviors, each with the smallest input that shows
  the behavior.

- Explore thoroughly: read the docs, run `./taskgen-out/executable --help` and subcommands,
  read any existing `test*/`, and probe the program with varied inputs before deciding.

Aim for 12–30 behaviors that together cover the program's documented surface. Submit once
`/work/analysis.json` is valid JSON with a non-empty `behaviors` list.
