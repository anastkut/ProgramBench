import gzip
import hashlib
import io
import tarfile
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _entries(src_dir: Path) -> list[Path]:
    return sorted(p for p in src_dir.rglob("*") if p.name != ".DS_Store")


def branch_id(src_dir: Path) -> str:
    """First 12 hex chars of the sha256 of the sorted (relpath, content-sha256) manifest."""
    h = hashlib.sha256()
    for p in _entries(src_dir):
        if p.is_file():
            h.update(f"{p.relative_to(src_dir).as_posix()}\0{sha256_file(p)}\n".encode())
    return h.hexdigest()[:12]


def deterministic_targz(src_dir: Path, out: Path) -> str:
    """Pack src_dir contents into a byte-reproducible tar.gz (sorted entries, zeroed
    mtime/uid/gid, normalized modes, gzip without timestamp). Returns the archive sha256."""
    out.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for p in _entries(src_dir):
            info = tar.gettarinfo(p, arcname=p.relative_to(src_dir).as_posix())
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            if p.is_file():
                info.mode = 0o755 if p.stat().st_mode & 0o100 else 0o644
                with p.open("rb") as f:
                    tar.addfile(info, f)
            else:
                if p.is_dir():
                    info.mode = 0o755
                tar.addfile(info)
    # filename="" keeps the output path out of the gzip header, so the archive bytes
    # depend only on the packed tree.
    with out.open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue())
    return sha256_file(out)
