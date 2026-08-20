import json
import tarfile
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from taskgen import docker_run
from taskgen.archive import sha256_file
from taskgen.assertion_lint import ADVISORY, lint_source
from taskgen.build_gold import gold_manifest
from taskgen.config import TaskConfig
from taskgen.package_tests import probe_branch, read_branch


@dataclass
class Gate:
    name: str
    ok: bool
    detail: str
    data: dict = field(default_factory=dict)


def _load_behaviors(cfg: TaskConfig) -> dict:
    path = cfg.task_dir / "behaviors.yaml"
    if not path.exists():
        raise RuntimeError(f"{cfg.task_id}: missing {path}")
    return yaml.safe_load(path.read_text())


def check_behaviors_current(cfg: TaskConfig, names: list[str]) -> None:
    """`behaviors.yaml` describes the shipped tests and every family cites evidence.

    A staleness check, not a gate: `derive_behaviors` builds this file from `tests.json`, so it
    can only break on a resume that changed one without the other.
    """
    behaviors = _load_behaviors(cfg)["behaviors"]
    mapped: Counter[str] = Counter(t for b in behaviors for t in b["tests"])
    stale = {
        "tests in no behavior": sorted(set(names) - set(mapped)),
        "tests in two behaviors": sorted(t for t, n in mapped.items() if n > 1),
        "behaviors naming tests that no longer exist": sorted(set(mapped) - set(names)),
        "behaviors citing no evidence": [b["id"] for b in behaviors if not str(b.get("evidence") or "").strip()],
    }
    if broken := {k: v for k, v in stale.items() if v}:
        raise RuntimeError(
            f"{cfg.task_id}: behaviors.yaml no longer matches tests.json — {broken}; re-run `--start-at behaviors`"
        )


def gate_assertion_quality(cfg: TaskConfig, active: list[str] | None = None) -> Gate:
    """Lint the tests that actually get scored; a retired one can fail no solver."""
    live = set(active) if active is not None else None
    findings, n_tests = [], 0
    for path in sorted(cfg.test_src.rglob("test_*.py")):
        source = path.read_text()
        # Qualified as `tests.json` names them: one function name can occur in two modules.
        qualify = f"eval.tests.{path.stem}.".__add__
        for finding in lint_source(source):
            # `<module>` is the sentinel for a file-level finding, so it is never in `live`.
            named = finding.test == "<module>" or live is None or qualify(finding.test) in live
            if named and finding.rule not in ADVISORY:
                findings.append(finding)
        n_tests += sum(
            1
            for line in source.splitlines()
            if line.lstrip().startswith("def test_")
            and (live is None or qualify(line.lstrip()[4:].split("(")[0]) in live)
        )
    detail = "; ".join(str(f) for f in findings) if findings else f"{n_tests} tests reviewed, no findings"
    return Gate("assertion quality", not findings, detail, {"findings": [str(f) for f in findings]})


# `prompts/repo-analysis.md` sets 60/25/15 as a split of *behaviors*; reused here as the test split
# a suite of those behaviors should have. 0.10 is the smallest gap between two targets, so a tier
# outside it is off by more than the distance between importance levels. BAND = one doubling.
TIER_TARGET, TIER_TOLERANCE, BAND = {"core": 0.60, "variant": 0.25, "cli": 0.15}, 0.10, 2.0


def balance_findings(families: list[dict], counts: dict[str, int]) -> tuple[list[str], dict[str, float]]:
    """Families under half the test share their importance implies, and the three tier shares."""
    total = sum(counts.values()) or 1
    # Weighted per family across all tiers, so a family's quota tracks its importance.
    weight = sum(TIER_TARGET.get(f["importance"], 0.0) for f in families) or 1.0
    quota = {f["id"]: TIER_TARGET.get(f["importance"], 0.0) * total / weight for f in families}
    # Starvation only (over-quota is a tier-share question), and only once the tier targets a whole test.
    starved = [f"{i}: {counts[i]} tests, tier target ~{q:.0f}" for i, q in quota.items() if counts[i] * BAND < q >= 1]
    return starved, {t: sum(counts[f["id"]] for f in families if f["importance"] == t) / total for t in TIER_TARGET}


def gate_coverage_balance(cfg: TaskConfig) -> Gate:
    """Advisory: tests per behavior against the importance the analysis gave it. A skew is a design
    miss, not an invalid task, so this reports and never blocks."""
    fams = _load_behaviors(cfg)["behaviors"]
    starved, shares = balance_findings(fams, {f["id"]: len(f["tests"]) for f in fams})
    skew = [f"{t} {shares[t]:.0%} vs {v:.0%}" for t, v in TIER_TARGET.items() if abs(shares[t] - v) > TIER_TOLERANCE]
    return Gate(
        "coverage balance (advisory)",
        True,
        f"{'/'.join(f'{shares[t]:.0%}' for t in TIER_TARGET)} core/variant/cli vs 60/25/15; "
        + (f"skewed: {', '.join(skew)}; " if skew else "tiers in tolerance; ")
        + f"{len(starved)}/{len(fams)} families under half their share",
        {"tier_shares": {t: round(shares[t], 3) for t in TIER_TARGET}, "skewed_tiers": skew, "starved": starved},
    )


def gate_leakage(cfg: TaskConfig) -> Gate:
    """The recorded scan describes the image that exists now, and the gold hash is registered.

    The harness resolves the image by tag and every rebuild reuses the tag, so the recorded
    verdict is only trustworthy while the scanned image id still matches the live one.
    """
    scan_path = cfg.qc_dir / "cleanroom-scan.json"
    if not scan_path.exists():
        return Gate("cleanroom leakage", False, "run `taskgen create --start-at cleanroom` first", {})
    scan = json.loads(scan_path.read_text())
    task = yaml.safe_load((cfg.task_dir / "task.yaml").read_text())
    registered = gold_manifest(cfg)["executable_sha256"] in (task.get("eval_clean_hashes") or [])
    failed = [c["name"] for c in scan["checks"] if not c["ok"]]
    # A check the scan never ran is not a check that passed; older scans predate later checks.
    from taskgen.cleanroom import expected_checks

    missing = sorted(expected_checks(cfg) - {c["name"] for c in scan["checks"]})
    scanned, live = scan.get("image_id"), docker_run.image_digest_or_none(cfg.image_ref)
    if not scanned:
        current = "scan predates image-id recording — re-run `--start-at cleanroom`"
    elif scanned != live:
        current = f"scan describes image {scanned[7:19]}, {cfg.image_ref} is now {(live or 'absent')[7:19]}"
    else:
        current = ""
    return Gate(
        "cleanroom leakage",
        scan["passed"] and registered and not current and not missing,
        f"{len(scan['checks']) - len(failed)}/{len(expected_checks(cfg) | {c['name'] for c in scan['checks']})} "
        f"image checks pass, "
        f"gold hash {'registered' if registered else 'MISSING'} in eval_clean_hashes"
        + (f"; {current}" if current else "; scan matches the live image")
        + (f"; NEVER RUN: {', '.join(missing)} — re-run `--start-at cleanroom` (free)" if missing else ""),
        {"failed_checks": failed, "missing_checks": missing, "stale_scan": current},
    )


def _drifted(cfg: TaskConfig, staged_root: Path) -> str:
    """Which files differ between the freshly staged tree and the archive that shipped."""
    shipped = sorted(cfg.blob_dir.glob("tests/*.tar.gz"))
    if not shipped:
        return "no packaged archive on disk"
    with tarfile.open(shipped[0]) as tar, tempfile.TemporaryDirectory() as old:
        tar.extractall(old, filter="data")
        now = {p.relative_to(staged_root) for p in (staged_root / "eval").rglob("*") if p.is_file()}
        was = {p.relative_to(old) for p in Path(old).rglob("*") if p.is_file()}
        differ = [f"{p} (removed since packaging)" for p in sorted(was - now)]
        differ += [f"{p} (added since packaging)" for p in sorted(now - was)]
        differ += [str(p) for p in sorted(now & was) if (Path(old) / p).read_bytes() != (staged_root / p).read_bytes()]
    return ", ".join(differ)


def run_qc(cfg: TaskConfig) -> dict:
    out_dir = cfg.qc_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    bid, record = read_branch(cfg)
    print("  repacking the test branch to compare it with the archive that shipped…", flush=True)
    # Packed in a temp dir: never write to the blob being checked.
    with tempfile.TemporaryDirectory() as tmp:
        packed_bid, digest = probe_branch(cfg, Path(tmp) / "first")
        if packed_bid != bid:
            # The id covers the shared runner too, so name the differing files.
            raise RuntimeError(
                f"{cfg.task_id}: test sources hash to branch {packed_bid} but tests.json names {bid}; "
                f"differing files vs the packaged archive: {_drifted(cfg, Path(tmp) / 'first') or 'none'} "
                "— re-run `--start-at package` to repackage against the current pipeline"
            )
        if digest != probe_branch(cfg, Path(tmp) / "second")[1]:
            raise RuntimeError(f"{cfg.task_id}: branch archive is not byte-reproducible")
    # The probe proves the sources repack to `bid`; this proves the shipped archive is that pack.
    shipped = cfg.blob_dir / "tests" / f"{bid}.tar.gz"
    if not shipped.exists():
        raise RuntimeError(f"{cfg.task_id}: no packaged archive at {shipped} — re-run `--start-at package`")
    if (on_disk := sha256_file(shipped)) != digest:
        raise RuntimeError(f"{cfg.task_id}: {shipped.name} is {on_disk[:12]}, the sources pack to {digest[:12]}")
    check_behaviors_current(cfg, record["tests"])

    gates = [
        gate_assertion_quality(cfg, record["tests"]),
        gate_coverage_balance(cfg),
        gate_leakage(cfg),
    ]
    report = {
        "task_id": cfg.task_id,
        "branch": bid,
        "n_tests": len(record["tests"]),
        "n_retired": len(record["ignored_tests"]),
        "passed": all(g.ok for g in gates),
        "gates": [{"name": g.name, "ok": g.ok, "detail": g.detail, **g.data} for g in gates],
    }
    (cfg.qc_dir / "qc.json").write_text(json.dumps(report, indent=2))
    return report
