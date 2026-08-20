import re
from dataclasses import dataclass
from pathlib import Path

import yaml


def _project_root() -> Path:
    """Workspace root of the checkout the command is run from.

    Resolved from the working directory rather than ``__file__``, which points into
    ``site-packages`` after a non-editable install.
    """
    for candidate in (Path.cwd().resolve(), *Path.cwd().resolve().parents):
        if (candidate / "pyproject.toml").is_file() and (candidate / "tasks").is_dir():
            return candidate
    return Path.cwd().resolve()


REPO_ROOT = _project_root()
TASKS_DIR = REPO_ROOT / "tasks"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
PROMPTS_DIR = REPO_ROOT / "prompts"
CLEANROOM_TAG = "task_cleanroom_v6"
# CPUs given to an evaluation container. Rollout containers use the task's runtime.cpus;
# both override the harness's own DOCKER_CPUS default, which is never used here.
EVAL_DOCKER_CPUS = 4

PINS = {
    "mini_swe_agent_commit": "a83fcae82d2a08f0ee0c688f9d137b3566c097f8",
    "programbench_commit": "963063c9271cc40fa179977356782ea4582e0b0c",
}


# The paper builds every task with mini-SWE-agent driving Claude Sonnet 4.5 (§3), so a config
# generated here matches it by default; override per task with `authoring.model`.
DEFAULT_MODEL = "anthropic/claude-sonnet-4-5-20250929"
# The model tasks are scored against, so it is the one the memorization gate has to ask.
DEFAULT_SOLVER_MODEL = "gemini/gemini-3.5-flash"


@dataclass(frozen=True)
class AuthoringConfig:
    """Model + budget for the agent-driven construction stages (`taskgen create`)."""

    model: str
    cost_limit_per_stage: float
    max_test_iterations: int
    coverage_target: float
    # Behavior families handed to one test-creator agent. Smaller shards run concurrently and
    # keep each agent's context short; the cost limit above applies to each shard.
    families_per_shard: int


@dataclass(frozen=True)
class TaskConfig:
    path: Path
    root: Path
    task_id: str
    repository: str
    commit: str
    language: str
    platform: str
    difficulty: str
    builder_output: str
    test_repeats: int
    authoring: AuthoringConfig

    @property
    def task_dir(self) -> Path:
        return self.root / "tasks" / self.task_id

    @property
    def test_src(self) -> Path:
        return self.task_dir / "test-src"

    @property
    def cleanroom_dir(self) -> Path:
        return self.task_dir / "cleanroom"

    @property
    def blob_dir(self) -> Path:
        return self.root / "artifacts" / "blobs" / self.task_id

    @property
    def repo_dir(self) -> Path:
        return self.root / "artifacts" / "repos" / self.task_id

    @property
    def checkout(self) -> Path:
        """The cloned repository; named `checkout` because most repos have their own `src/`."""
        return self.repo_dir / "checkout"

    @property
    def gold_dir(self) -> Path:
        return self.root / "artifacts" / "gold" / self.task_id

    @property
    def qc_dir(self) -> Path:
        return self.root / "artifacts" / "qc" / self.task_id

    @property
    def image_name(self) -> str:
        from programbench.constants import image_name_from_instance_id

        return image_name_from_instance_id(self.task_id)

    @property
    def image_ref(self) -> str:
        return f"{self.image_name}:{CLEANROOM_TAG}"


def load_config(path: Path, root: Path = REPO_ROOT) -> TaskConfig:
    raw = yaml.safe_load(path.read_text())
    required = ("task_id", "repository", "commit", "language", "platform", "difficulty", "gold", "tests")
    missing = [k for k in required if k not in raw]
    if missing:
        raise ValueError(f"{path}: missing required fields: {missing}")
    commit = raw["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"{path}: commit must be a full 40-char sha, got {commit!r}")
    task_id = raw["task_id"]
    if not task_id.endswith(f".{commit[:7]}"):
        raise ValueError(f"{path}: task_id {task_id!r} must end with .{commit[:7]} (first 7 chars of commit)")
    return TaskConfig(
        path=path,
        root=root,
        task_id=task_id,
        repository=raw["repository"],
        commit=commit,
        language=raw["language"],
        platform=raw["platform"],
        difficulty=raw["difficulty"],
        builder_output=raw["gold"]["builder_output"],
        test_repeats=int(raw["tests"]["repeats"]),
        authoring=_authoring_config(raw.get("authoring") or {}),
    )


def _authoring_config(raw: dict) -> AuthoringConfig:
    return AuthoringConfig(
        model=raw.get("model", DEFAULT_MODEL),
        cost_limit_per_stage=float(raw.get("cost_limit_per_stage", 5.0)),
        max_test_iterations=int(raw.get("max_test_iterations", 6)),
        coverage_target=float(raw.get("coverage_target", 0.8)),
        families_per_shard=int(raw.get("families_per_shard", 6)),
    )


def resolve_commit(repo_url: str, ref: str) -> str:
    """Full 40-char commit sha for a ref (sha/branch/tag), dereferencing annotated tags."""
    import subprocess

    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return ref
    out = subprocess.run(
        ["git", "ls-remote", repo_url, ref, f"{ref}^{{}}", f"refs/tags/{ref}", f"refs/tags/{ref}^{{}}"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if out.returncode != 0:
        raise RuntimeError(f"git ls-remote {repo_url} {ref} failed: {out.stderr.strip()}")
    lines = [line.split("\t")[0] for line in out.stdout.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError(f"{repo_url}: ref {ref!r} did not resolve to any commit")
    # Prefer a dereferenced (^{}) line if present — that is the commit an annotated tag points to.
    deref = [line.split("\t")[0] for line in out.stdout.splitlines() if line.endswith("^{}")]
    return (deref or lines)[0]


def _slug(repo: str, binary: str = "") -> str:
    owner, name = repo.split("/")[-2:]
    return f"{owner}__{binary or name}"


def generate_config(repo_url: str, *, ref: str = "HEAD", binary: str = "") -> Path:
    """Write configs/<owner>-<binary>.yaml from a repo URL, with the ref resolved to a commit.

    Named after the task slug, not the repo: one repo can yield several tasks.
    """
    repo = re.sub(r"^(https?://)?github\.com/|\.git$", "", repo_url.strip()).strip("/")
    if repo.count("/") != 1:
        raise ValueError(f"expected a github.com/owner/repo URL, got {repo_url!r}")
    commit = resolve_commit(repo_url, ref)
    slug = _slug(repo, binary)
    config = {
        "task_id": f"{slug}.{commit[:7]}",
        "repository": repo,
        # `language` is overwritten from the acquired source by `create._refine_config`.
        "language": "unknown",
        "difficulty": "medium",
        "commit": commit,
        "platform": "linux/amd64",
        "gold": {"builder_output": binary or repo.split("/")[-1]},
        "tests": {"repeats": 3},
        "authoring": {
            "model": DEFAULT_MODEL,
            "cost_limit_per_stage": 5.0,
            "max_test_iterations": 6,
            "coverage_target": 0.8,
            "families_per_shard": 6,
        },
    }
    path = REPO_ROOT / "configs" / f"{slug.replace('__', '-')}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    # The filename carries no commit, so overwriting a config would orphan the tasks/, artifacts/
    # and images of the task it named. Re-pinning has to be an explicit choice.
    if path.exists() and (existing := yaml.safe_load(path.read_text()) or {}).get("task_id") != config["task_id"]:
        raise ValueError(
            f"{path} already describes {existing.get('task_id')}; this run would build "
            f"{config['task_id']}. Move or delete that config first."
        )
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    return path
