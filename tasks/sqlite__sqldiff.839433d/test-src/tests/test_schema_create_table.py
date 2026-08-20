"""Tests for schema CREATE TABLE detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_create_table_simple():
    """Detect and output CREATE TABLE for a new table."""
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
        conn2.execute("INSERT INTO users VALUES(1,'Alice')")
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn2.execute("INSERT INTO posts VALUES(1,'First Post')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT);"
        assert lines[1] == "INSERT INTO posts(id,title) VALUES(1,'First Post');"


def test_create_table_multiple_columns():
    """CREATE TABLE with multiple columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, content TEXT)')
        conn2.execute("INSERT INTO posts VALUES(1, 1, 'First Post', 'Hello World')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE posts(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, content TEXT);"
        assert lines[1] == "INSERT INTO posts(id,user_id,title,content) VALUES(1,1,'First Post','Hello World');"


def test_create_table_empty():
    """CREATE TABLE for an empty table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT);\n"


def test_create_table_without_primary_key():
    """CREATE TABLE for table without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn2.execute("INSERT INTO items VALUES('apple', 10)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE items(name TEXT, value INTEGER);"
        assert "INSERT INTO items(rowid,name,value) VALUES(1,'apple',10);" in result.stdout


def test_create_multiple_tables():
    """CREATE TABLE for multiple new tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn2.execute('CREATE TABLE comments(id INTEGER PRIMARY KEY, text TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT);" in result.stdout
        assert "CREATE TABLE comments(id INTEGER PRIMARY KEY, text TEXT);" in result.stdout


def test_create_table_with_data():
    """CREATE TABLE followed by INSERT statements for table data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn2.execute("INSERT INTO posts VALUES(1,'Post 1'), (2,'Post 2'), (3,'Post 3')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 4
        assert lines[0] == "CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT);"
        assert "INSERT INTO posts(id,title) VALUES(1,'Post 1');" in result.stdout
        assert "INSERT INTO posts(id,title) VALUES(2,'Post 2');" in result.stdout
        assert "INSERT INTO posts(id,title) VALUES(3,'Post 3');" in result.stdout


def test_create_table_with_blob():
    """CREATE TABLE with BLOB column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, content BLOB)')
        conn2.execute("INSERT INTO data VALUES(1, X'0d0a')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE data(id INTEGER PRIMARY KEY, content BLOB);"
        assert lines[1] == "INSERT INTO data(id,content) VALUES(1,x'0d0a');"


def test_create_table_first_database():
    """CREATE TABLE when first database is empty."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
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
        assert lines[0] == "CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);"
        assert lines[1] == "INSERT INTO users(id,name) VALUES(1,'Alice');"
