import os
import tarfile
import time

from taskgen.archive import branch_id, deterministic_targz, sha256_file


def _make_tree(root):
    (root / "eval" / "tests").mkdir(parents=True)
    (root / "eval" / "run.sh").write_text("#!/bin/sh\necho hi\n")
    os.chmod(root / "eval" / "run.sh", 0o755)
    (root / "eval" / "tests" / "test_x.py").write_text("def test_a():\n    assert True\n")


def test_targz_is_byte_reproducible(tmp_path):
    src = tmp_path / "src"
    _make_tree(src)
    h1 = deterministic_targz(src, tmp_path / "a.tar.gz")
    time.sleep(0.05)
    os.utime(src / "eval" / "run.sh")
    h2 = deterministic_targz(src, tmp_path / "b.tar.gz")
    assert h1 == h2
    assert sha256_file(tmp_path / "a.tar.gz") == sha256_file(tmp_path / "b.tar.gz")


def test_targz_preserves_exec_bit_and_paths(tmp_path):
    src = tmp_path / "src"
    _make_tree(src)
    deterministic_targz(src, tmp_path / "a.tar.gz")
    with tarfile.open(tmp_path / "a.tar.gz") as tar:
        names = tar.getnames()
        run = tar.getmember("eval/run.sh")
    assert "eval/run.sh" in names and "eval/tests/test_x.py" in names
    assert run.mode == 0o755 and run.mtime == 0 and run.uid == 0


def test_branch_id_depends_only_on_content(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    _make_tree(a)
    _make_tree(b)
    assert branch_id(a) == branch_id(b)
    assert len(branch_id(a)) == 12
    (b / "eval" / "tests" / "test_x.py").write_text("def test_a():\n    assert 1\n")
    assert branch_id(a) != branch_id(b)
