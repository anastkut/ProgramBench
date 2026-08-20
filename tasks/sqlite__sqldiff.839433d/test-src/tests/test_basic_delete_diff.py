"""Tests for basic DELETE diff detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_delete_single_row():
    """Detect and output DELETE for a single removed row."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM users WHERE id=2;\n"


def test_delete_multiple_rows():
    """Detect and output DELETE for multiple removed rows."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob'), (3,'Charlie')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "DELETE FROM users WHERE id=2;" in result.stdout
        assert "DELETE FROM users WHERE id=3;" in result.stdout


def test_delete_all_rows():
    """Detect and output DELETE when all rows are removed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "DELETE FROM users WHERE id=1;" in result.stdout
        assert "DELETE FROM users WHERE id=2;" in result.stdout


def test_delete_with_rowid():
    """DELETE uses rowid for tables without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn1.execute("INSERT INTO items VALUES('apple', 10), ('banana', 20)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn2.execute("INSERT INTO items VALUES('apple', 10)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "DELETE FROM items WHERE rowid=2;" in result.stdout


def test_delete_from_middle():
    """DELETE correctly identifies removed rows from the middle of a table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob'), (3,'Charlie')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice'), (3,'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM users WHERE id=2;\n"


def test_delete_with_integer_key():
    """DELETE statement uses integer primary key in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn1.execute("INSERT INTO data VALUES(100, 42), (200, 84)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn2.execute("INSERT INTO data VALUES(100, 42)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM data WHERE id=200;\n"


def test_delete_multiple_tables():
    """DELETE statements for multiple tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob')")
        conn1.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn1.execute("INSERT INTO posts VALUES(1,'Post 1'), (2,'Post 2')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice')")
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn2.execute("INSERT INTO posts VALUES(1,'Post 1')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "DELETE FROM users WHERE id=2;" in result.stdout
        assert "DELETE FROM posts WHERE id=2;" in result.stdout
