"""Tests for error when fewer than two database arguments provided."""
import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_no_arguments():
    """Exit with code 1 and error message when no arguments provided."""
    result = subprocess.run(
        [EXE],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    assert "/workspace/executable: two database arguments required" in result.stderr
    assert '"/workspace/executable --help" for more help' in result.stderr


def test_one_argument():
    """Exit with code 1 and error message when only one database argument provided."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    
    try:
        result = subprocess.run(
            [EXE, db_path],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "/workspace/executable: two database arguments required" in result.stderr
        assert '"/workspace/executable --help" for more help' in result.stderr
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_missing_args_with_options():
    """Exit with code 1 when options provided but fewer than two database arguments."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    
    try:
        result = subprocess.run(
            [EXE, "--summary", db_path],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "/workspace/executable: two database arguments required" in result.stderr
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)
