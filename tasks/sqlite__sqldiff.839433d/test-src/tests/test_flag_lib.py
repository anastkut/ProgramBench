"""Tests for -L/--lib flag to load SQLite extension libraries."""
import os
import subprocess
import tempfile
import sqlite3

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_lib_flag_long_form_nonexistent():
    """The --lib flag with nonexistent library produces error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib = os.path.join(tmpdir, "nonexistent")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--lib", lib, db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert f"error loading {lib}" in result.stderr
        assert '"/workspace/executable --help" for more help' in result.stderr


def test_lib_flag_short_form_nonexistent():
    """The -L flag with nonexistent library produces error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib = os.path.join(tmpdir, "nonexistent")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "-L", lib, db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert f"error loading {lib}" in result.stderr
        assert '"/workspace/executable --help" for more help' in result.stderr


def test_lib_flag_adds_so_extension():
    """The --lib flag adds .so extension to library path."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib = os.path.join(tmpdir, "mylib")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--lib", lib, db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # Error message should reference .so file
        assert "cannot open shared object file" in result.stderr
        assert f"{lib}.so" in result.stderr


def test_lib_flag_with_so_extension():
    """The --lib flag with .so extension still adds .so."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib = os.path.join(tmpdir, "mylib.so")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--lib", lib, db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # Error message should reference .so.so file
        assert "cannot open shared object file" in result.stderr
        assert f"{lib}.so" in result.stderr


def test_lib_flag_multiple_libraries():
    """Multiple --lib flags can be specified."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib1 = os.path.join(tmpdir, "lib1")
        lib2 = os.path.join(tmpdir, "lib2")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--lib", lib1, "--lib", lib2, db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # Should fail on first library
        assert f"error loading {lib1}" in result.stderr


def test_lib_flag_with_summary():
    """The --lib flag can be combined with other flags."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        lib = os.path.join(tmpdir, "nonexistent")
        
        # Create simple databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t1(a)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--lib", lib, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert f"error loading {lib}" in result.stderr
