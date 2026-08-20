"""Tests for --table flag behavior."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_table_filters_to_single_table():
    """--table shows differences only for the specified table."""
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
            [EXE, "--table", "users", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(3,'Charlie');\n"


def test_table_filters_different_table():
    """--table can filter to a different table."""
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
            [EXE, "--table", "products", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO products(id,name) VALUES(3,'Doohickey');\n"






def test_table_with_deletes():
    """--table shows deletes for the specified table."""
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
            [EXE, "--table", "users", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM users WHERE id=3;\n"


def test_table_with_updates():
    """--table shows updates for the specified table."""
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
            [EXE, "--table", "users", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Robert' WHERE id=2;\n"


def test_table_combined_with_summary():
    """--table and --summary work together to filter summary output."""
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
            [EXE, "--summary", "--table", "users", str(db1), str(db2)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == "users: 0 changes, 1 inserts, 0 deletes, 2 unchanged\n"
