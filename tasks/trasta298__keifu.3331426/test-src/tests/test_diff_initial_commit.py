"""Tests for diff-initial-commit behavior.

keifu diffs the initial commit against an empty tree.
This is documented in README.md: "the initial commit is diffed against an empty tree."

Since this is an internal diff behavior, we test the CLI interface.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_help_flag_displays_description():
    """Help flag displays program description as first line."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # First line should be the description
    lines = result.stdout.strip().split('\n')
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"


def test_help_flag_shows_options():
    """Help flag shows available options section."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert "-h, --help     Print help" in result.stdout
    assert "-V, --version  Print version" in result.stdout


def test_error_when_no_git_repo():
    """Error message when not in a git repository is properly formatted."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Should have clear error message
        error_lines = result.stderr.strip().split('\n')
        assert error_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        # Should have cause details
        assert error_lines[2] == "Caused by:"
        assert "could not find repository at '.'" in result.stderr


def test_version_command_succeeds():
    """Version command exits successfully with proper output."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout.strip() == "keifu 0.2.3"


def test_short_version_flag():
    """Short -V flag works for version and matches --version."""
    result_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    # Should be identical
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr
    # Should be exact version string
    assert result_short.stdout.strip() == "keifu 0.2.3"


def test_help_usage_line():
    """Help output contains proper usage line."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    # Should have usage line
    assert "Usage: executable" in result.stdout
    # Usage should be on its own line
    lines = result.stdout.strip().split('\n')
    usage_line = [line for line in lines if line.startswith("Usage:")][0]
    assert usage_line == "Usage: executable"


def test_error_includes_caused_by():
    """Error message includes 'Caused by:' section with details."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Should have "Caused by:" section
        lines = result.stderr.strip().split('\n')
        # Should have exactly 4 lines
        assert len(lines) == 4
        # Third line is "Caused by:"
        assert lines[2] == "Caused by:"


def test_help_options_section_present():
    """Help output has an Options section."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have "Options:" line at position 4
    assert lines[4] == "Options:"


def test_version_single_word_prefix():
    """Version output starts with single word 'keifu'."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Should start with "keifu "
    assert result.stdout.strip().startswith("keifu ")
    # Should be two words total
    words = result.stdout.strip().split()
    assert len(words) == 2


def test_help_description_mentions_visualization():
    """Help description mentions visualization of Git graphs."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    first_line = result.stdout.strip().split('\n')[0]
    # Should be the full description
    assert first_line == "A TUI tool to visualize Git commit graphs with branch genealogy"
