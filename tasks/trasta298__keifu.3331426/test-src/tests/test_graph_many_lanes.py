"""Tests for many-lane graph rendering behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify CLI behavior.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_short_help_flag():
    """Verify -h short flag displays help."""
    result = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout
    lines = result.stdout.splitlines()
    assert lines[4] == "Options:"


def test_short_version_flag():
    """Verify -V short flag displays version."""
    result = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == "keifu 0.2.3\n"


def test_invalid_flag_error():
    """Verify error message for invalid flag."""
    result = subprocess.run([EXE, "--invalid"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "error: unexpected argument '--invalid' found" in result.stderr
    assert "For more information, try '--help'." in result.stderr


def test_unexpected_argument_error():
    """Verify error message for unexpected positional argument."""
    result = subprocess.run([EXE, "extra-arg"], capture_output=True, text=True)
    assert result.returncode == 2
    stderr_lines = result.stderr.splitlines()
    assert len(stderr_lines) == 5
    assert stderr_lines[0] == "error: unexpected argument 'extra-arg' found"
    assert stderr_lines[2] == "Usage: executable"
