import json
import shutil
import tempfile
from pathlib import Path

import yaml
from programbench.eval.eval import parse_test_results

from taskgen.archive import branch_id, deterministic_targz
from taskgen.build_gold import gold_manifest
from taskgen.config import TaskConfig
from taskgen.testrun import run_branch_against_gold

RUNNER_DIR = Path(__file__).with_name("branch_runner")

# Why a test was retired. The ids match the ones the published ProgramBench tasks use in
# `tests.json`, so `ignored_tests` here is the same record a task shipped by the benchmark
# carries. `dummy_pass` is written later, by the prune stage.
GOLD_FAIL = "gold_fail"
NONDETERMINISTIC = "nondeterministic"


def retire(name: str, reason_id: str) -> dict:
    """One `ignored_tests` entry, in the harness's own shape (`reasons` is a list)."""
    return {"name": name, "reasons": [{"id": reason_id}]}


def read_branch(cfg: TaskConfig) -> tuple[str, dict]:
    """The single branch's id and its tests.json record."""
    data = json.loads((cfg.task_dir / "tests.json").read_text())
    branches = list(data["branches"])
    if len(branches) != 1:
        raise RuntimeError(f"{cfg.task_id}: expected exactly one test branch, found {branches}")
    return branches[0], data["branches"][branches[0]]


def write_branch(cfg: TaskConfig, bid: str, tests: list[str], ignored: list[dict]) -> None:
    (cfg.task_dir / "tests.json").write_text(
        json.dumps(
            {
                "branches": {
                    bid: {
                        "ignored": False,
                        "ignore_reason": "",
                        "tests": sorted(tests),
                        "ignored_tests": sorted(ignored, key=lambda e: e["name"]),
                    }
                }
            },
            indent=2,
            sort_keys=True,
        )
    )


def stage_branch(cfg: TaskConfig, dest: Path) -> Path:
    """Assemble the eval/ tree the archive unpacks to: the shared runner plus this
    task's tests, and a MANIFEST so run.sh can delete anything a submission planted.

    Public because the test-creator validates with it too: authoring must exercise the suite
    through the same runner the evaluator uses, or "passes gold" does not transfer."""
    staged = dest / "eval"
    shutil.copytree(cfg.test_src, staged)
    for name in ("run.sh", "pytest.ini"):
        shutil.copy2(RUNNER_DIR / name, staged / name)
    (staged / "run.sh").chmod(0o755)
    files = sorted(p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file())
    (staged / "MANIFEST").write_text("".join(f"{p}\n" for p in files))
    return dest


def pack_branch(cfg: TaskConfig) -> tuple[str, Path, str]:
    """Pack the staged branch. Returns (branch_id, archive path, archive sha256).

    The branch id covers everything shipped — tests, runner and manifest — so any change
    to what the evaluator executes produces a new branch.
    """
    if not cfg.test_src.exists():
        raise RuntimeError(f"{cfg.task_id}: no test sources at {cfg.test_src}")
    with tempfile.TemporaryDirectory() as tmp:
        staged = stage_branch(cfg, Path(tmp))
        bid = branch_id(staged)
        archive = cfg.blob_dir / "tests" / f"{bid}.tar.gz"
        digest = deterministic_targz(staged, archive)
    for stale in archive.parent.glob("*.tar.gz"):
        if stale != archive:
            stale.unlink()
    return bid, archive, digest


def probe_branch(cfg: TaskConfig, dest: Path) -> tuple[str, str]:
    """Branch id and archive sha256 for the current sources, packed under `dest` instead of
    the blob dir. Lets a checker compare against `tests.json` without touching what ships."""
    staged = stage_branch(cfg, dest)
    bid = branch_id(staged)
    return bid, deterministic_targz(staged, dest / f"{bid}.tar.gz")


def package_tests(cfg: TaskConfig) -> dict:
    """Pack the branch, take JUnit names from real gold runs, write native metadata.

    Run `test_repeats` times: the paper keeps only tests that pass gold deterministically
    (§2.2, §A.3.4). Failing ones retire as `gold_fail`, unstable ones as `nondeterministic`.
    """
    gold = gold_manifest(cfg)
    bid, archive, digest = pack_branch(cfg)
    print(f"  running the suite {cfg.test_repeats}x against the reference binary…", flush=True)
    runs: list[dict[str, bool]] = []
    exits: list[int] = []
    for _ in range(cfg.test_repeats):
        xml, exit_code = run_branch_against_gold(cfg, archive)
        result = parse_test_results(xml, branch=bid)
        runs.append({t.name: t.is_resolved for t in result.test_results})
        exits.append(exit_code)

    seen = sorted({name for run in runs for name in run})
    names = [n for n in seen if all(run.get(n) for run in runs)]
    unstable = [n for n in seen if n not in names and any(run.get(n) for run in runs)]
    failed = [n for n in seen if n not in names and n not in unstable]
    if not names:
        raise RuntimeError(f"{cfg.task_id}: no test passes the gold executable; there is no task here")

    cfg.task_dir.mkdir(parents=True, exist_ok=True)
    (cfg.task_dir / "task.yaml").write_text(
        yaml.safe_dump(
            {
                "repository": cfg.repository,
                "commit": cfg.commit,
                "language": cfg.language,
                "difficulty": cfg.difficulty,
                "eval_clean_hashes": [gold["executable_sha256"]],
            },
            sort_keys=False,
        )
    )
    write_branch(
        cfg,
        bid,
        names,
        [retire(n, GOLD_FAIL) for n in failed] + [retire(n, NONDETERMINISTIC) for n in unstable],
    )
    manifest = {
        "task_id": cfg.task_id,
        "branch": bid,
        "archive": str(archive.relative_to(cfg.blob_dir.parents[1])),
        "archive_sha256": digest,
        "repeats": cfg.test_repeats,
        "n_tests": len(names),
        "n_retired": len(failed) + len(unstable),
        # run.sh exits non-zero exactly when that run had a failure, so these track `failed`
        # and `unstable`. A zero exit alongside retired tests would mean run.sh swallowed one.
        "run_sh_exits": exits,
        "tests": names,
        "retired_gold_fail": failed,
        "retired_nondeterministic": unstable,
    }
    (cfg.blob_dir / "package.json").write_text(json.dumps(manifest, indent=2))
    return manifest

