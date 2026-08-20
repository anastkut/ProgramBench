"""Tests for composite primary key handling."""
import os
import sqlite3
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_update_with_composite_pk():
    """UPDATE statement uses all composite primary key columns in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn1.execute("INSERT INTO orders VALUES(1, 101, 75.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn2.execute("INSERT INTO orders VALUES(1, 101, 80.0);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE orders SET amount=80.0 WHERE customer_id=1 AND order_id=101;\n"


def test_delete_with_composite_pk():
    """DELETE statement uses all composite primary key columns in WHERE clause."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn1.execute("INSERT INTO orders VALUES(1, 101, 75.0);")
        conn1.execute("INSERT INTO orders VALUES(2, 100, 100.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn2.execute("INSERT INTO orders VALUES(2, 100, 100.0);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "DELETE FROM orders WHERE customer_id=1 AND order_id=101;\n"


def test_insert_with_composite_pk():
    """INSERT statement includes all composite primary key columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn2.execute("INSERT INTO orders VALUES(2, 101, 75.0);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "INSERT INTO orders(customer_id,order_id,amount) VALUES(2,101,75.0);\n"


def test_composite_pk_three_columns():
    """Handle composite primary key with three columns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE sales(year INTEGER, month INTEGER, product_id INTEGER, revenue REAL, PRIMARY KEY(year, month, product_id)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO sales VALUES(2023, 1, 100, 1000.0);")
        conn1.execute("INSERT INTO sales VALUES(2023, 2, 100, 1500.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE sales(year INTEGER, month INTEGER, product_id INTEGER, revenue REAL, PRIMARY KEY(year, month, product_id)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO sales VALUES(2023, 1, 100, 1000.0);")
        conn2.execute("INSERT INTO sales VALUES(2023, 2, 100, 2000.0);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout == "UPDATE sales SET revenue=2000.0 WHERE year=2023 AND month=2 AND product_id=100;\n"


def test_composite_pk_with_text_columns():
    """Handle composite primary key with TEXT columns including reserved word."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE translations(lang TEXT, key TEXT, value TEXT, PRIMARY KEY(lang, key)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO translations VALUES('en', 'hello', 'Hello');")
        conn1.execute("INSERT INTO translations VALUES('es', 'hello', 'Hola');")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE translations(lang TEXT, key TEXT, value TEXT, PRIMARY KEY(lang, key)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO translations VALUES('en', 'hello', 'Hello');")
        conn2.execute("INSERT INTO translations VALUES('es', 'hello', 'Hola!');")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        # "key" is a reserved word and gets quoted with double quotes
        assert result.stdout == 'UPDATE translations SET value=\'Hola!\' WHERE lang=\'es\' AND "key"=\'hello\';\n'


def test_composite_pk_multiple_updates():
    """Handle multiple updates with composite primary key."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db1 = os.path.join(tmpdir, "db1.db")
        db2 = os.path.join(tmpdir, "db2.db")
        
        conn1 = sqlite3.connect(db1)
        conn1.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn1.execute("INSERT INTO orders VALUES(1, 100, 50.0);")
        conn1.execute("INSERT INTO orders VALUES(1, 101, 75.0);")
        conn1.execute("INSERT INTO orders VALUES(2, 100, 100.0);")
        conn1.commit()
        conn1.close()
        
        conn2 = sqlite3.connect(db2)
        conn2.execute("CREATE TABLE orders(customer_id INTEGER, order_id INTEGER, amount REAL, PRIMARY KEY(customer_id, order_id)) WITHOUT ROWID;")
        conn2.execute("INSERT INTO orders VALUES(1, 100, 55.0);")
        conn2.execute("INSERT INTO orders VALUES(1, 101, 80.0);")
        conn2.execute("INSERT INTO orders VALUES(2, 100, 100.0);")
        conn2.commit()
        conn2.close()
        
        result = subprocess.run([EXE, db1, db2], capture_output=True, text=True)
        assert result.returncode == 0
        lines = result.stdout.strip().split('\n')
        assert len(lines) == 2
        assert "UPDATE orders SET amount=55.0 WHERE customer_id=1 AND order_id=100;" in result.stdout
        assert "UPDATE orders SET amount=80.0 WHERE customer_id=1 AND order_id=101;" in result.stdout
