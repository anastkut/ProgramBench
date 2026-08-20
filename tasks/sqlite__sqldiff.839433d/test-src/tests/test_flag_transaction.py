"""Tests for --transaction flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_transaction_wraps_output_in_begin_commit():
    """--transaction wraps SQL output in BEGIN TRANSACTION and COMMIT."""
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
            [EXE, "--transaction", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 3
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[1] == "INSERT INTO users(id,name) VALUES(3,'Charlie');"
        assert lines[2] == "COMMIT;"


def test_transaction_with_no_differences():
    """--transaction outputs BEGIN TRANSACTION and COMMIT even with no changes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        result = subprocess.run(
            [EXE, "--transaction", str(db1), str(db1)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 2
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[1] == "COMMIT;"


def test_transaction_with_multiple_statements():
    """--transaction wraps multiple SQL statements."""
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
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (3, 'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--transaction", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 4
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[-1] == "COMMIT;"
        assert "DELETE FROM users WHERE id=2;" in lines
        assert "INSERT INTO users(id,name) VALUES(3,'Charlie');" in lines


def test_transaction_with_deletes():
    """--transaction wraps DELETE statements."""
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
            [EXE, "--transaction", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 3
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[1] == "DELETE FROM users WHERE id=3;"
        assert lines[2] == "COMMIT;"


def test_transaction_with_updates():
    """--transaction wraps UPDATE statements."""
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
            [EXE, "--transaction", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 3
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[1] == "UPDATE users SET name='Robert' WHERE id=2;"
        assert lines[2] == "COMMIT;"


def test_transaction_combined_with_table():
    """--transaction and --table work together."""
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
            [EXE, "--transaction", "--table", "users", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 3
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[1] == "INSERT INTO users(id,name) VALUES(3,'Charlie');"
        assert lines[2] == "COMMIT;"


def test_transaction_with_multiple_tables():
    """--transaction wraps statements from multiple tables."""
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
            [EXE, "--transaction", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 4
        assert lines[0] == "BEGIN TRANSACTION;"
        assert lines[-1] == "COMMIT;"
        assert "INSERT INTO products(id,name) VALUES(3,'Doohickey');" in lines
        assert "INSERT INTO users(id,name) VALUES(3,'Charlie');" in lines
