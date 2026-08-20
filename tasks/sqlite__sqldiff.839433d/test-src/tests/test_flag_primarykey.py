"""Tests for --primarykey flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_primarykey_uses_schema_defined_key():
    """--primarykey uses schema-defined PRIMARY KEY in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn2.execute("INSERT INTO items VALUES('A', 150), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value=150 WHERE code='A';\n"


def test_primarykey_vs_default_rowid():
    """Without --primarykey, uses rowid instead of schema-defined PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn2.execute("INSERT INTO items VALUES('A', 150), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET value=150 WHERE rowid=1;\n"


def test_primarykey_with_insert():
    """--primarykey uses schema-defined PRIMARY KEY for INSERT statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn2.execute("INSERT INTO items VALUES('A', 100), ('B', 200), ('C', 300)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO items(code,value) VALUES('C',300);\n"


def test_primarykey_with_delete():
    """--primarykey uses schema-defined PRIMARY KEY for DELETE statements."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn1.execute("INSERT INTO items VALUES('A', 100), ('B', 200), ('C', 300)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(code TEXT PRIMARY KEY, value INTEGER)")
        conn2.execute("INSERT INTO items VALUES('A', 100), ('B', 200)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM items WHERE code='C';\n"


def test_primarykey_with_without_rowid_table():
    """--primarykey works with WITHOUT ROWID tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE config(key TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
        conn1.execute("INSERT INTO config VALUES('setting1', 'value1'), ('setting2', 'value2')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE config(key TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
        conn2.execute("INSERT INTO config VALUES('setting1', 'value1'), ('setting2', 'modified')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "WHERE \"key\"='setting2'" in result.stdout


def test_primarykey_with_composite_key():
    """--primarykey handles composite PRIMARY KEYs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id))")
        conn1.execute("INSERT INTO orders VALUES(1, 100, 50.0), (1, 101, 75.0)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id))")
        conn2.execute("INSERT INTO orders VALUES(1, 100, 60.0), (1, 101, 75.0)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE orders SET amount=60.0 WHERE customer_id=1 AND order_id=100;\n"


def test_primarykey_with_integer_primary_key():
    """--primarykey works with INTEGER PRIMARY KEY (which is an alias for rowid)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Robert')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Robert' WHERE id=2;\n"


def test_primarykey_with_quoted_column_names():
    """--primarykey properly quotes column names that need quoting."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE config("key" TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID')
        conn1.execute("INSERT INTO config VALUES('setting1', 'value1'), ('setting2', 'value2')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE config("key" TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID')
        conn2.execute("INSERT INTO config VALUES('setting1', 'value1'), ('setting2', 'modified'), ('setting3', 'value3')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--primarykey", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert len(lines) == 2
        assert any('"key"=\'setting2\'' in line for line in lines)
        assert any('config("key",value) VALUES(\'setting3\',\'value3\')' in line for line in lines)
