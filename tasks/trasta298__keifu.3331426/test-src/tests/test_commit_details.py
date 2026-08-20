"""Tests for commit details display behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify basic program behavior.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_usage_line_in_help():
    """Verify help contains usage line."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "Usage: executable" in result.stdout


def test_error_includes_cause_details():
    """Verify error output includes detailed cause information."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    stderr_lines = result.stderr.splitlines()
    assert len(stderr_lines) == 4
    assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
    assert stderr_lines[1] == ""
    assert stderr_lines[2] == "Caused by:"
    assert "could not find repository" in stderr_lines[3]


def test_help_blank_line_after_description():
    """Verify blank line after description in help output."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[1] == ""


def test_error_blank_line_before_caused_by():
    """Verify blank line before 'Caused by:' in error output."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    stderr_lines = result.stderr.splitlines()
    assert stderr_lines[1] == ""
