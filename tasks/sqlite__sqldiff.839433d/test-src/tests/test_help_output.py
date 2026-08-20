"""Tests for help-output behavior family."""
import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_help_flag_exit_code():
    """Test that --help exits with code 0 and produces help output."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 0
    assert "Usage: /workspace/executable [options] DB1 DB2" in result.stdout
    assert "Output SQL text that would transform DB1 into DB2." in result.stdout


def test_help_flag_usage_line():
    """Test that --help displays the usage line."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    lines = result.stdout.splitlines()
    assert len(lines) == 13
    assert lines[0] == "Usage: /workspace/executable [options] DB1 DB2"


def test_help_flag_description():
    """Test that --help displays the description line."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    lines = result.stdout.splitlines()
    assert len(lines) == 13
    assert lines[1] == "Output SQL text that would transform DB1 into DB2."


def test_help_flag_options_header():
    """Test that --help displays the Options header."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    lines = result.stdout.splitlines()
    assert len(lines) == 13
    assert lines[2] == "Options:"


def test_help_flag_changeset_option():
    """Test that --help displays the --changeset option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --changeset FILE      Write a CHANGESET into FILE" in result.stdout


def test_help_flag_lib_option():
    """Test that --help displays the -L/--lib option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  -L|--lib LIBRARY      Load an SQLite extension library" in result.stdout


def test_help_flag_primarykey_option():
    """Test that --help displays the --primarykey option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --primarykey          Use schema-defined PRIMARY KEYs" in result.stdout


def test_help_flag_rbu_option():
    """Test that --help displays the --rbu option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --rbu                 Output SQL to create/populate RBU table(s)" in result.stdout


def test_help_flag_schema_option():
    """Test that --help displays the --schema option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --schema              Show only differences in the schema" in result.stdout


def test_help_flag_summary_option():
    """Test that --help displays the --summary option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --summary             Show only a summary of the differences" in result.stdout


def test_help_flag_table_option():
    """Test that --help displays the --table option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --table TAB           Show only differences in table TAB" in result.stdout


def test_help_flag_transaction_option():
    """Test that --help displays the --transaction option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --transaction         Show SQL output inside a transaction" in result.stdout


def test_help_flag_vtab_option():
    """Test that --help displays the --vtab option."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "  --vtab                Handle fts3, fts4, fts5 and rtree tables" in result.stdout


def test_help_flag_reference_url():
    """Test that --help displays the reference URL."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert "See https://sqlite.org/sqldiff.html for detailed explanation." in result.stdout


def test_help_flag_no_stderr():
    """Test that --help produces no stderr output and outputs to stdout."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    assert result.stderr == ""
    assert "Usage: /workspace/executable [options] DB1 DB2" in result.stdout
    assert "Output SQL text that would transform DB1 into DB2." in result.stdout


def test_help_flag_complete_output():
    """Test the complete help output structure."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    expected = """Usage: /workspace/executable [options] DB1 DB2
Output SQL text that would transform DB1 into DB2.
Options:
  --changeset FILE      Write a CHANGESET into FILE
  -L|--lib LIBRARY      Load an SQLite extension library
  --primarykey          Use schema-defined PRIMARY KEYs
  --rbu                 Output SQL to create/populate RBU table(s)
  --schema              Show only differences in the schema
  --summary             Show only a summary of the differences
  --table TAB           Show only differences in table TAB
  --transaction         Show SQL output inside a transaction
  --vtab                Handle fts3, fts4, fts5 and rtree tables
See https://sqlite.org/sqldiff.html for detailed explanation.
"""
    assert result.stdout == expected
