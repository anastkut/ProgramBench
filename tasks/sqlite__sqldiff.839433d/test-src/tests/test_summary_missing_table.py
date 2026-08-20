"""Tests for summary output when table is missing from one database."""
import os
import subprocess
import tempfile
import sqlite3

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_table_missing_from_second_database():
    """Summary indicates when table is missing from second database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with posts table
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO posts VALUES(1, 'Post1')")
        conn.commit()
        conn.close()
        
        # Create second database without posts table
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "posts: missing from second database" in result.stdout
        assert "users: 0 changes, 0 inserts, 0 deletes, 1 unchanged" in result.stdout


def test_table_missing_from_first_database():
    """Summary indicates when table is missing from first database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database without posts table
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.commit()
        conn.close()
        
        # Create second database with posts table
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO posts VALUES(1, 'Post1')")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "posts: missing from first database" in result.stdout
        assert "users: 0 changes, 0 inserts, 0 deletes, 1 unchanged" in result.stdout


def test_multiple_tables_missing():
    """Summary indicates when multiple tables are missing from databases."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with table1 and table2
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE table1(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO table1 VALUES(1)")
        conn.execute("CREATE TABLE table2(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO table2 VALUES(1)")
        conn.commit()
        conn.close()
        
        # Create second database with table3 and table4
        conn = sqlite3.connect(db2)
        conn.execute("CREATE TABLE table3(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO table3 VALUES(1)")
        conn.execute("CREATE TABLE table4(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO table4 VALUES(1)")
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        output = result.stdout
        assert "table1: missing from second database" in output
        assert "table2: missing from second database" in output
        assert "table3: missing from first database" in output
        assert "table4: missing from first database" in output


def test_only_missing_table():
    """Summary shows only missing table message when table exists in only one database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        # Create first database with a table
        conn = sqlite3.connect(db1)
        conn.execute("CREATE TABLE posts(id INTEGER PRIMARY KEY, title TEXT)")
        conn.execute("INSERT INTO posts VALUES(1, 'Post1')")
        conn.commit()
        conn.close()
        
        # Create second database empty (no tables)
        conn = sqlite3.connect(db2)
        conn.commit()
        conn.close()
        
        result = subprocess.run(
            [EXE, "--summary", db1, db2],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert "posts: missing from second database" in result.stdout
