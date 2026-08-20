"""Tests for --schema flag in sqldiff."""

import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_schema_flag_ignores_data_changes():
    """--schema flag shows no output when only data differs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn1.commit()
        conn1.close()
        
        # Create database with different data
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Bob')")
        conn2.commit()
        conn2.close()
        
        # Create database with schema difference
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        conn3.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com')")
        conn3.commit()
        conn3.close()
        
        # First verify without --schema flag, data changes are shown
        result_no_flag = subprocess.run([EXE, str(db1), str(db2)], 
                                       capture_output=True, text=True)
        assert result_no_flag.returncode == 0
        assert "UPDATE users SET name='Bob' WHERE id=1;" in result_no_flag.stdout
        
        # Verify --schema flag shows schema changes
        result_schema_diff = subprocess.run([EXE, '--schema', str(db1), str(db3)], 
                                           capture_output=True, text=True)
        assert result_schema_diff.returncode == 0
        assert "ALTER TABLE users ADD COLUMN email;" in result_schema_diff.stdout
        
        # Now test --schema flag ignores data-only changes
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""


def test_schema_flag_shows_alter_table():
    """--schema flag shows ALTER TABLE when column is added."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Bob', 'bob@example.com')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "ALTER TABLE users ADD COLUMN email;\n"


def test_schema_flag_shows_create_table():
    """--schema flag shows CREATE TABLE for new tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT);\n"


def test_schema_flag_shows_drop_table():
    """--schema flag shows DROP TABLE for removed tables."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, title TEXT)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "DROP TABLE products;\n"


def test_schema_flag_with_identical_schemas():
    """--schema flag shows no output when schemas are identical."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        db3 = Path(tmpdir) / "db3.db"
        
        # Create first database
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice')")
        conn1.commit()
        conn1.close()
        
        # Create database with same schema but different data
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn2.execute("INSERT INTO users VALUES(2, 'Bob')")
        conn2.commit()
        conn2.close()
        
        # Create database with different schema
        conn3 = sqlite3.connect(db3)
        conn3.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        conn3.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com')")
        conn3.commit()
        conn3.close()
        
        # First verify --schema flag detects schema differences
        result_diff = subprocess.run([EXE, '--schema', str(db1), str(db3)], 
                                    capture_output=True, text=True)
        assert result_diff.returncode == 0
        assert "ALTER TABLE users ADD COLUMN email;" in result_diff.stdout
        
        # Now test identical schemas produce no output
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""


def test_schema_flag_multiple_schema_changes():
    """--schema flag shows all schema changes when multiple tables differ."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("CREATE TABLE old_table(id INTEGER PRIMARY KEY)")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        conn2.execute("CREATE TABLE new_table(id INTEGER PRIMARY KEY)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 3
        # Check all schema changes are present
        assert any('ALTER TABLE users ADD COLUMN email;' in l for l in lines)
        assert any('CREATE TABLE new_table' in l for l in lines)
        assert any('DROP TABLE old_table;' in l for l in lines)


def test_schema_flag_with_data_and_schema_changes():
    """--schema flag shows only schema changes when both data and schema differ."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice'), (2, 'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        conn2.execute("INSERT INTO users VALUES(1, 'Charlie', 'charlie@example.com')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, '--schema', str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        # Should only show schema change, not data changes
        assert result.stdout == "ALTER TABLE users ADD COLUMN email;\n"
        assert "UPDATE" not in result.stdout
        assert "DELETE" not in result.stdout
        assert "INSERT" not in result.stdout
