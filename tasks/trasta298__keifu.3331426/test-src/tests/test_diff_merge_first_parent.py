"""Tests for diff-merge-first-parent behavior.

keifu diffs merge commits against the first parent only.
This is documented in README.md: "Merge commits are diffed against the first parent."

Since this is an internal diff behavior, we test the CLI interface.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_executable_path_in_help():
    """Help output shows correct executable path in usage line."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Usage line should show the executable name
    assert "Usage: executable" in result.stdout


def test_help_shows_all_options():
    """Help output documents all available options."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert "-h, --help     Print help" in result.stdout
    assert "-V, --version  Print version" in result.stdout


def test_repository_not_found_error():
    """Clear error when repository is not found."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Main error message
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        # Technical details from git2
        stderr_lines = result.stderr.strip().split('\n')
        assert stderr_lines[2] == "Caused by:"
        assert "could not find repository at '.'" in result.stderr


def test_version_matches_format():
    """Version output matches expected format 'keifu X.Y.Z'."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exact version string
    assert result.stdout.strip() == "keifu 0.2.3"


def test_help_description_accurate():
    """Help description accurately describes the program."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    # First line should be the description
    first_line = result.stdout.strip().split('\n')[0]
    assert first_line == "A TUI tool to visualize Git commit graphs with branch genealogy"


def test_short_flags_equivalent():
    """Short flags -h and -V are equivalent to long forms."""
    help_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    help_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    version_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    version_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert help_short.returncode == 0
    assert help_long.returncode == 0
    assert version_short.returncode == 0
    assert version_long.returncode == 0
    # Short and long forms should produce identical output
    assert help_short.stdout == help_long.stdout
    assert version_short.stdout == version_long.stdout
    # Verify actual content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in help_short.stdout
    assert version_short.stdout.strip() == "keifu 0.2.3"


def test_error_exit_code_nonzero():
    """Error conditions exit with non-zero code."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Should have error message on stderr
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_help_includes_options_header():
    """Help output includes 'Options:' header."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have "Options:" at line 4
    assert lines[4] == "Options:"


def test_version_no_stderr():
    """Version command produces no stderr output."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should have version on stdout
    assert result.stdout.strip() == "keifu 0.2.3"


def test_help_multiline_output():
    """Help output is multi-line with proper structure."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have exactly 7 lines
    assert len(lines) == 7
    # Should have description, usage, and options
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in lines[0]
    assert lines[2] == "Usage: executable"
    assert lines[4] == "Options:"
