"""Tests for multiple table differences in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_multiple_tables_with_changes():
    """Multiple tables with changes outputs statements for all affected tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bobby')")
        conn2.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gizmo')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        # Check both tables have updates
        products_update = [l for l in lines if 'products' in l]
        users_update = [l for l in lines if 'users' in l]
        assert len(products_update) == 1
        assert len(users_update) == 1
        assert "UPDATE products SET title='Gizmo' WHERE id=2;" in lines
        assert "UPDATE users SET name='Bobby' WHERE id=2;" in lines


def test_multiple_tables_mixed_changes():
    """Multiple tables with mixed changes (some unchanged) outputs only changed tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE t3(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("INSERT INTO t1 VALUES(1, 'a')")
        conn1.execute("INSERT INTO t2 VALUES(1, 'b')")
        conn1.execute("INSERT INTO t3 VALUES(1, 'c')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE t3(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("INSERT INTO t1 VALUES(1, 'a')")  # no change
        conn2.execute("INSERT INTO t2 VALUES(1, 'B')")  # changed
        conn2.execute("INSERT INTO t3 VALUES(1, 'C')")  # changed
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        # t1 should not appear (no changes)
        assert not any('t1' in l for l in lines)
        # t2 and t3 should appear
        assert "UPDATE t2 SET val='B' WHERE id=1;" in lines
        assert "UPDATE t3 SET val='C' WHERE id=1;" in lines


def test_multiple_tables_different_operations():
    """Multiple tables with different operations (INSERT, UPDATE, DELETE)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE t3(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("INSERT INTO t1 VALUES(1, 'a'), (2, 'b')")
        conn1.execute("INSERT INTO t2 VALUES(1, 'x')")
        conn1.execute("INSERT INTO t3 VALUES(1, 'old')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE t3(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("INSERT INTO t1 VALUES(1, 'a')")  # DELETE row 2
        conn2.execute("INSERT INTO t2 VALUES(1, 'x'), (2, 'y')")  # INSERT row 2
        conn2.execute("INSERT INTO t3 VALUES(1, 'new')")  # UPDATE row 1
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 3
        # Check all three operations are present
        assert any('DELETE FROM t1' in l for l in lines)
        assert any('INSERT INTO t2' in l for l in lines)
        assert any('UPDATE t3' in l for l in lines)


def test_multiple_tables_with_new_table():
    """Multiple tables where one table is new in second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("INSERT INTO t1 VALUES(1, 'a')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("INSERT INTO t1 VALUES(1, 'a')")
        conn2.execute("INSERT INTO t2 VALUES(1, 'x')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT);"
        assert lines[1] == "INSERT INTO t2(id,val) VALUES(1,'x');"


def test_multiple_tables_with_dropped_table():
    """Multiple tables where one table is dropped in second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE t2(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("INSERT INTO t1 VALUES(1, 'a')")
        conn1.execute("INSERT INTO t2 VALUES(1, 'x')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE t1(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("INSERT INTO t1 VALUES(1, 'a')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout.strip() == "DROP TABLE t2;"


def test_multiple_tables_without_rowid_and_regular():
    """Multiple tables mixing WITHOUT ROWID and regular tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE regular(id INTEGER PRIMARY KEY, val TEXT)")
        conn1.execute("CREATE TABLE wr(code TEXT PRIMARY KEY, val TEXT) WITHOUT ROWID")
        conn1.execute("INSERT INTO regular VALUES(1, 'a')")
        conn1.execute("INSERT INTO wr VALUES('X', 'old')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE regular(id INTEGER PRIMARY KEY, val TEXT)")
        conn2.execute("CREATE TABLE wr(code TEXT PRIMARY KEY, val TEXT) WITHOUT ROWID")
        conn2.execute("INSERT INTO regular VALUES(1, 'b')")
        conn2.execute("INSERT INTO wr VALUES('X', 'new')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        # Check both tables are updated
        assert "UPDATE regular SET val='b' WHERE id=1;" in lines
        assert "UPDATE wr SET val='new' WHERE code='X';" in lines
