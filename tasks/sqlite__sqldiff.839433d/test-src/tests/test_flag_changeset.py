"""Tests for --changeset flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_changeset_creates_binary_file():
    """--changeset creates a binary changeset file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        changeset = Path(tmpdir) / "changes.bin"
        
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
            [EXE, "--changeset", str(changeset), str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify it's binary data with expected content
        with open(changeset, 'rb') as f:
            data = f.read()
            assert len(data) == 30
            assert b'users' in data
            assert b'Charlie' in data


def test_changeset_with_no_differences():
    """--changeset creates a minimal file when databases are identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        changeset = Path(tmpdir) / "changes.bin"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        result = subprocess.run(
            [EXE, "--changeset", str(changeset), str(db1), str(db1)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify minimal changeset file
        with open(changeset, 'rb') as f:
            data = f.read()
            assert data == b'T\x02\x01\x00users\x00'


def test_changeset_with_deletes():
    """--changeset captures delete operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        changeset = Path(tmpdir) / "changes.bin"
        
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
            [EXE, "--changeset", str(changeset), str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify changeset contains delete operation
        with open(changeset, 'rb') as f:
            data = f.read()
            assert len(data) == 30
            assert b'users' in data
            assert b'Charlie' in data


def test_changeset_with_updates():
    """--changeset captures update operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        changeset = Path(tmpdir) / "changes.bin"
        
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
            [EXE, "--changeset", str(changeset), str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify changeset contains update operation
        with open(changeset, 'rb') as f:
            data = f.read()
            assert len(data) == 35
            assert b'users' in data
            assert b'Robert' in data
            assert b'Bob' in data


def test_changeset_error_with_invalid_path():
    """--changeset fails with error when path is invalid."""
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
            [EXE, "--changeset", "/nonexistent/dir/changes.bin", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert "/nonexistent/dir/changes.bin" in result.stderr


def test_changeset_with_multiple_tables():
    """--changeset captures changes from multiple tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        changeset = Path(tmpdir) / "changes.bin"
        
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
            [EXE, "--changeset", str(changeset), str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify changeset contains both tables
        with open(changeset, 'rb') as f:
            data = f.read()
            assert len(data) == 65
            assert b'users' in data
            assert b'products' in data
            assert b'Charlie' in data
            assert b'Doohickey' in data


def test_changeset_overwrites_existing_file():
    """--changeset overwrites an existing changeset file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        changeset = Path(tmpdir) / "changes.bin"
        
        # Create a pre-existing file
        changeset.write_text("old content")
        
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
            [EXE, "--changeset", str(changeset), str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify it's binary data, not the old text
        with open(changeset, 'rb') as f:
            data = f.read()
            assert b'old content' not in data
            assert b'users' in data
