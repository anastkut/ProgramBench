"""Tests for branch label display behavior.

Since keifu is a TUI application requiring a terminal, direct graph output
testing is not possible. These tests verify documented behavior.
"""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_help_describes_git_visualization():
    """Verify help text describes Git commit graph visualization."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout


def test_repository_error_full_message():
    """Verify complete error message when not in a Git repository."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_help_options_section_header():
    """Verify Options section header in help output."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[4] == "Options:"


def test_error_message_first_line():
    """Verify first line of error message when not in repository."""
    result = subprocess.run(
        [EXE],
        cwd="/tmp",
        capture_output=True,
        text=True
    )
    assert result.returncode == 1
    stderr_lines = result.stderr.splitlines()
    assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
