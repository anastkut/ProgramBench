"""Tests for comparing empty to populated databases in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_empty_table_to_populated_table():
    """Empty table to populated table generates INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "INSERT INTO users(id,name) VALUES(1,'Alice');"
        assert lines[1] == "INSERT INTO users(id,name) VALUES(2,'Bob');"


def test_empty_database_to_database_with_table():
    """Empty database to database with table generates CREATE TABLE and INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "empty.db"
        db2 = Path(tmpdir) / "with_table.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);"
        assert lines[1] == "INSERT INTO users(id,name) VALUES(1,'Alice');"


def test_empty_to_populated_multiple_rows():
    """Empty table to populated table with multiple rows generates all INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE data(id INTEGER PRIMARY KEY, value TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE data(id INTEGER PRIMARY KEY, value TEXT)")
        conn2.execute("INSERT INTO data VALUES(1, 'first'), (2, 'second'), (3, 'third')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 3
        assert lines[0] == "INSERT INTO data(id,value) VALUES(1,'first');"
        assert lines[1] == "INSERT INTO data(id,value) VALUES(2,'second');"
        assert lines[2] == "INSERT INTO data(id,value) VALUES(3,'third');"


def test_empty_to_populated_without_rowid():
    """Empty WITHOUT ROWID table to populated generates INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "INSERT INTO items(code,value) VALUES('A',100);"
        assert lines[1] == "INSERT INTO items(code,value) VALUES('B',200);"


def test_empty_to_populated_with_null():
    """Empty table to populated table with NULL values generates correct INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO items VALUES(1, NULL), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "INSERT INTO items(id,name) VALUES(1,NULL);"
        assert lines[1] == "INSERT INTO items(id,name) VALUES(2,'Bob');"


def test_empty_database_to_multiple_tables():
    """Empty database to database with multiple tables generates CREATE and INSERT for all."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "empty.db"
        db2 = Path(tmpdir) / "populated.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn2.execute("INSERT INTO products VALUES(1, 'Widget')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 4
        # Assert actual content - tables are alphabetically ordered
        assert lines[0] == "CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT);"
        assert lines[1] == "INSERT INTO products(id,title) VALUES(1,'Widget');"
        assert lines[2] == "CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);"
        assert lines[3] == "INSERT INTO users(id,name) VALUES(1,'Alice');"
