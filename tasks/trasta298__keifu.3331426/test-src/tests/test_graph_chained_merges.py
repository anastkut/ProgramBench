"""Tests for chained merge graph rendering behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify error handling.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_error_exit_code_outside_repository():
    """Verify exit code 1 when run outside a git repository."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_help_exit_code_success():
    """Verify exit code 0 for help flag."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert len(lines) == 7
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"


def test_help_option_line_format():
    """Verify help option line formatting."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[5] == "  -h, --help     Print help"


def test_version_option_line_format():
    """Verify version option line formatting in help."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[6] == "  -V, --version  Print version"
