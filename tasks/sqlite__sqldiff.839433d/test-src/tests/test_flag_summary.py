"""Tests for --summary flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_summary_with_insert():
    """--summary shows insert count when rows are added."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 0 changes, 1 inserts, 0 deletes, 2 unchanged\n"


def test_summary_with_no_differences():
    """--summary shows all zeros when databases are identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db1)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 0 changes, 0 inserts, 0 deletes, 2 unchanged\n"


def test_summary_with_delete():
    """--summary shows delete count when rows are removed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 0 changes, 0 inserts, 1 deletes, 2 unchanged\n"


def test_summary_with_update():
    """--summary shows change count when rows are updated."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Robert')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 1 changes, 0 inserts, 0 deletes, 1 unchanged\n"


def test_summary_with_mixed_operations():
    """--summary shows counts for multiple operation types."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(2, 'Robert'), (4, 'David')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 1 changes, 1 inserts, 1 deletes, 0 unchanged\n"


def test_summary_with_multiple_tables():
    """--summary shows separate line for each table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn2.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget'), (3, 'Doohickey')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 2
        assert "products: 0 changes, 1 inserts, 0 deletes, 2 unchanged" in lines
        assert "users: 0 changes, 1 inserts, 0 deletes, 2 unchanged" in lines


def test_summary_with_empty_table():
    """--summary handles empty tables correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--summary", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 0 changes, 1 inserts, 0 deletes, 0 unchanged\n"
