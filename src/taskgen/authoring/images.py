"""The uniform toolchain image the construction agents run inside.

It is the template's `toolchain` stage built as a standalone image, so build/analysis/
test-creator agents all run in the same environment the gold build uses.
"""

import hashlib
import json
import tempfile
import time
from pathlib import Path

from taskgen import docker_run
from taskgen.config import TaskConfig

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "cleanroom_template"
TOOLCHAIN_IMAGE = "taskgen-toolchain:v3"
PROBE_PATH = "/work/taskgen-probe.txt"
# Where the cleanroom runs the program. The prepared image installs the gold binary here too,
# so a test authored against it sees the same `argv[0]` the evaluator will pass.
WORKSPACE_EXECUTABLE = "/workspace/executable"
# Where the cleanroom puts the solver's documents; the prepared image mirrors it so a shard
# reads the same files from disk instead of being handed them through its prompt.
WORKSPACE_DOCS = "/workspace/docs"
# Bump whenever the prepared-image contract changes, so a stale cached image is never reused.
PREPARED_TAG = "v5"
EXAMPLES_PATH = "/work/taskgen-examples.json"
RECORDER_PATH = "/work/taskgen-record.py"

# Baked into the prepared image so every shard reads the same answers. Each invocation is fed
# /dev/null and capped by `timeout`, or a program waiting on stdin hangs the image build; the
# status is captured before `head` truncates it, since agents assert on these exit codes.
_PROBE_SCRIPT = f"""
cd /work
exe={WORKSPACE_EXECUTABLE}
probe() {{
  printf '=== %s %s ===\\n' "$exe" "$*"
  out=$(timeout 10 "$exe" "$@" </dev/null 2>&1); rc=$?
  printf '%s\\n' "$out" | head -60
  printf '(exit %s)\\n\\n' "$rc"
}}
{{
  probe --help
  probe -h
  probe --version
  printf '=== %s (no arguments) ===\\n' "$exe"
  out=$(timeout 10 "$exe" </dev/null 2>&1); rc=$?
  printf '%s\\n' "$out" | head -20
  printf '(exit %s)\\n' "$rc"
}} > {PROBE_PATH} 2>&1
true
"""


def probe_examples(cfg: TaskConfig) -> list[dict]:
    """The invocations the analysis stage found informative, or [] if it named none.

    Read here rather than passed in, so the tag and the image are keyed on the same list.
    """
    from taskgen.authoring.repo_analysis import load_analysis

    try:
        found = load_analysis(cfg).get("examples")
    except Exception:
        return []
    return [e for e in found if isinstance(e, dict) and e.get("argv") is not None] if isinstance(found, list) else []


def _record_examples(cid: str, cfg: TaskConfig) -> None:
    """Append the recorded transcript to the probe file. Never fatal: failing here would
    discard an already-compiled image."""
    examples = probe_examples(cfg)
    if not examples:
        print("  analysis named no examples — shards get --help only, and will assert accordingly", flush=True)
        return
    with tempfile.TemporaryDirectory() as ctx:
        spec = Path(ctx) / "examples.json"
        spec.write_text(json.dumps(examples))
        docker_run.run(["cp", str(spec), f"{cid}:{EXAMPLES_PATH}"], timeout=120)
        docker_run.run(
            ["cp", str(Path(__file__).parent / "probe_record.py"), f"{cid}:{RECORDER_PATH}"], timeout=120
        )
    done = docker_run.run(
        ["exec", cid, "bash", "-lc",
         f"python3 {RECORDER_PATH} {EXAMPLES_PATH} {WORKSPACE_EXECUTABLE} /work/recorded.txt "
         f"&& cat /work/recorded.txt >> {PROBE_PATH}"],
        timeout=900,
        check=False,
    )
    if done.returncode != 0:
        print(f"  recording examples failed ({done.stderr.strip()[:200]}); shards get --help only", flush=True)
    else:
        print(f"  recorded {len(examples)} reference invocation(s) for the shards to assert on", flush=True)


def gold_docs(cfg: TaskConfig) -> Path:
    """The documents the solver is given, written by the cleanroom stage.

    Raises rather than continuing without them: a test-creator that cannot read the solver's
    documents cannot judge whether an expected value is discoverable, and would say it can.
    """
    docs = cfg.gold_dir / "docs"
    if not docs.is_dir() or not any(docs.iterdir()):
        raise RuntimeError(
            f"{cfg.task_id}: no solver documents at {docs} — run `taskgen create --start-at cleanroom` "
            "before the tests stage"
        )
    return docs


_toolchain_ready = False


def ensure_toolchain_image(platform: str) -> str:
    """Build (once) and return the toolchain image ref.

    Memoized: the authoring stages call this on every agent launch, and each miss costs a
    `docker image inspect` round-trip.
    """
    global _toolchain_ready
    if not _toolchain_ready:
        if docker_run.run(["image", "inspect", TOOLCHAIN_IMAGE], check=False).returncode != 0:
            docker_run.build_image(
                TEMPLATE_DIR, TEMPLATE_DIR / "Dockerfile", TOOLCHAIN_IMAGE,
                platform=platform, target="toolchain", label="toolchain",
            )
        _toolchain_ready = True
    return TOOLCHAIN_IMAGE


def prepared_tag(cfg: TaskConfig, docs: Path) -> str:
    """Tag keyed on everything baked into the image, so a changed recipe or docs allowlist is a
    cache miss rather than a silently reused image from the superseded inputs."""
    key = hashlib.sha256(PREPARED_TAG.encode())
    for name in ("build.sh", "build-coverage.sh", "taskgen-coverage.sh"):
        script = cfg.repo_dir / "build" / name
        key.update(script.read_bytes() if script.is_file() else b"")
    for doc in sorted(docs.iterdir()):
        key.update(doc.name.encode())
        key.update(doc.read_bytes())
    # The recorded transcript is baked in, so a changed example list is a different image.
    key.update(json.dumps(probe_examples(cfg), sort_keys=True).encode())
    key.update((Path(__file__).parent / "probe_record.py").read_bytes())
    return f"taskgen-prepared/{cfg.task_id}:{PREPARED_TAG}-{key.hexdigest()[:12]}"


def ensure_prepared_image(cfg: TaskConfig) -> str:
    """Source, gold build, coverage build, the solver's docs and a `--help`/`--version` probe
    baked into one image.

    Compiled once per task rather than once per shard per round. The gold binary is installed at
    `WORKSPACE_EXECUTABLE` so tests see the same `argv[0]` the evaluator will pass.
    """
    docs = gold_docs(cfg)
    tag = prepared_tag(cfg, docs)
    if docker_run.run(["image", "inspect", tag], check=False).returncode == 0:
        return tag
    print("  compiling the repo once for the whole test loop (the longest wait in this stage)…", flush=True)
    t0 = time.time()
    build_dir = cfg.repo_dir / "build"
    cid = docker_run.run(
        ["run", "-d", "--platform", cfg.platform, "--network", "bridge"]
        + [ensure_toolchain_image(cfg.platform), "sleep", "7200s"]
    ).stdout.strip()
    try:
        docker_run.run(["exec", cid, "mkdir", "-p", "/work/tests"], timeout=60)
        docker_run.run(["cp", f"{cfg.checkout}/.", f"{cid}:/work"], timeout=1800)
        for name in ("build.sh", "build-coverage.sh", "taskgen-coverage.sh"):
            script = build_dir / name
            if script.exists() and script.read_text().strip():
                docker_run.run(["cp", str(script), f"{cid}:/work/{name}"], timeout=120)
        docker_run.run(
            ["exec", cid, "bash", "-lc"]
            + [
                "cd /work && chmod +x build.sh && ./build.sh && test -x taskgen-out/executable && "
                # Installed before the coverage build, which is free to clean and rebuild in place.
                f"install -D -m 755 taskgen-out/executable {WORKSPACE_EXECUTABLE} && "
                # `-C instrument-coverage` writes counters no stock toolchain can read: rustup ships
                # llvm-profdata/llvm-cov only as an opt-in component, and without it a Rust coverage
                # recipe runs, finds no tools and reports nothing.
                "if [ -s build-coverage.sh ]; then "
                "  if command -v rustup >/dev/null; then "
                "    rustup component add llvm-tools || rustup component add llvm-tools-preview || true; "
                "  fi; "
                "  chmod +x build-coverage.sh && ./build-coverage.sh; "
                "fi && "
                # The reference binary is what the whole loop authors against; never commit without it.
                f"test -x {WORKSPACE_EXECUTABLE}"
            ],
            timeout=3600,
        )
        docker_run.copy_into(cid, docs, WORKSPACE_DOCS, timeout=300)
        docker_run.run(["exec", cid, "bash", "-lc", _PROBE_SCRIPT], timeout=300, check=False)
        _record_examples(cid, cfg)
        docker_run.run(["commit", cid, tag], timeout=900)
        print(f"  repo compiled and image ready in {time.time() - t0:.0f}s", flush=True)
    finally:
        docker_run.run(["rm", "-f", cid], check=False, timeout=120)
    return tag
