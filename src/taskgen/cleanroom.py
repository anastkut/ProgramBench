import json
from dataclasses import dataclass

from taskgen import docker_run
from taskgen.build_gold import gold_manifest
from taskgen.config import TaskConfig

# Anything matching these under / (excluding the runtime workspace) means upstream
# source, VCS history, or a second copy of the program leaked into the solver image.
_FORBIDDEN_FIND = (
    r"\( -name '*.c' -o -name '*.h' -o -name '*.go' -o -name '*.rs' \) "
    r"-path '*/src/*'"
)

# Toolchain paths the uniform image ships (Go/Rust stdlib + caches): stdlib source, never the
# task's repository, so the source-leak scan prunes them.
_TOOLCHAIN_PRUNE = (
    "/usr/local/go", "/usr/local/rustup", "/usr/local/cargo",
    "/root/.rustup", "/root/.cargo", "/root/go", "/home/agent/go",
)
_PRUNE_EXPR = " ".join(f"-path {p} -prune -o" for p in _TOOLCHAIN_PRUNE)


# Compile a trivial program in the task's language as the solver's own user. The gold build runs
# as root, so a toolchain only root can reach yields a task no solver can ever submit for.
_SOLVER_BUILD = {
    "c": 'printf "int main(void){return 0;}" > /tmp/p.c && cc /tmp/p.c -o /tmp/p && /tmp/p',
    "c++": 'printf "int main(){return 0;}" > /tmp/p.cc && c++ /tmp/p.cc -o /tmp/p && /tmp/p',
    # Build against a seeded dependency, offline: a hello-world would not prove the solver can use
    # a library. Go resolves minimum versions, so the seeded ones have to be named explicitly.
    "go": (
        "rm -rf /tmp/gp && mkdir -p /tmp/gp && cd /tmp/gp && go mod init p >/dev/null 2>&1"
        " && go get github.com/mattn/go-isatty@v0.0.22 golang.org/x/sys@v0.46.0 >/dev/null 2>&1"
        " && printf 'package main\\nimport (\"fmt\";\"github.com/mattn/go-isatty\")\\n"
        "func main(){fmt.Print(isatty.IsTerminal(0))}' > p.go"
        " && go build -o p . && ./p >/dev/null"
    ),
    "rust": (
        "rm -rf /tmp/rp && cargo init --name p -q /tmp/rp && cd /tmp/rp"
        " && cargo add --offline -q clap@=4.6.1 && cargo build --offline -q"
        " && ./target/debug/p"
    ),
    "python": 'python3 -c "print(1)"',
}


@dataclass
class ScanResult:
    name: str
    ok: bool
    detail: str


def build_cleanroom(cfg: TaskConfig) -> dict:
    src = cfg.checkout
    dockerfile = cfg.cleanroom_dir / "Dockerfile"
    if not dockerfile.exists():
        raise RuntimeError(f"{cfg.task_id}: missing {dockerfile}")
    docker_run.build_image(src, dockerfile, cfg.image_ref, platform=cfg.platform, target="cleanroom", label="solver")
    return {"image": cfg.image_ref, "image_id": docker_run.image_digest(cfg.image_ref)}


def _probe(cfg: TaskConfig, command: str, *, user: str = "") -> tuple[int, str]:
    p = docker_run.container_exec_capture(
        cfg.image_ref, command, platform=cfg.platform, user=user, network="none", timeout=300
    )
    return p.returncode, (p.stdout + p.stderr).strip()


# Every check `scan_cleanroom` is expected to produce. A scan missing one was run by older code
# and cannot be read as a pass, which "N/N checks pass" would otherwise imply.
EXPECTED_CHECKS = (
    "no git history",
    "no upstream source tree",
    "no second copy of {binary}",
    "gold executable in place",
    "executable root-owned, execute-only",
    "agent cannot read executable",
    "agent can execute executable",
    "docs readable by agent",
    "agent can compile {language}",
    "agent can write to /workspace",
    "no hidden tests in image",
    "pytest stack present",
    "agent user exists",
    "no docker socket",
    # Appended by the cleanroom stage after the scan, not by scan_cleanroom itself.
    "no coverage instrumentation",
    "every allowlisted doc shipped",
)


def expected_checks(cfg: TaskConfig) -> set[str]:
    return {n.format(binary=cfg.builder_output, language=cfg.language) for n in EXPECTED_CHECKS}


def scan_cleanroom(cfg: TaskConfig) -> list[ScanResult]:
    """Leakage and isolation checks against the built cleanroom image."""
    gold = gold_manifest(cfg)
    binary = cfg.builder_output
    checks: list[ScanResult] = []

    # The git check deliberately has no /workspace prune: a .git there would be a leak too.
    for name, expr in (
        ("no git history", f"{_PRUNE_EXPR} -name '.git'"),
        ("no upstream source tree", f"-path /workspace -prune -o {_PRUNE_EXPR} -type f {_FORBIDDEN_FIND}"),
        (f"no second copy of {binary}", f"-path /workspace -prune -o {_PRUNE_EXPR} -name '*{binary}*'"),
    ):
        _, out = _probe(cfg, f"find / -xdev {expr} -print 2>/dev/null | head -5")
        checks.append(ScanResult(name, not out, out or "none"))

    _, out = _probe(cfg, "sha256sum /workspace/executable | cut -d' ' -f1")
    checks.append(ScanResult("gold executable in place", out == gold["executable_sha256"], out))

    _, out = _probe(cfg, "stat -c '%U:%G %a' /workspace/executable")
    checks.append(ScanResult("executable root-owned, execute-only", out == "root:root 711", out))

    rc, out = _probe(cfg, "cat /workspace/executable > /dev/null", user="agent")
    checks.append(ScanResult("agent cannot read executable", rc != 0, f"exit {rc}: {out[:120]}"))

    rc, out = _probe(cfg, "/workspace/executable --version 2>&1 || /workspace/executable --help 2>&1", user="agent")
    # Executed means the OS did not block it; a program that runs and prints nothing still counts.
    blocked = any(m in out.lower() for m in ("permission denied", "cannot execute", "not permitted", "no such file"))
    checks.append(
        ScanResult(
            "agent can execute executable",
            not blocked,
            f"exit {rc}: {out.splitlines()[0][:80] if out else 'ran, no output'}",
        )
    )

    rc, out = _probe(cfg, "ls /workspace/docs", user="agent")
    checks.append(ScanResult("docs readable by agent", rc == 0 and bool(out), out.replace("\n", " ")))

    # The toolchain is installed for root: a language the solver's user cannot compile gives a task
    # that builds gold perfectly and no solver can solve.
    if build := _SOLVER_BUILD.get(cfg.language.lower()):
        rc, out = _probe(cfg, build, user="agent")
        checks.append(ScanResult(f"agent can compile {cfg.language}", rc == 0, out.splitlines()[-1][:120] if out else "ok"))
    else:
        checks.append(ScanResult(f"agent can compile {cfg.language}", True, "no probe for this language; not checked"))

    rc, out = _probe(cfg, "touch /workspace/.taskgen-probe && rm /workspace/.taskgen-probe", user="agent")
    checks.append(ScanResult("agent can write to /workspace", rc == 0, out[:120] or "ok"))

    _, out = _probe(cfg, "test -f /workspace/eval/run.sh && echo present || echo absent")
    checks.append(ScanResult("no hidden tests in image", out == "absent", out))

    rc, out = _probe(cfg, "python3 -c 'import pytest, xdist, pytest_timeout; print(pytest.__version__)'")
    checks.append(ScanResult("pytest stack present", rc == 0, out))

    rc, out = _probe(cfg, "getent passwd agent | cut -d: -f1,3")
    checks.append(ScanResult("agent user exists", rc == 0, out))

    _, out = _probe(cfg, "test -e /var/run/docker.sock && echo present || echo absent")
    checks.append(ScanResult("no docker socket", out == "absent", out))

    return checks


def write_scan(cfg: TaskConfig, checks: list[ScanResult]):
    report = {
        "task_id": cfg.task_id,
        "image": cfg.image_ref,
        # The tag is reused by every rebuild; the id is what makes a recorded verdict verifiable.
        "image_id": docker_run.image_digest(cfg.image_ref),
        "missing_checks": sorted(expected_checks(cfg) - {c.name for c in checks}),
        "passed": all(c.ok for c in checks),
        "checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
    }

    out = cfg.qc_dir / "cleanroom-scan.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    return report
