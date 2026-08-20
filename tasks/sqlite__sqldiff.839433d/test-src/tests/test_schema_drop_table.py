"""Tests for schema DROP TABLE detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_drop_table_simple():
    """Detect and output DROP TABLE for a removed table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice')")
        conn1.execute('CREATE TABLE temp_data(id INTEGER PRIMARY KEY, value TEXT)')
        conn1.execute("INSERT INTO temp_data VALUES(1,'temp')")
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
        assert result.stdout == "DROP TABLE temp_data;\n"


def test_drop_multiple_tables():
    """DROP TABLE for multiple removed tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn1.execute('CREATE TABLE comments(id INTEGER PRIMARY KEY, text TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "DROP TABLE posts;" in result.stdout
        assert "DROP TABLE comments;" in result.stdout


def test_drop_table_with_data():
    """DROP TABLE for a table containing data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE logs(id INTEGER PRIMARY KEY, message TEXT)')
        conn1.execute("INSERT INTO logs VALUES(1,'Log 1'), (2,'Log 2'), (3,'Log 3')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DROP TABLE logs;\n"


def test_drop_all_tables():
    """DROP TABLE when all tables are removed."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "DROP TABLE users;" in result.stdout
        assert "DROP TABLE posts;" in result.stdout


def test_drop_table_without_primary_key():
    """DROP TABLE for table without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE items(name TEXT, value INTEGER)')
        conn1.execute("INSERT INTO items VALUES('apple', 10)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DROP TABLE items;\n"


def test_drop_and_create_tables():
    """DROP TABLE and CREATE TABLE in same diff."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE old_table(id INTEGER PRIMARY KEY, data TEXT)')
        conn1.execute("INSERT INTO old_table VALUES(1,'old')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE new_table(id INTEGER PRIMARY KEY, info TEXT)')
        conn2.execute("INSERT INTO new_table VALUES(1,'new')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "CREATE TABLE new_table(id INTEGER PRIMARY KEY, info TEXT);" in result.stdout
        assert "INSERT INTO new_table(id,info) VALUES(1,'new');" in result.stdout
        assert "DROP TABLE old_table;" in result.stdout


def test_drop_table_empty():
    """DROP TABLE for an empty table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE empty_table(id INTEGER PRIMARY KEY, value TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DROP TABLE empty_table;\n"


def test_drop_table_with_blob():
    """DROP TABLE for table with BLOB column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute('CREATE TABLE binary_data(id INTEGER PRIMARY KEY, content BLOB)')
        conn1.execute("INSERT INTO binary_data VALUES(1, X'0d0a')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DROP TABLE binary_data;\n"
