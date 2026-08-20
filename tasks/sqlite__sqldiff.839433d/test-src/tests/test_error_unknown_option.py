"""Tests for error-unknown-option behavior family."""
import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_unknown_long_option():
    """Test that unknown long options produce an error message and exit code 1."""
    result = subprocess.run(
        [EXE, "--unknown-flag", "db1.db", "db2.db"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert lines[0] == '/workspace/executable: unknown option: --unknown-flag'
    assert lines[1] == '"/workspace/executable --help" for more help'


def test_unknown_short_option():
    """Test that unknown short options produce an error message and exit code 1."""
    result = subprocess.run(
        [EXE, "-x", "db1.db", "db2.db"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert lines[0] == '/workspace/executable: unknown option: -x'
    assert lines[1] == '"/workspace/executable --help" for more help'


def test_version_flag_unknown():
    """Test that --version is treated as an unknown option."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert lines[0] == '/workspace/executable: unknown option: --version'
    assert lines[1] == '"/workspace/executable --help" for more help'


def test_short_help_flag_unknown():
    """Test that -h is treated as an unknown option."""
    result = subprocess.run(
        [EXE, "-h"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert lines[0] == '/workspace/executable: unknown option: -h'
    assert lines[1] == '"/workspace/executable --help" for more help'


def test_unknown_option_with_equals():
    """Test that unknown options with equals sign produce an error."""
    result = subprocess.run(
        [EXE, "--unknown=value", "db1.db", "db2.db"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    assert '/workspace/executable: unknown option:' in result.stderr
    assert '--unknown=value' in result.stderr


def test_unknown_option_before_databases():
    """Test that unknown options are detected even when database arguments are present."""
    result = subprocess.run(
        [EXE, "--invalid-opt", "db1.db", "db2.db"],
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert len(lines) == 2
    assert lines[0] == '/workspace/executable: unknown option: --invalid-opt'
    assert lines[1] == '"/workspace/executable --help" for more help'
