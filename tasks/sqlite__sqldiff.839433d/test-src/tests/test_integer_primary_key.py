"""Tests for INTEGER PRIMARY KEY handling in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_integer_primary_key_update():
    """INTEGER PRIMARY KEY uses the key column in WHERE clause for UPDATE."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'old'), (2, 'data')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, 'new'), (2, 'data')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value='new' WHERE id=1;\n"


def test_integer_primary_key_multiple_updates():
    """INTEGER PRIMARY KEY handles multiple row updates correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, price REAL)")
        conn1.execute("INSERT INTO items VALUES(1, 'apple', 1.0), (2, 'banana', 2.0), (3, 'cherry', 3.0)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, price REAL)")
        conn2.execute("INSERT INTO items VALUES(1, 'apple', 1.5), (2, 'banana', 2.0), (3, 'cherry', 3.5)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE items SET price=1.5 WHERE id=1;" in lines
        assert "UPDATE items SET price=3.5 WHERE id=3;" in lines


def test_integer_primary_key_delete():
    """INTEGER PRIMARY KEY uses the key column in WHERE clause for DELETE."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'a'), (2, 'b'), (3, 'c')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, 'a'), (3, 'c')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM items WHERE id=2;\n"


def test_integer_primary_key_insert():
    """INTEGER PRIMARY KEY includes the key column in INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'a')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, 'a'), (2, 'b'), (3, 'c')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "INSERT INTO items(id,value) VALUES(2,'b');"
        assert lines[1] == "INSERT INTO items(id,value) VALUES(3,'c');"


def test_integer_primary_key_with_null_update():
    """INTEGER PRIMARY KEY handles NULL values in UPDATE statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, NULL)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET name=NULL WHERE id=1;\n"


def test_integer_primary_key_with_quotes():
    """INTEGER PRIMARY KEY handles single quotes in values correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, \"Bob's\")")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET name='Bob''s' WHERE id=1;\n"


def test_integer_primary_key_multiple_columns():
    """INTEGER PRIMARY KEY with multiple non-key columns updates correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, value INTEGER, status TEXT)")
        conn1.execute("INSERT INTO items VALUES(1, 'item1', 100, 'active')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT, value INTEGER, status TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, 'item1', 200, 'inactive')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        # Assert the full output
        assert result.stdout == "UPDATE items SET value=200, status='inactive' WHERE id=1;\n"
