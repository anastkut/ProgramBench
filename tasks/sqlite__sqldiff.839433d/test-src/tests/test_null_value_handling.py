"""Tests for NULL value handling."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_update_to_null():
    """UPDATE statement correctly sets column to NULL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn1.execute("INSERT INTO users VALUES(2, 'Bob');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn2.execute("INSERT INTO users VALUES(2, NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name=NULL WHERE id=2;\n"


def test_insert_with_null():
    """INSERT statement correctly includes NULL values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com');")
        conn2.execute("INSERT INTO users VALUES(2, 'Bob', NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name,email) VALUES(2,'Bob',NULL);\n"


def test_update_from_null():
    """UPDATE statement correctly changes NULL to a value."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn1.execute("INSERT INTO users VALUES(2, NULL);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn2.execute("INSERT INTO users VALUES(2, 'Bob');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Bob' WHERE id=2;\n"


def test_multiple_null_columns():
    """Handle multiple NULL columns in INSERT statement."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com', '555-1234');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com', '555-1234');")
        conn2.execute("INSERT INTO users VALUES(2, 'Bob', NULL, NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name,email,phone) VALUES(2,'Bob',NULL,NULL);\n"


def test_update_multiple_columns_with_null():
    """UPDATE statement sets multiple columns including NULL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice', 'alice@example.com');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, email TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Bob', NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='Bob', email=NULL WHERE id=1;\n"


def test_null_in_integer_column():
    """Handle NULL in INTEGER column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, price INTEGER);")
        conn1.execute("INSERT INTO products VALUES(1, 100);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, price INTEGER);")
        conn2.execute("INSERT INTO products VALUES(1, NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE products SET price=NULL WHERE id=1;\n"


def test_null_in_real_column():
    """Handle NULL in REAL column."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, price REAL);")
        conn1.execute("INSERT INTO products VALUES(1, 99.99);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, price REAL);")
        conn2.execute("INSERT INTO products VALUES(1, NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE products SET price=NULL WHERE id=1;\n"
