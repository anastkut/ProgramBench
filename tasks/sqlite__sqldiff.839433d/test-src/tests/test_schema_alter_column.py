"""Tests for schema ALTER TABLE ADD COLUMN detection."""
import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_alter_add_single_column():
    """Detect and output ALTER TABLE ADD COLUMN for a new column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice'), (2,'Bob')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice','alice@example.com'), (2,'Bob','bob@example.com')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 3
        assert lines[0] == "ALTER TABLE users ADD COLUMN email;"
        assert "UPDATE users SET email='alice@example.com' WHERE id=1;" in result.stdout
        assert "UPDATE users SET email='bob@example.com' WHERE id=2;" in result.stdout


def test_alter_add_column_with_null():
    """ALTER TABLE ADD COLUMN with NULL values in new column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice',NULL)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "ALTER TABLE users ADD COLUMN email;" in result.stdout


def test_alter_add_column_empty_table():
    """ALTER TABLE ADD COLUMN on empty table."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT)')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == "ALTER TABLE users ADD COLUMN email;\n"


def test_alter_add_integer_column():
    """ALTER TABLE ADD COLUMN with INTEGER type."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, age INTEGER)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice',30)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "ALTER TABLE users ADD COLUMN age;"
        assert "UPDATE users SET age=30 WHERE id=1;" in result.stdout


def test_alter_add_multiple_columns():
    """ALTER TABLE ADD COLUMN for multiple new columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO users VALUES(1,'Alice')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT, age INTEGER)')
        conn2.execute("INSERT INTO users VALUES(1,'Alice','alice@example.com',30)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert "ALTER TABLE users ADD COLUMN email;" in result.stdout
        assert "ALTER TABLE users ADD COLUMN age;" in result.stdout
        assert "UPDATE users SET email='alice@example.com', age=30 WHERE id=1;" in result.stdout


def test_alter_add_column_with_existing_data():
    """ALTER TABLE ADD COLUMN updates existing rows with new values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO products VALUES(1,'Widget'), (2,'Gadget'), (3,'Doohickey')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, price REAL)')
        conn2.execute("INSERT INTO products VALUES(1,'Widget',9.99), (2,'Gadget',19.99), (3,'Doohickey',29.99)")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 4
        assert lines[0] == "ALTER TABLE products ADD COLUMN price;"
        assert "UPDATE products SET price=9.99 WHERE id=1;" in result.stdout
        assert "UPDATE products SET price=19.99 WHERE id=2;" in result.stdout
        assert "UPDATE products SET price=29.99 WHERE id=3;" in result.stdout


def test_alter_add_blob_column():
    """ALTER TABLE ADD COLUMN with BLOB type."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = Path(tmpdir) / "db1.db"
        db2 = Path(tmpdir) / "db2.db"
        
        conn1 = sqlite3.connect(db1)
        conn1.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, name TEXT)')
        conn1.execute("INSERT INTO data VALUES(1,'test')")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute('CREATE TABLE data(id INTEGER PRIMARY KEY, name TEXT, content BLOB)')
        conn2.execute("INSERT INTO data VALUES(1,'test',X'0d0a')")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, str(db1), str(db2)], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "ALTER TABLE data ADD COLUMN content;"
        assert "UPDATE data SET content=x'0d0a' WHERE id=1;" in result.stdout
