"""Tests for hotfix pattern graph rendering behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify basic CLI functionality.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_version_format():
    """Verify version output format."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert len(lines) == 1
    assert lines[0] == "keifu 0.2.3"


def test_help_documents_version_option():
    """Verify help text documents the version option."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "-V, --version  Print version" in result.stdout


def test_help_first_line_description():
    """Verify first line of help is the description."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"


def test_help_usage_line():
    """Verify usage line in help output."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[2] == "Usage: executable"
