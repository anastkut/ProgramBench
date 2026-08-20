"""Stage 7 — retire every test a degenerate program passes (paper §2.2, §5.1).

A test a no-op passes is a free point, and no static rule can see it: the assertion may be
strong and the program simply never reached.
"""

import ast
import json
import tempfile
from pathlib import Path

from taskgen.archive import deterministic_targz
from taskgen.config import TaskConfig
from taskgen.evaluate import evaluate_archive
from taskgen.package_tests import pack_branch, read_branch, retire, write_branch

# Each entry is a compile.sh body that must still produce ./executable. Keep them
# behaviourally distinct: two dummies with the same observable behavior cost two Evaluator
# runs and find the same tests.
DUMMY_CANDIDATES = {
    "noop": "printf '#!/bin/sh\\nexit 0\\n' > executable\nchmod +x executable\n",
    "argument-echo": "printf '#!/bin/sh\\necho \"$@\"\\n' > executable\nchmod +x executable\n",
    # Heredoc: the cleanroom's /bin/sh is dash, which takes a nested-quoted printf's escapes literally.
    "help-only": (
        "cat > executable <<'EOS'\n"
        "#!/bin/sh\n"
        'if [ "$1" = --help ]; then echo Usage; exit 0; fi\n'
        "exit 1\n"
        "EOS\n"
        "chmod +x executable\n"
    ),
}
DUMMY_PASS = "dummy_pass"
PRUNE_JSON = "prune.json"


def _dummy_archive(body: str, dest: Path) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)
        script = src / "compile.sh"
        script.write_text(f"#!/bin/sh\nset -e\n{body}")
        script.chmod(0o755)
        deterministic_targz(src, dest)
    return dest


def _delete_retired(cfg: TaskConfig, retired: set[str]) -> int:
    """Delete retired test functions from the sources: a kept one still runs on every scoring
    pass and still counts against the harness's 3600s budget, for a discarded result."""
    removed = 0
    for path in sorted((cfg.test_src / "tests").glob("test_*.py")):
        drop = {n.rsplit(".", 1)[-1] for n in retired if n.rsplit(".", 2)[-2] == path.stem}
        if not drop:
            continue
        tree = ast.parse(source := path.read_text())
        lines = source.splitlines(keepends=True)
        cut = {
            i
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in drop
            for i in range(node.lineno - 1 - len(node.decorator_list), node.end_lineno)
        }
        removed += len(drop)
        body = "".join(line for i, line in enumerate(lines) if i not in cut).rstrip() + "\n"
        if any(isinstance(n, ast.FunctionDef) and n.name.startswith("test_") for n in ast.parse(body).body):
            path.write_text(body)
        else:
            path.unlink()  # every test in the module was retired; the module is dead weight
    print(f"  removed {removed} retired test(s) from the sources", flush=True)
    return removed


def prune_dummy_passing(cfg: TaskConfig) -> dict:
    """Score each degenerate program against the suite and retire everything they pass."""
    out_dir = cfg.qc_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bid, record = read_branch(cfg)
    active = set(record["tests"])

    candidates: dict[str, dict] = {}
    passed_by_any: set[str] = set()
    for i, (name, body) in enumerate(DUMMY_CANDIDATES.items(), 1):
        print(f"  scoring degenerate program {i}/{len(DUMMY_CANDIDATES)}: {name}…", flush=True)
        archive = _dummy_archive(body, out_dir / f"dummy-{name}.tar.gz")
        result = evaluate_archive(cfg, archive, out_dir / f"dummy-{name}.eval.json")
        # No results means the suite never ran; pruning nothing would certify it clean instead.
        if not result.test_results:
            raise RuntimeError(
                f"{cfg.task_id}: the '{name}' degenerate program produced no test results "
                f"(error_code={result.error_code}); the suite did not run, so nothing was measured"
            )
        passed = sorted({t.name for t in result.test_results if t.is_resolved} & active)
        print(f"    {name}: scored {result.score:.0%}, passes {len(passed)} active test(s)", flush=True)
        passed_by_any.update(passed)
        candidates[name] = {
            "score": result.score,
            "n_tests": len(result.test_results),
            "error_code": result.error_code,
            "passed": passed,
        }

    keep = sorted(active - passed_by_any)
    if not keep:
        raise RuntimeError(
            f"{cfg.task_id}: every active test is passed by a degenerate program; "
            "the suite measures nothing and the tests stage has to be re-run"
        )
    _delete_retired(cfg, passed_by_any | {e["name"] for e in record["ignored_tests"]})
    # The sources just shrank, so the old archive and branch id describe a suite that is gone.
    bid, _archive, _digest = pack_branch(cfg)
    write_branch(cfg, bid, keep, record["ignored_tests"] + [retire(n, DUMMY_PASS) for n in sorted(passed_by_any)])

    manifest = {
        "task_id": cfg.task_id,
        "branch": bid,
        "n_before": len(active),
        "n_pruned": len(passed_by_any),
        "n_after": len(keep),
        "worst_score_before_prune": round(max((c["score"] for c in candidates.values()), default=0.0), 4),
        "candidates": candidates,
    }
    (out_dir / PRUNE_JSON).write_text(json.dumps(manifest, indent=2))
    return manifest
