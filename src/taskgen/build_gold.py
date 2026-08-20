import json
import shutil

from taskgen import docker_run
from taskgen.archive import sha256_file
from taskgen.config import TaskConfig


def build_gold(cfg: TaskConfig) -> dict:
    """Build the upstream binary in the source-bearing `gold` stage and extract
    /out (executable, allowlisted docs)."""
    src = cfg.checkout
    if not (src / ".git").exists():
        raise RuntimeError(f"{cfg.task_id}: run `taskgen create --start-at acquire` first, {src} is not a checkout")
    tag = f"taskgen-gold/{cfg.task_id}:latest"
    docker_run.build_image(src, cfg.cleanroom_dir / "Dockerfile", tag, platform=cfg.platform, target="gold", label="reference-binary")

    out = cfg.gold_dir
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    docker_run.copy_from_image(tag, "/out/.", out, platform=cfg.platform)

    executable = out / "executable"
    if not executable.exists():
        raise RuntimeError(f"{cfg.task_id}: gold stage produced no /out/executable")
    manifest = {
        "task_id": cfg.task_id,
        "commit": cfg.commit,
        "platform": cfg.platform,
        "builder_output": cfg.builder_output,
        "executable_sha256": sha256_file(executable),
        "executable_bytes": executable.stat().st_size,
        "docs": sorted(p.name for p in (out / "docs").iterdir()),
        "builder_image_id": docker_run.image_digest(tag),
    }
    (out / "gold.json").write_text(json.dumps(manifest, indent=2))
    # ~2 GB of scrap: everything downstream reads the extracted /out, never the image again.
    docker_run.remove_image(tag)
    return manifest


def gold_manifest(cfg: TaskConfig) -> dict:
    path = cfg.gold_dir / "gold.json"
    if not path.exists():
        raise RuntimeError(f"{cfg.task_id}: run `taskgen create --start-at cleanroom` first ({path} missing)")
    return json.loads(path.read_text())
