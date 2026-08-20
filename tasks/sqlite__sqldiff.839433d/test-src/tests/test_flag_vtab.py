"""Tests for --vtab flag to handle virtual tables."""
import os
import subprocess
import tempfile
import sqlite3

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_vtab_flag_accepted():
    """The --vtab flag is accepted and processes differences correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE t1(a INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t1 VALUES(1)")
        conn.commit()
        conn.close()
        
        # Create second database with additional row
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE t1(a INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t1 VALUES(1), (2)")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--vtab", db1, db2],
            capture_output=True,
            text=True
        )
        # Should succeed with output showing the difference
        assert result.returncode == 0
        assert "INSERT INTO t1(a) VALUES(2);" in result.stdout


def test_vtab_with_regular_tables():
    """The --vtab flag works with regular tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.commit()
        conn.close()
        
        # Create second database with additional row
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--vtab", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "INSERT INTO users(id,name) VALUES(2,'Bob');" in result.stdout


def test_vtab_with_summary():
    """The --vtab flag can be combined with --summary."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.commit()
        conn.close()
        
        # Create second database with additional row
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--vtab", "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 0 changes, 1 inserts, 0 deletes, 1 unchanged" in result.stdout


def test_vtab_with_multiple_tables():
    """The --vtab flag processes multiple tables correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with two tables
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t1 VALUES(1)")
        conn.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t2 VALUES(1)")
        conn.commit()
        conn.close()
        
        # Create second database with changes to both tables
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t1 VALUES(1), (2)")
        conn.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO t2 VALUES(1), (3)")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--vtab", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        # Should have inserts for both tables
        assert "INSERT INTO t1(id) VALUES(2);" in result.stdout
        assert "INSERT INTO t2(id) VALUES(3);" in result.stdout
