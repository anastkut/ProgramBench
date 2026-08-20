"""Tests for CREATE INDEX statement generation."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_create_single_column_index():
    """Output CREATE INDEX for single-column index added in DB2."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice');")
        conn2.execute("CREATE INDEX idx_name ON users(name);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "CREATE INDEX idx_name ON users(name);\n"


def test_create_multi_column_index():
    """Output CREATE INDEX for multi-column index added in DB2."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, category TEXT, price REAL);")
        conn1.execute("INSERT INTO products VALUES(1, 'books', 10.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE products(id INTEGER PRIMARY KEY, category TEXT, price REAL);")
        conn2.execute("INSERT INTO products VALUES(1, 'books', 10.0);")
        conn2.execute("CREATE INDEX idx_cat_price ON products(category, price);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "CREATE INDEX idx_cat_price ON products(category, price);\n"


def test_create_multiple_indexes():
    """Output multiple CREATE INDEX statements when multiple indexes added."""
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
        conn2.execute("CREATE INDEX idx_name ON users(name);")
        conn2.execute("CREATE INDEX idx_email ON users(email);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "CREATE INDEX idx_name ON users(name);" in result.stdout
        assert "CREATE INDEX idx_email ON users(email);" in result.stdout


def test_create_unique_index():
    """Output CREATE UNIQUE INDEX for unique index added in DB2."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT);")
        conn1.execute("INSERT INTO users VALUES(1, 'alice@example.com');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'alice@example.com');")
        conn2.execute("CREATE UNIQUE INDEX idx_email ON users(email);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "CREATE UNIQUE INDEX idx_email ON users(email);\n"




def test_create_index_with_where_clause():
    """Output CREATE INDEX with WHERE clause for partial index."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, active INTEGER);")
        conn1.execute("INSERT INTO users VALUES(1, 'Alice', 1);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, active INTEGER);")
        conn2.execute("INSERT INTO users VALUES(1, 'Alice', 1);")
        conn2.execute("CREATE INDEX idx_active_name ON users(name) WHERE active=1;")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert "CREATE INDEX idx_active_name ON users(name) WHERE active=1;" in result.stdout
