"""Tests for identical database handling in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_identical_databases_empty_output():
    """Identical databases produce no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        # Create different database
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Charlie'), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        # First verify the program detects differences
        result_diff = subprocess.run([EXE, str(db1), str(db2)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "UPDATE users SET name='Charlie' WHERE id=1;" in result_diff.stdout
        
        # Now test identical databases produce no output
        result = subprocess.run([EXE, str(db1), str(db1)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""


def test_identical_empty_databases():
    """Two identical empty databases produce no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create two empty databases
        conn1 = sqlite3.connect(db1)
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.commit()
        conn2.close()
        
        # Create a database with content to verify program works
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE test(id INTEGER PRIMARY KEY)")
        conn3.commit()
        conn3.close()
        
        # First verify the program detects differences
        result_diff = subprocess.run([EXE, str(db1), str(db3)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "CREATE TABLE test(id INTEGER PRIMARY KEY);" in result_diff.stdout
        
        # Now test identical empty databases
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""


def test_identical_databases_with_multiple_tables():
    """Identical databases with multiple tables produce no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn1.commit()
        conn1.close()
        
        # Create identical database
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn2.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn2.commit()
        conn2.close()
        
        # Create different database
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn3.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn3.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Charlie')")
        conn3.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn3.commit()
        conn3.close()
        
        # First verify the program detects differences
        result_diff = subprocess.run([EXE, str(db1), str(db3)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "UPDATE users SET name='Charlie' WHERE id=2;" in result_diff.stdout
        
        # Now test identical databases
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""


def test_identical_databases_with_without_rowid():
    """Identical databases with WITHOUT ROWID tables produce no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn1.commit()
        conn1.close()
        
        # Create identical database
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        # Create different database
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn3.execute("INSERT INTO items VALUES('A', 150), ('B', 200)")
        conn3.commit()
        conn3.close()
        
        # First verify the program detects differences
        result_diff = subprocess.run([EXE, str(db1), str(db3)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "UPDATE items SET value=150 WHERE code='A';" in result_diff.stdout
        
        # Now test identical databases
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""


def test_identical_databases_with_null_values():
    """Identical databases with NULL values produce no output."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, NULL), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        # Create identical database
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, NULL), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        # Create different database
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn3.execute("INSERT INTO items VALUES(1, 'Alice'), (2, 'Bob')")
        conn3.commit()
        conn3.close()
        
        # First verify the program detects differences
        result_diff = subprocess.run([EXE, str(db1), str(db3)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "UPDATE items SET name='Alice' WHERE id=1;" in result_diff.stdout
        
        # Now test identical databases
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
