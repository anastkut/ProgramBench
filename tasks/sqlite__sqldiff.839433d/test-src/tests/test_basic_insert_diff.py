"""Tests for basic INSERT diff detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_insert_single_row():
    """Detect and output INSERT for a single new row."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob'), (3,'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(3,'Charlie');\n"


def test_insert_multiple_rows():
    """Detect and output INSERT for multiple new rows."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob'), (3,'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "INSERT INTO users(id,name) VALUES(2,'Bob');" in result.stdout
        assert "INSERT INTO users(id,name) VALUES(3,'Charlie');" in result.stdout


def test_insert_with_quotes():
    """INSERT statement properly escapes single quotes by doubling them."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob''s')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(2,'Bob''s');\n"


def test_insert_with_null():
    """INSERT statement includes NULL values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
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
        assert result.stdout == "INSERT INTO users(id,name,email) VALUES(1,'Alice',NULL);\n"


def test_insert_with_empty_string():
    """INSERT statement handles empty strings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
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
        assert result.stdout == "INSERT INTO users(id,name) VALUES(1,'');\n"


def test_insert_with_integers():
    """INSERT statement handles various integer values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, value INTEGER)')
        conn2.execute("INSERT INTO data VALUES(1, 42), (2, -100), (3, 0)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 3
        assert "INSERT INTO data(id,value) VALUES(1,42);" in result.stdout
        assert "INSERT INTO data(id,value) VALUES(2,-100);" in result.stdout
        assert "INSERT INTO data(id,value) VALUES(3,0);" in result.stdout


def test_insert_with_blob():
    """INSERT statement uses x'...' notation for BLOB values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, content BLOB)')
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
        assert result.stdout == "INSERT INTO data(id,content) VALUES(1,x'0d0a');\n"


def test_insert_table_without_primary_key():
    """INSERT uses rowid for tables without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn1.execute("INSERT INTO items VALUES('apple', 10)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn2.execute("INSERT INTO items VALUES('apple', 10), ('banana', 20)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "INSERT INTO items(rowid,name,value) VALUES(2,'banana',20);" in result.stdout


def test_insert_multiple_columns():
    """INSERT statement handles tables with multiple columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, content TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, content TEXT)')
        conn2.execute("INSERT INTO posts VALUES(1, 1, 'First Post', 'Hello World')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO posts(id,user_id,title,content) VALUES(1,1,'First Post','Hello World');\n"
