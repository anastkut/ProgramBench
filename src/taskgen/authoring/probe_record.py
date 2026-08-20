"""Records the reference binary's real output for the test-creator shards to assert on.

Runs inside the prepared image with no taskgen imports. Each example runs twice; anything that
differs is marked unstable rather than offered as an expected value.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HEX_LIMIT = 256  # bytes of each output file transcribed; enough to pin a header and framing
STREAM_LIMIT = 2000  # characters of stdout/stderr kept per example
TIMEOUT = 20


def _materialize(setup: list, root: Path) -> list[str]:
    """Create an example's input files and describe them for the transcript."""
    described = []
    for item in setup or []:
        path = root / item["path"]
        # Model-supplied: an absolute or `..` path would write anywhere, executable included.
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"example path {item['path']!r} resolves outside {root}")
        path.parent.mkdir(parents=True, exist_ok=True)
        if "hex" in item:
            body = bytes.fromhex("".join(item["hex"].split()))
        elif "repeat" in item:
            # A large or highly-compressible input stated as a rule, so the example stays small.
            body = (item["repeat"]["text"] * int(item["repeat"]["count"])).encode()
        else:
            body = str(item.get("text", "")).encode()
        path.write_bytes(body)
        shown = item.get("hex") or item.get("repeat") or item.get("text", "")
        described.append(f"  {item['path']}  ({len(body)} bytes)  {json.dumps(shown)[:160]}")
    return described


def _run(example: dict, exe: str) -> dict:
    """One execution in a fresh directory; returns everything observable about it."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        described = _materialize(example.get("setup"), root)
        proc = subprocess.run(
            [exe, *[str(a) for a in example.get("argv", [])]],
            cwd=root,
            input=str(example.get("stdin", "")).encode(),
            capture_output=True,
            timeout=TIMEOUT,
        )
        produced = {}
        for name in example.get("captures") or []:
            target = root / name
            produced[name] = target.read_bytes() if target.is_file() else None
        return {
            "inputs": described,
            "exit": proc.returncode,
            "stdout": proc.stdout.decode("utf-8", "replace")[:STREAM_LIMIT],
            "stderr": proc.stderr.decode("utf-8", "replace")[:STREAM_LIMIT],
            "produced": produced,
        }


def _stream(label: str, text: str) -> str:
    if not text:
        return f"{label}: (empty)\n"
    return f"{label}:\n" + "".join(f"    {line}\n" for line in text.splitlines())


def _file_block(name: str, body: bytes | None, stable: bool) -> str:
    if body is None:
        return f"  {name}: not created\n"
    if not stable:
        return f"  {name}: UNSTABLE — differed between two identical runs; do not assert on its bytes\n"
    head = body[:HEX_LIMIT]
    more = f" (first {HEX_LIMIT} of {len(body)})" if len(body) > HEX_LIMIT else ""
    return (
        f"  {name}  ({len(body)} bytes){more}\n"
        f"    hex: {head.hex()}\n"
        f'    python: bytes.fromhex("{head.hex()}")\n'
    )


def record(examples: list, exe: str) -> str:
    out = [
        "Recorded behavior of the reference binary. Every value below was produced by running",
        "it -- these are facts about the program, not a description of it. Assert on them.",
        "",
    ]
    for example in examples:
        name = example.get("id") or "example"
        out.append(f"=== example: {name} ===")
        if note := example.get("note"):
            out.append(f"note: {note}")
        try:
            first, second = _run(example, exe), _run(example, exe)
        except Exception as exc:  # a bad example must not cost the whole transcript
            out.append(f"  could not run: {type(exc).__name__}: {exc}\n")
            continue
        if first["inputs"]:
            out.append("input files:")
            out.extend(first["inputs"])
        out.append(f"$ {Path(exe).name} {' '.join(str(a) for a in example.get('argv', []))}")
        if example.get("stdin"):
            out.append(f"  stdin: {json.dumps(example['stdin'])[:160]}")
        steady = first["exit"] == second["exit"] and first["stderr"] == second["stderr"]
        out.append(f"exit {first['exit']}" + ("" if steady else "  (UNSTABLE: differed between runs)"))
        out.append(_stream("stdout", first["stdout"]).rstrip("\n"))
        out.append(_stream("stderr", first["stderr"]).rstrip("\n"))
        if first["produced"]:
            out.append("output files:")
            for fname, body in first["produced"].items():
                out.append(_file_block(fname, body, body == second["produced"].get(fname)).rstrip("\n"))
        out.append("")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    spec, exe, dest = sys.argv[1], sys.argv[2], sys.argv[3]
    examples = json.loads(Path(spec).read_text())
    Path(dest).write_text(record(examples, exe))
