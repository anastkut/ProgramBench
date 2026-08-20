"""Tests for --rbu flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_rbu_creates_rbu_tables():
    """--rbu outputs SQL to create RBU tables."""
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
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "CREATE TABLE IF NOT EXISTS rbu_count" in result.stdout
        assert "CREATE TABLE IF NOT EXISTS 'data_users'" in result.stdout
        assert "INSERT INTO 'data_users'" in result.stdout
        assert "INSERT INTO 'data_users' (id, name, rbu_control) VALUES(3, 'Charlie', 0);" in result.stdout


def test_rbu_insert_operation():
    """--rbu outputs INSERT with rbu_control=0 for new rows."""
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
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "INSERT INTO 'data_users' (id, name, rbu_control) VALUES(3, 'Charlie', 0);" in result.stdout


def test_rbu_delete_operation():
    """--rbu outputs INSERT with rbu_control=1 for deleted rows."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "INSERT INTO 'data_users' (id, name, rbu_control) VALUES(3, NULL, 1);" in result.stdout


def test_rbu_update_operation():
    """--rbu outputs INSERT with rbu_control='.x' for updated rows."""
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
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "INSERT INTO 'data_users' (id, name, rbu_control) VALUES(2, 'Robert', '.x');" in result.stdout


def test_rbu_mixed_operations():
    """--rbu handles mixed insert, update, and delete operations."""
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
        conn2.execute("INSERT INTO users VALUES(2, 'Robert'), (4, 'David')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        
        # Check for delete (id=1)
        assert any("VALUES(1, NULL, 1)" in line for line in lines)
        
        # Check for update (id=2)
        assert any("VALUES(2, 'Robert', '.x')" in line for line in lines)
        
        # Check for insert (id=4)
        assert any("VALUES(4, 'David', 0)" in line for line in lines)


def test_rbu_with_multiple_tables():
    """--rbu creates separate data tables for each source table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob'), (3, 'Charlie')")
        conn2.execute("INSERT INTO products VALUES(1, 'Widget'), (2, 'Gadget'), (3, 'Doohickey')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "CREATE TABLE IF NOT EXISTS 'data_users'" in result.stdout
        assert "CREATE TABLE IF NOT EXISTS 'data_products'" in result.stdout
        assert "INSERT INTO rbu_count VALUES('data_users', 1);" in result.stdout
        assert "INSERT INTO rbu_count VALUES('data_products', 1);" in result.stdout


def test_rbu_with_no_differences():
    """--rbu outputs only rbu_count table when databases are identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        result = subprocess.run(
            [EXE, "--rbu", str(db1), str(db1)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert "CREATE TABLE IF NOT EXISTS rbu_count" in result.stdout
        # Should not create data tables when there are no changes
        assert "data_users" not in result.stdout
