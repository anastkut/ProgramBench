import json
import subprocess
from pathlib import Path

from taskgen.config import TaskConfig


def _git(cwd: Path, *args: str, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)


def _git_ok(cwd: Path, *args: str, timeout: int = 1800) -> str:
    p = _git(cwd, *args, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])} failed in {cwd}: {p.stderr.strip()[-1000:]}")
    return p.stdout.strip()


def _head(src: Path) -> str:
    return _git(src, "rev-parse", "HEAD", timeout=60).stdout.strip()


def acquire(cfg: TaskConfig) -> dict:
    """Fetch exactly the pinned commit into artifacts/repos/<task_id>/checkout. Idempotent."""
    src = cfg.checkout
    url = f"https://github.com/{cfg.repository}.git"
    print(f"  fetching {cfg.repository} at {cfg.commit[:7]}…", flush=True)
    if not (src / ".git").exists():
        src.mkdir(parents=True, exist_ok=True)
        _git_ok(src, "init", "-q")
        _git_ok(src, "remote", "add", "origin", url)
    if _head(src) != cfg.commit:
        _git_ok(src, "fetch", "--depth", "1", "origin", cfg.commit)
        _git_ok(src, "checkout", "-q", "--force", "FETCH_HEAD")
    head = _head(src)
    if head != cfg.commit:
        raise RuntimeError(f"{cfg.task_id}: checked out {head}, expected pinned {cfg.commit}")
    # The gold build uses this tree as its Docker context; .git must not reach the builder.
    (src / ".dockerignore").write_text(".git\n")
    manifest = {"task_id": cfg.task_id, "repository": cfg.repository, "url": url, "commit": head, "checkout": str(src)}
    (cfg.repo_dir / "acquire.json").write_text(json.dumps(manifest, indent=2))
    return manifest
