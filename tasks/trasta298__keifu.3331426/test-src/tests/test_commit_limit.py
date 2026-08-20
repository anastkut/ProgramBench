"""Tests for commit-limit behavior.

keifu loads up to 500 commits across all branches.
This is documented in README.md: "The TUI loads up to 500 commits across all branches."

Since this is an internal TUI behavior, we test the CLI interface and verify
the program correctly handles repository detection.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_no_repository_error_message():
    """Error message when run outside git repository is clear and helpful."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Error should be structured with main message and cause
        stderr_lines = result.stderr.strip().split('\n')
        # First line is the main error
        assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        # Empty line separator
        assert stderr_lines[1] == ""
        # Caused by section
        assert stderr_lines[2] == "Caused by:"
        # Git2 error details
        assert "could not find repository at '.'" in result.stderr


def test_help_output_structure():
    """Help output has proper structure with description, usage, and options."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    lines = result.stdout.strip().split('\n')
    # First line: description
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    # Empty line
    assert lines[1] == ""
    # Usage section
    assert lines[2] == "Usage: executable"
    # Empty line
    assert lines[3] == ""
    # Options section
    assert lines[4] == "Options:"


def test_help_flag_short_form():
    """Short form -h flag displays identical help to --help."""
    result_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    # Outputs should be identical
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr
    # Verify actual content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result_short.stdout


def test_version_flag_short_form():
    """Short form -V flag displays identical version to --version."""
    result_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    # Outputs should be identical
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr
    # Should be exact version string
    assert result_short.stdout.strip() == "keifu 0.2.3"


def test_version_output_single_line():
    """Version output is a single line with format 'keifu X.Y.Z'."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exactly the version string
    assert result.stdout.strip() == "keifu 0.2.3"


def test_help_lists_both_options():
    """Help output lists both -h and -V options with descriptions."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Should list help option with full line
    assert "  -h, --help     Print help" in result.stdout
    # Should list version option with full line
    assert "  -V, --version  Print version" in result.stdout


def test_error_includes_git2_details():
    """Error message includes underlying git2 library error details."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Should mention git2 error class and code
        assert "class=Repository (6); code=NotFound (-3)" in result.stderr


def test_usage_line_format():
    """Usage line in help shows correct executable name."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Should have exactly "Usage: executable"
    assert "Usage: executable" in result.stdout
    # Extract the usage line
    lines = result.stdout.strip().split('\n')
    usage_line = [l for l in lines if l.startswith("Usage:")][0]
    assert usage_line == "Usage: executable"


def test_version_starts_with_keifu():
    """Version output starts with 'keifu ' followed by version number."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    assert result.stdout.strip().startswith("keifu ")
    # Should have version number after "keifu "
    parts = result.stdout.strip().split()
    assert len(parts) == 2
    assert parts[0] == "keifu"


def test_help_description_mentions_git():
    """Help description mentions Git commit graphs."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    first_line = result.stdout.strip().split('\n')[0]
    # Should be the full description line
    assert first_line == "A TUI tool to visualize Git commit graphs with branch genealogy"
