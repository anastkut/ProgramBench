"""Tests for summary output format showing table statistics."""
import os
import subprocess
import tempfile
import sqlite3

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_summary_with_inserts():
    """Summary shows insert count when rows added to second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with 2 rows
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.commit()
        conn.close()
        
        # Create second database with 3 rows
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 0 changes, 1 inserts, 0 deletes, 2 unchanged" in result.stdout


def test_summary_with_deletes():
    """Summary shows delete count when rows removed from second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with 3 rows
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn.commit()
        conn.close()
        
        # Create second database with 2 rows
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 0 changes, 0 inserts, 1 deletes, 2 unchanged" in result.stdout


def test_summary_with_changes():
    """Summary shows change count when rows modified in second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.commit()
        conn.close()
        
        # Create second database with modified row
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Robert')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 1 changes, 0 inserts, 0 deletes, 1 unchanged" in result.stdout


def test_summary_no_changes():
    """Summary shows all unchanged when databases are identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create identical databases
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
            conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 0 changes, 0 inserts, 0 deletes, 2 unchanged" in result.stdout


def test_summary_multiple_tables():
    """Summary shows statistics for multiple tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with two tables
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO posts VALUES(1, 'Post1')")
        conn.commit()
        conn.close()
        
        # Create second database with changes to both tables
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO posts VALUES(1, 'Post1')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        # Check both tables are in output (order may vary)
        output = result.stdout
        assert "posts: 0 changes, 0 inserts, 0 deletes, 1 unchanged" in output
        assert "users: 0 changes, 1 inserts, 0 deletes, 1 unchanged" in output


def test_summary_empty_table():
    """Summary shows statistics for empty tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create databases with empty table
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
            conn.commit()
            conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 0 changes, 0 inserts, 0 deletes, 0 unchanged" in result.stdout


def test_summary_with_mixed_operations():
    """Summary shows all operation types when multiple changes occur."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie'), (4, 'David')")
        conn.commit()
        conn.close()
        
        # Create second database with changes, inserts, and deletes
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        # Keep 1 unchanged, change 2, delete 3, keep 4 unchanged, insert 5
        conn.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Robert'), (4, 'David'), (5, 'Eve')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "users: 1 changes, 1 inserts, 1 deletes, 2 unchanged" in result.stdout


def test_summary_with_no_tables():
    """Summary format handles databases with no tables by producing no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        db3 = os.path.join(tmpdir, "db3.db")
        
        # Create empty databases (no tables)
        for db in [db1, db2]:
            conn = sqlite3.connect(db)
            conn.commit()
            conn.close()
        
        # Create a database with a table for comparison
        conn = sqlite3.connect(db3)
        conn.execute("CREATE TABLE t1(a INTEGER PRIMARY KEY)")
        conn.commit()
        conn.close()
        
        # Test with empty databases - should produce no output
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert result.stdout == ""
        
        # Verify the program works by testing with a database that has a table
        result2 = subprocess.run(
            [EXE, "--summary", db1, db3],
            capture_output=True,
            text=True
        )
        assert result2.returncode == 0
        assert "t1: missing from first database" in result2.stdout
