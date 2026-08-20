"""Tests for repository detection behavior."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_error_when_not_in_git_repo():
    """Running outside a git repository produces error message and exits with code 1."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert "could not find repository at '.'" in result.stderr


def test_help_flag():
    """Display help message with --help flag."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert len(lines) == 7
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    assert lines[2] == "Usage: executable"
    assert lines[4] == "Options:"
    assert lines[5] == "  -h, --help     Print help"
    assert lines[6] == "  -V, --version  Print version"


def test_help_short_flag():
    """Display help message with -h short flag."""
    result = subprocess.run(
        [EXE, "-h"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert len(lines) == 7
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    assert lines[2] == "Usage: executable"


def test_version_flag():
    """Display version with --version flag."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == "keifu 0.2.3\n"


def test_version_short_flag():
    """Display version with -V short flag."""
    result = subprocess.run(
        [EXE, "-V"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == "keifu 0.2.3\n"


def test_tui_requires_terminal():
    """TUI fails with error when stdin is not a TTY."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository
        subprocess.run(
            ["git", "init"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "config", "user.name", "Test User"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create an initial commit
        test_file = os.path.join(tmpdir, "test.txt")
        with open(test_file, "w") as f:
            f.write("test\n")
        subprocess.run(
            ["git", "add", "test.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "Initial commit"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Run keifu without a TTY
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        assert "No such device or address (os error 6)" in result.stderr
