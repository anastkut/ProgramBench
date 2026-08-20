"""Tests for WITHOUT ROWID table handling in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_without_rowid_update_single_column():
    """WITHOUT ROWID table UPDATE uses schema-defined primary key in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', 150), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value=150 WHERE code='A';\n"


def test_without_rowid_composite_primary_key():
    """WITHOUT ROWID with composite primary key uses all key columns in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT, subcode TEXT, value INTEGER, PRIMARY KEY(code, subcode)) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', '1', 100), ('A', '2', 200)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT, subcode TEXT, value INTEGER, PRIMARY KEY(code, subcode)) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', '1', 150), ('A', '2', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value=150 WHERE code='A' AND subcode='1';\n"


def test_without_rowid_delete():
    """WITHOUT ROWID table DELETE uses schema-defined primary key in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200), ('C', 300)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', 100), ('C', 300)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM items WHERE code='B';\n"


def test_without_rowid_insert():
    """WITHOUT ROWID table INSERT includes all columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 100)")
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
        assert result.stdout == "INSERT INTO items(code,value) VALUES('B',200);\n"


def test_without_rowid_update_with_null():
    """WITHOUT ROWID table UPDATE handles NULL values correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 'old')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', NULL)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value=NULL WHERE code='A';\n"


def test_without_rowid_multiple_changes():
    """WITHOUT ROWID table handles multiple row changes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200), ('C', 300)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER) WITHOUT ROWID")
        conn2.execute("INSERT INTO items VALUES('A', 150), ('B', 250), ('C', 300)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE items SET value=150 WHERE code='A';" in lines
        assert "UPDATE items SET value=250 WHERE code='B';" in lines
