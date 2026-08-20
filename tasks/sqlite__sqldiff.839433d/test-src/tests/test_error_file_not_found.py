"""Tests for error when database file does not exist."""
import os
import subprocess
import tempfile
import sqlite3

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_first_database_not_found():
    """Exit with code 1 and error message when first database file does not exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent = os.path.join(tmpdir, "nonexistent.db")
        existing = os.path.join(tmpdir, "existing.db")
        
        # Create the second database
        conn = sqlite3.connect(existing)
        conn.execute("CREATE TABLE t1(a)")
        conn.close()
        
        result = subprocess.run(
            [EXE, nonexistent, existing],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert f'cannot open database file "{nonexistent}"' in result.stderr
        assert '"/workspace/executable --help" for more help' in result.stderr


def test_second_database_not_found():
    """Exit with code 1 and error message when second database file does not exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        existing = os.path.join(tmpdir, "existing.db")
        nonexistent = os.path.join(tmpdir, "nonexistent.db")
        
        # Create the first database
        conn = sqlite3.connect(existing)
        conn.execute("CREATE TABLE t1(a)")
        conn.close()
        
        result = subprocess.run(
            [EXE, existing, nonexistent],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert f'cannot open database file "{nonexistent}"' in result.stderr
        assert '"/workspace/executable --help" for more help' in result.stderr


def test_both_databases_not_found():
    """Exit with code 1 when both database files do not exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent1 = os.path.join(tmpdir, "nonexistent1.db")
        nonexistent2 = os.path.join(tmpdir, "nonexistent2.db")
        
        result = subprocess.run(
            [EXE, nonexistent1, nonexistent2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # Should report the first database as the error
        assert f'cannot open database file "{nonexistent1}"' in result.stderr


def test_error_message_includes_filename():
    """Error message includes the specific filename that was not found."""
    with tempfile.TemporaryDirectory() as tmpdir:
        existing = os.path.join(tmpdir, "existing.db")
        missing = os.path.join(tmpdir, "very_specific_filename_12345.db")
        
        # Create the first database
        conn = sqlite3.connect(existing)
        conn.execute("CREATE TABLE t1(a)")
        conn.close()
        
        result = subprocess.run(
            [EXE, existing, missing],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # The error should include the specific missing filename
        assert "very_specific_filename_12345.db" in result.stderr
