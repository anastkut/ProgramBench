"""Tests for BLOB data handling."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_insert_blob_hex_notation():
    """INSERT statement outputs BLOB data using x'hexadecimal' notation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.execute("INSERT INTO files VALUES(1, ?);", (b'\x01\x02\x03',))
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, ?);", (b'\x01\x02\x03',))
        conn2.execute("INSERT INTO files VALUES(2, ?);", (b'\xff\xfe\xfd',))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO files(id,data) VALUES(2,x'fffefd');\n"


def test_update_blob_hex_notation():
    """UPDATE statement outputs BLOB data using x'hexadecimal' notation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.execute("INSERT INTO files VALUES(1, ?);", (b'\x01\x02\x03',))
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, ?);", (b'\xaa\xbb\xcc',))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE files SET data=x'aabbcc' WHERE id=1;\n"


def test_blob_with_zero_bytes():
    """Handle BLOB containing zero bytes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, ?);", (b'\x00\x00\x00',))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO files(id,data) VALUES(1,x'000000');\n"


def test_blob_empty():
    """Handle empty BLOB."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, ?);", (b'',))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO files(id,data) VALUES(1,X'');\n"


def test_blob_long_data():
    """Handle longer BLOB data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        blob_data = bytes(range(256))
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, ?);", (blob_data,))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        expected_hex = ''.join(f'{b:02x}' for b in blob_data)
        assert f"INSERT INTO files(id,data) VALUES(1,x'{expected_hex}');\n" == result.stdout


def test_blob_with_text_column():
    """Handle BLOB alongside TEXT columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, name TEXT, data BLOB);")
        conn1.execute("INSERT INTO files VALUES(1, 'file1.bin', ?);", (b'\x01\x02',))
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, name TEXT, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, 'file1.bin', ?);", (b'\x01\x02',))
        conn2.execute("INSERT INTO files VALUES(2, 'file2.bin', ?);", (b'\xde\xad\xbe\xef',))
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO files(id,name,data) VALUES(2,'file2.bin',x'deadbeef');\n"


def test_blob_update_to_null():
    """Handle UPDATE changing BLOB to NULL."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn1.execute("INSERT INTO files VALUES(1, ?);", (b'\x01\x02\x03',))
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE files(id INTEGER PRIMARY KEY, data BLOB);")
        conn2.execute("INSERT INTO files VALUES(1, NULL);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE files SET data=NULL WHERE id=1;\n"
