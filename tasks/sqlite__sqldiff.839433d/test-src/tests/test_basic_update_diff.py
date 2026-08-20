"""Tests for basic UPDATE diff detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_update_single_column():
    """Detect and output UPDATE for a single column change."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice Modified'), (2,'Bob')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Alice Modified' WHERE id=1;\n"


def test_update_multiple_columns():
    """Detect and output UPDATE for multiple column changes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice','alice@example.com')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice Smith','alice.smith@example.com')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Alice Smith', email='alice.smith@example.com' WHERE id=1;\n"


def test_update_to_null():
    """UPDATE statement can set a column to NULL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice','alice@example.com')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice',NULL)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET email=NULL WHERE id=1;\n"


def test_update_from_null():
    """UPDATE statement can change NULL to a value."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice',NULL)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice','alice@example.com')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET email='alice@example.com' WHERE id=1;\n"


def test_update_with_quotes():
    """UPDATE statement properly escapes single quotes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Bob''s')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Bob''s' WHERE id=1;\n"


def test_update_integer_value():
    """UPDATE statement handles integer values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn1.execute("INSERT INTO data VALUES(1, 10)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn2.execute("INSERT INTO data VALUES(1, 42)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE data SET value=42 WHERE id=1;\n"


def test_update_to_empty_string():
    """UPDATE statement can set a column to empty string."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='' WHERE id=1;\n"


def test_update_multiple_rows():
    """Detect and output UPDATE for multiple rows."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice Modified'), (2,'Bob Modified')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE users SET name='Alice Modified' WHERE id=1;" in result.stdout
        assert "UPDATE users SET name='Bob Modified' WHERE id=2;" in result.stdout


def test_update_with_blob():
    """UPDATE statement uses x'...' notation for BLOB values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, content BLOB)')
        conn1.execute("INSERT INTO data VALUES(1, X'0a0b')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, content BLOB)')
        conn2.execute("INSERT INTO data VALUES(1, X'0d0a')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE data SET content=x'0d0a' WHERE id=1;\n"
