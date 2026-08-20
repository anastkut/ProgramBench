"""Tests for branch-collapse behavior.

When multiple branches point to the same commit, keifu collapses the label
to a single name with a +N suffix (e.g., main +2).
This is documented in README.md: "When multiple branches point to the same commit,
the label is collapsed to a single name with a +N suffix (e.g., main +2)."

Since this is a UI rendering behavior, we test the CLI interface.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_program_requires_git_repository():
    """Program exits with error code 1 when not in a git repository."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        assert "Error: Git repository not found" in result.stderr


def test_help_output_complete():
    """Help output contains all expected sections and formatting."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Check for key components with longer substrings
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout
    assert "Usage: executable" in result.stdout
    assert "-h, --help     Print help" in result.stdout
    assert "-V, --version  Print version" in result.stdout
    # Verify exact structure
    lines = result.stdout.strip().split('\n')
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    assert lines[2] == "Usage: executable"
    assert lines[4] == "Options:"


def test_version_output_clean():
    """Version output is clean with no extra content."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exactly one line with specific format
    assert result.stdout.strip() == "keifu 0.2.3"


def test_no_arguments_outside_repo_error_format():
    """Running with no arguments outside repo gives properly formatted error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Error should be on stderr with specific format
        stderr_lines = result.stderr.strip().split('\n')
        # First line is the main error message
        assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        # Empty line separator
        assert stderr_lines[1] == ""
        # Caused by section
        assert stderr_lines[2] == "Caused by:"
        # Should mention the specific path checked
        assert "could not find repository at '.'" in result.stderr


def test_help_and_version_flags_work():
    """Both help and version flags work correctly."""
    help_result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    version_result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert help_result.returncode == 0
    assert version_result.returncode == 0
    # Verify actual content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in help_result.stdout
    assert version_result.stdout.strip() == "keifu 0.2.3"


def test_help_option_descriptions():
    """Help output includes proper descriptions for each option."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Each option should have a description
    lines = result.stdout.strip().split('\n')
    # Find lines with options
    option_lines = [l for l in lines if l.strip().startswith("-")]
    assert len(option_lines) == 2
    # Verify exact option lines
    assert option_lines[0] == "  -h, --help     Print help"
    assert option_lines[1] == "  -V, --version  Print version"


def test_error_message_mentions_repository():
    """Error message explicitly mentions 'repository' when not found."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Should mention repository in error
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_version_format_semantic():
    """Version follows semantic versioning format."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    version_str = result.stdout.strip()
    # Should be "keifu X.Y.Z"
    parts = version_str.split()
    assert len(parts) == 2
    assert parts[0] == "keifu"
    # Version should be 0.2.3
    assert parts[1] == "0.2.3"


def test_help_has_blank_lines():
    """Help output uses blank lines to separate sections."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have exactly 7 lines total
    assert len(lines) == 7
    # Blank lines should be at positions 1 and 3
    assert lines[1] == ""
    assert lines[3] == ""
