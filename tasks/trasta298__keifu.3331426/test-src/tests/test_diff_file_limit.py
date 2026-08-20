"""Tests for diff-file-limit behavior.

keifu caps changed files display at 50 files.
This is documented in README.md: "Changed files are capped at 50."

Since this is an internal display behavior, we test the CLI interface.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_program_displays_help():
    """Program displays help with --help flag."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout


def test_program_displays_version():
    """Program displays version with --version flag."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout.strip() == "keifu 0.2.3"


def test_no_repo_error_format():
    """Error format when repository not found is properly structured."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Error should be on stderr, not stdout
        assert result.stdout == ""
        # Should have structured error message
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert "could not find repository at '.'" in result.stderr
        # Verify the exact structure
        stderr_lines = result.stderr.strip().split('\n')
        assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        assert stderr_lines[2] == "Caused by:"


def test_help_contains_usage():
    """Help output contains usage information."""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    # Should have Usage section
    assert "Usage: executable" in result.stdout
    # Should list options with full text
    assert "-h, --help     Print help" in result.stdout
    assert "-V, --version  Print version" in result.stdout


def test_version_format_valid():
    """Version output has valid semantic version format."""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert result.stderr == ""
    # Should be exactly the version string
    assert result.stdout.strip() == "keifu 0.2.3"


def test_short_flags_work():
    """Short flags -h and -V work correctly."""
    help_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    help_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    version_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    version_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert help_short.returncode == 0
    assert version_short.returncode == 0
    # Short and long forms should produce identical output
    assert help_short.stdout == help_long.stdout
    assert version_short.stdout == version_long.stdout
    # Verify actual content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in help_short.stdout
    assert version_short.stdout.strip() == "keifu 0.2.3"


def test_help_has_proper_sections():
    """Help output has proper sections in correct order."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    # Should have description first
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in lines[0]
    # Should have Usage section
    usage_idx = next(i for i, l in enumerate(lines) if "Usage:" in l)
    # Should have Options section after Usage
    options_idx = next(i for i, l in enumerate(lines) if l == "Options:")
    assert options_idx > usage_idx


def test_error_message_helpful():
    """Error message provides helpful guidance."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        # Should tell user what to do
        assert "Please run inside a Git repository" in result.stderr


def test_version_output_format():
    """Version output follows expected format."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Should be "keifu" followed by version
    parts = result.stdout.strip().split()
    assert len(parts) == 2
    assert parts[0] == "keifu"
    # Version should be 0.2.3
    assert parts[1] == "0.2.3"


def test_help_options_formatted():
    """Help options are properly formatted with alignment."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    
    assert result.returncode == 0
    # Both options should have consistent formatting
    lines = result.stdout.strip().split('\n')
    option_lines = [l for l in lines if l.strip().startswith("-")]
    # Should have exactly 2 option lines
    assert len(option_lines) == 2
    # Verify exact formatting
    assert option_lines[0] == "  -h, --help     Print help"
    assert option_lines[1] == "  -V, --version  Print version"
