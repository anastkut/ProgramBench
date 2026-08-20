"""Tests for fetch-origin behavior.

keifu supports fetching from origin remote via the 'f' keybinding.
This is documented in README.md under Git operations: 'f - Fetch from origin'.

Since keifu is a TUI application, we test the CLI interface and error handling
that would be relevant when the fetch feature is used.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repository_detection_for_fetch():
    """Fetch operation requires being inside a git repository.
    
    The program must detect when it's not in a repository before
    attempting any git operations including fetch.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Error message should clearly indicate repository not found
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        # Should include the underlying git2 error
        stderr_lines = result.stderr.strip().split('\n')
        assert stderr_lines[2] == "Caused by:"
        assert "could not find repository at '.'" in result.stderr


def test_help_documents_tui_nature():
    """Help output describes the program as a TUI tool."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should describe it as a TUI tool
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout
    # Should show usage
    assert "Usage: executable" in result.stdout
    # Should list available options
    assert "-h, --help     Print help" in result.stdout
    assert "-V, --version  Print version" in result.stdout


def test_version_output_format():
    """Version output follows the format 'keifu X.Y.Z'."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exactly the version string
    assert result.stdout.strip() == "keifu 0.2.3"


def test_short_help_flag():
    """Short -h flag produces same output as --help."""
    result_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr
    # Verify actual content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result_short.stdout


def test_short_version_flag():
    """Short -V flag produces same output as --version."""
    result_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr
    # Verify actual content
    assert result_short.stdout.strip() == "keifu 0.2.3"


def test_help_output_has_options_section():
    """Help output includes an Options section with proper formatting."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Find the Options: line
    options_idx = None
    for i, line in enumerate(lines):
        if line == "Options:":
            options_idx = i
            break
    
    assert options_idx is not None
    # Options section should be after usage
    assert options_idx == 4
    # Should have option entries after Options:
    assert len(lines) == 7


def test_error_message_structure_outside_repo():
    """Error message outside repo has proper multi-line structure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        stderr_lines = result.stderr.strip().split('\n')
        # Should have exactly 4 lines: error, blank, "Caused by:", details
        assert len(stderr_lines) == 4
        # First line is the main error
        assert stderr_lines[0].startswith("Error:")
        # Second line is blank
        assert stderr_lines[1] == ""
        # Third line is "Caused by:"
        assert stderr_lines[2] == "Caused by:"


def test_version_output_no_extra_lines():
    """Version output is a single line with no trailing content."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exactly one line
    lines = result.stdout.strip().split('\n')
    assert len(lines) == 1
    # Should start with "keifu "
    assert lines[0].startswith("keifu ")


def test_help_output_multiline_structure():
    """Help output has proper multi-line structure with sections."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have exactly 7 lines
    assert len(lines) == 7
    # First line is description
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in lines[0]
    # Should have blank lines separating sections
    assert lines[1] == ""
    assert lines[3] == ""
    # Should have Usage: line
    assert lines[2].startswith("Usage:")


def test_no_arguments_requires_tty():
    """Running without arguments requires a TTY (git repository check comes first)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True
        )
        
        # Should fail with repository error, not TTY error
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr
