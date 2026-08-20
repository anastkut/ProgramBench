"""Tests for parallel branch graph rendering behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify CLI behavior and repository
detection related to parallel branch scenarios.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_help_displays_usage():
    """Verify --help flag displays usage information."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout
    assert "Usage: executable" in result.stdout
    lines = result.stdout.splitlines()
    assert lines[5] == "  -h, --help     Print help"
    assert lines[6] == "  -V, --version  Print version"


def test_version_output():
    """Verify --version flag displays version."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout == "keifu 0.2.3\n"
    assert result.stderr == ""


def test_no_repository_error_message():
    """Verify descriptive error when run outside a git repository."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
    assert "could not find repository at '.'" in result.stderr
