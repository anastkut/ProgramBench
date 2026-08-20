"""Tests for rowid as implicit primary key."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_update_uses_rowid():
    """UPDATE statement uses rowid for table without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn1.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn1.execute("INSERT INTO logs VALUES('2023-01-02', 'Running');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn2.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn2.execute("INSERT INTO logs VALUES('2023-01-02', 'Modified');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE logs SET message='Modified' WHERE rowid=2;\n"


def test_delete_uses_rowid():
    """DELETE statement uses rowid for table without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn1.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn1.execute("INSERT INTO logs VALUES('2023-01-02', 'Running');")
        conn1.execute("INSERT INTO logs VALUES('2023-01-03', 'Stopped');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn2.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        # Skip the second row - this will cause an update and delete
        conn2.execute("INSERT INTO logs VALUES('2023-01-03', 'Stopped');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        # sqldiff updates row 2 to match row 3, then deletes row 3
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE logs SET timestamp='2023-01-03', message='Stopped' WHERE rowid=2;" in result.stdout
        assert "DELETE FROM logs WHERE rowid=3;" in result.stdout


def test_insert_includes_rowid():
    """INSERT statement includes rowid for table without explicit PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn1.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn2.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn2.execute("INSERT INTO logs VALUES('2023-01-02', 'Running');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO logs(rowid,timestamp,message) VALUES(2,'2023-01-02','Running');\n"


def test_rowid_with_multiple_columns():
    """Use rowid for table with multiple columns but no PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE events(date TEXT, time TEXT, event TEXT, severity INTEGER);")
        conn1.execute("INSERT INTO events VALUES('2023-01-01', '10:00', 'Login', 1);")
        conn1.execute("INSERT INTO events VALUES('2023-01-01', '11:00', 'Logout', 1);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE events(date TEXT, time TEXT, event TEXT, severity INTEGER);")
        conn2.execute("INSERT INTO events VALUES('2023-01-01', '10:00', 'Login', 1);")
        conn2.execute("INSERT INTO events VALUES('2023-01-01', '11:00', 'Logout', 2);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE events SET severity=2 WHERE rowid=2;\n"


def test_rowid_multiple_updates():
    """Handle multiple updates using rowid."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn1.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn1.execute("INSERT INTO logs VALUES('2023-01-02', 'Running');")
        conn1.execute("INSERT INTO logs VALUES('2023-01-03', 'Stopped');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE logs(timestamp TEXT, message TEXT);")
        conn2.execute("INSERT INTO logs VALUES('2023-01-01', 'Started');")
        conn2.execute("INSERT INTO logs VALUES('2023-01-02', 'Modified');")
        conn2.execute("INSERT INTO logs VALUES('2023-01-03', 'Changed');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE logs SET message='Modified' WHERE rowid=2;" in result.stdout
        assert "UPDATE logs SET message='Changed' WHERE rowid=3;" in result.stdout


def test_rowid_with_integer_column():
    """Use rowid even when table has INTEGER column that is not PRIMARY KEY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE items(item_id INTEGER, name TEXT);")
        conn1.execute("INSERT INTO items VALUES(100, 'Widget');")
        conn1.execute("INSERT INTO items VALUES(200, 'Gadget');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE items(item_id INTEGER, name TEXT);")
        conn2.execute("INSERT INTO items VALUES(100, 'Widget');")
        conn2.execute("INSERT INTO items VALUES(200, 'Gizmo');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE items SET name='Gizmo' WHERE rowid=2;\n"
