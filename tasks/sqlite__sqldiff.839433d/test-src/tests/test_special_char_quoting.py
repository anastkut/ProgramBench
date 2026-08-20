"""Tests for special character quoting in string literals."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_single_quote_doubled():
    """Single quotes in string literals are doubled."""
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
        conn2.execute("INSERT INTO users VALUES(2, \"Bob's\");")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(2,'Bob''s');\n"


def test_multiple_single_quotes():
    """Multiple single quotes are all doubled."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, \"It's Bob's day\");")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(1,'It''s Bob''s day');\n"


def test_update_with_single_quote():
    """UPDATE statement doubles single quotes."""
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
        conn2.execute("INSERT INTO users VALUES(1, \"O'Brien\");")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE users SET name='O''Brien' WHERE id=1;\n"




def test_backslash_in_string():
    """Handle backslash characters in strings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE paths(id INTEGER PRIMARY KEY, path TEXT);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE paths(id INTEGER PRIMARY KEY, path TEXT);")
        # In Python, \\\\ becomes \\ in the string, which is stored as \\ in SQLite
        conn2.execute("INSERT INTO paths VALUES(1, 'C:\\\\Users\\\\Bob');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        # Backslashes are doubled in the output
        assert "INSERT INTO paths(id,path) VALUES(1,'C:\\\\Users\\\\Bob');" in result.stdout


def test_double_quote_in_string():
    """Handle double quote characters in strings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE quotes(id INTEGER PRIMARY KEY, text TEXT);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE quotes(id INTEGER PRIMARY KEY, text TEXT);")
        conn2.execute('INSERT INTO quotes VALUES(1, \'He said "Hello"\');')
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert 'INSERT INTO quotes(id,text) VALUES(1,\'He said "Hello"\');' in result.stdout


def test_empty_string():
    """Handle empty strings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, '');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(1,'');\n"


def test_unicode_characters():
    """Handle Unicode characters in strings."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT);")
        conn2.execute("INSERT INTO users VALUES(1, 'Café');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO users(id,name) VALUES(1,'Café');\n"
