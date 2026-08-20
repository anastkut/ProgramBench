import subprocess
import time
from pathlib import Path


def run(args: list[str], *, timeout: int = 600, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:3])}... failed (exit {p.returncode}): {p.stderr.strip()[-2000:]}")
    return p


def build_image(
    context: Path, dockerfile: Path, tag: str, *, platform: str, target: str = "", label: str = "", timeout: int = 5400
) -> None:
    args = ["buildx", "build", "--load", "--platform", platform, "-f", str(dockerfile), "-t", tag]
    if target:
        args += ["--target", target]
    # Announced because buildx output is captured: a multi-GB build is otherwise silent for minutes.
    what = label or tag
    print(f"  building the {what} image (several minutes, no output until it finishes)…", flush=True)
    t0 = time.time()
    run([*args, str(context)], timeout=timeout)
    print(f"  built the {what} image in {time.time() - t0:.0f}s", flush=True)


def image_digest(tag: str) -> str:
    return run(["image", "inspect", "--format", "{{.Id}}", tag]).stdout.strip()


def image_digest_or_none(tag: str) -> str | None:
    """The image's id, or None when no image carries that tag."""
    return run(["image", "inspect", "--format", "{{.Id}}", tag], check=False).stdout.strip() or None


def remove_image(tag: str) -> bool:
    """Delete an image, forcibly — this also untags one a stopped container still references.
    Returns False rather than raising when there is nothing to remove."""
    return run(["rmi", "-f", tag], check=False, timeout=120).returncode == 0


def remove_containers(*, name_prefix: str = "", ancestor: str = "", image_prefix: str = "") -> int:
    """Force-remove containers, running or stopped.

    Pass `image_prefix` to scope a sweep to one image family; the default matches everything the
    other filters returned. `name_prefix` is docker's substring match, not a true prefix."""
    # No -q: it silently overrides --format, and the image field is what scopes the sweep.
    args = ["ps", "-a", "--no-trunc", "--format", "{{.ID}} {{.Image}}"]
    if name_prefix:
        args += ["--filter", f"name={name_prefix}"]
    if ancestor:
        args += ["--filter", f"ancestor={ancestor}"]
    removed = 0
    for line in run(args, check=False).stdout.splitlines():
        cid, _, image = line.partition(" ")
        if cid and image.startswith(image_prefix):
            run(["rm", "-f", cid], check=False, timeout=120)
            removed += 1
    return removed


def container_exec_capture(
    image: str,
    command: str,
    *,
    platform: str,
    user: str = "",
    network: str = "none",
    timeout: int = 600,
) -> subprocess.CompletedProcess:
    """Run one command in a throwaway container and capture output."""
    args = ["run", "--rm", "--platform", platform, "-w", "/workspace"]
    if user:
        args += ["--user", user]
    if network:
        args += ["--network", network]
    args += [image, "bash", "-lc", command]
    return run(args, timeout=timeout, check=False)


def copy_into(container_id: str, src: Path, dest: str, *, timeout: int = 1800) -> None:
    """Copy a host path into a running container. A directory is copied as its *contents*
    (``src/. -> dest``), so the destination holds the tree rather than a nested copy."""
    parent = dest if src.is_dir() else str(Path(dest).parent)
    run(["exec", container_id, "mkdir", "-p", parent], timeout=60)
    run(["cp", f"{src}/." if src.is_dir() else str(src), f"{container_id}:{dest}"], timeout=timeout)


def copy_from_image(image: str, src: str, dest: Path, *, platform: str) -> None:
    """Copy a file out of an image via a temporary container."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    cid = run(["create", "--platform", platform, image]).stdout.strip()
    try:
        run(["cp", f"{cid}:{src}", str(dest)])
    finally:
        run(["rm", "-f", cid], check=False)


def exec_with_inputs(
    image: str,
    command: str,
    *,
    platform: str,
    inputs: list[tuple[Path, str]],
    timeout: int = 1800,
) -> subprocess.CompletedProcess:
    """Boot a fresh container, copy inputs in, run one command, tear the container down.

    Each input is (host path, container destination). A host directory is copied as its
    contents (``src/. → dest``). Used to re-validate an agent's build recipe against a
    clean source tree, isolated from the container the agent mutated.
    """
    cid = run(
        ["run", "-d", "--platform", platform, "--network", "bridge", image, "sleep", f"{timeout + 300}s"]
    ).stdout.strip()
    try:
        for host, dest in inputs:
            copy_into(cid, host, dest, timeout=timeout)
        return run(["exec", cid, "bash", "-lc", command], timeout=timeout, check=False)
    finally:
        run(["rm", "-f", cid], check=False, timeout=120)
