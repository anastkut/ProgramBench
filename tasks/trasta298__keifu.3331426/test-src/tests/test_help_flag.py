"""Tests for --help and -h flag behavior."""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_help_long_flag():
    """--help prints help message and exits with code 0."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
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
    """-h prints help message and exits with code 0."""
    result = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert len(lines) == 7
    assert lines[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    assert lines[2] == "Usage: executable"
    assert lines[4] == "Options:"
    assert lines[5] == "  -h, --help     Print help"
    assert lines[6] == "  -V, --version  Print version"


def test_help_output_identical():
    """--help and -h produce identical output."""
    result_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    result_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    # Assert on specific keifu content
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result_long.stdout
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result_short.stdout
    assert result_long.stdout == result_short.stdout
    assert result_long.returncode == result_short.returncode


def test_help_contains_usage_line():
    """Help output contains the Usage line."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "Usage: executable" in result.stdout


def test_help_contains_options_section():
    """Help output contains the Options section."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on a longer substring that includes the section header and an option
    assert "Options:\n  -h, --help     Print help" in result.stdout


def test_help_lists_help_option():
    """Help output lists the -h, --help option."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "  -h, --help     Print help" in result.stdout


def test_help_lists_version_option():
    """Help output lists the -V, --version option."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "  -V, --version  Print version" in result.stdout


def test_help_no_stderr_output():
    """Help flag produces no stderr output."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    # Also assert on stdout content to verify real program behavior
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout


def test_help_short_no_stderr_output():
    """-h flag produces no stderr output."""
    result = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    # Also assert on stdout content to verify real program behavior
    assert "A TUI tool to visualize Git commit graphs with branch genealogy" in result.stdout


def test_invalid_flag_suggests_help():
    """Invalid flag error suggests trying --help."""
    result = subprocess.run([EXE, "--invalid"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "For more information, try '--help'." in result.stderr


def test_invalid_flag_shows_usage():
    """Invalid flag error shows usage line."""
    result = subprocess.run([EXE, "--invalid"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "Usage: executable" in result.stderr


def test_invalid_flag_error_on_stderr():
    """Invalid flag error appears on stderr."""
    result = subprocess.run([EXE, "--unknown"], capture_output=True, text=True)
    assert result.returncode == 2
    # Assert on the full error message line (>15 chars)
    assert "unexpected argument '--unknown' found" in result.stderr


def test_help_takes_precedence_over_version():
    """When both --help and --version are given, --help takes precedence if first."""
    result = subprocess.run([EXE, "--help", "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Should show help, not version
    assert "Usage: executable" in result.stdout
    # Assert on a longer substring that includes the Options section
    assert "Options:\n  -h, --help     Print help" in result.stdout


def test_help_short_flag_identical_to_long():
    """-h and --help produce byte-for-byte identical output."""
    result_short = subprocess.run([EXE, "-h"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    # Assert on keifu-specific content first
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    lines_short = result_short.stdout.splitlines()
    lines_long = result_long.stdout.splitlines()
    assert len(lines_short) == 7
    assert len(lines_long) == 7
    assert lines_short[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    assert lines_long[0] == "A TUI tool to visualize Git commit graphs with branch genealogy"
    # Then verify they are identical
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr


def test_help_description_line():
    """Help output contains the description line."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    first_line = result.stdout.splitlines()[0]
    assert first_line == "A TUI tool to visualize Git commit graphs with branch genealogy"


def test_help_has_blank_line_after_description():
    """Help output has a blank line after the description."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    # Line 1 should be blank (after description)
    assert lines[1] == ""


def test_help_has_blank_line_after_usage():
    """Help output has a blank line after the usage line."""
    result = subprocess.run([EXE, "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    lines = result.stdout.splitlines()
    # Line 3 should be blank (after usage)
    assert lines[3] == ""
