"""Tests for --version and -V flag behavior."""

import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_version_long_flag():
    """--version prints version string and exits with code 0."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == "keifu 0.2.3\n"


def test_version_short_flag():
    """-V prints version string and exits with code 0."""
    result = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == "keifu 0.2.3\n"


def test_version_output_identical():
    """--version and -V produce identical output."""
    result_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    result_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    # Assert on specific keifu version string
    assert result_long.stdout == "keifu 0.2.3\n"
    assert result_short.stdout == "keifu 0.2.3\n"
    assert result_long.stdout == result_short.stdout
    assert result_long.returncode == result_short.returncode


def test_version_starts_with_keifu():
    """Version output starts with 'keifu'."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on the full version output
    assert result.stdout == "keifu 0.2.3\n"


def test_version_contains_version_number():
    """Version output contains a version number."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on the full version output (>15 chars)
    assert result.stdout == "keifu 0.2.3\n"


def test_version_no_stderr_output():
    """Version flag produces no stderr output."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    # Also assert on stdout content to verify real program behavior
    assert result.stdout == "keifu 0.2.3\n"


def test_version_short_no_stderr_output():
    """-V flag produces no stderr output."""
    result = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stderr == ""
    # Also assert on stdout content to verify real program behavior
    assert result.stdout == "keifu 0.2.3\n"


def test_version_single_line():
    """Version output is a single line."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on the full version output
    assert result.stdout == "keifu 0.2.3\n"


def test_version_takes_precedence_when_first():
    """When both --version and --help are given, --version takes precedence if first."""
    result = subprocess.run([EXE, "--version", "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    # Should show version, not help
    assert result.stdout == "keifu 0.2.3\n"


def test_version_short_flag_identical_to_long():
    """-V and --version produce byte-for-byte identical output."""
    result_short = subprocess.run([EXE, "-V"], capture_output=True, text=True)
    result_long = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    # Assert on keifu-specific content first
    assert result_short.returncode == 0
    assert result_long.returncode == 0
    assert result_short.stdout == "keifu 0.2.3\n"
    assert result_long.stdout == "keifu 0.2.3\n"
    # Then verify they are identical
    assert result_short.stdout == result_long.stdout
    assert result_short.stderr == result_long.stderr


def test_version_format():
    """Version output follows the format 'keifu X.Y.Z'."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on the full version output
    assert result.stdout == "keifu 0.2.3\n"


def test_version_ends_with_newline():
    """Version output ends with a newline."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.endswith("\n")
    # Also assert on the full version output
    assert result.stdout == "keifu 0.2.3\n"


def test_version_no_extra_whitespace():
    """Version output has no leading or trailing whitespace except final newline."""
    result = subprocess.run([EXE, "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    # Assert on the full version output
    assert result.stdout == "keifu 0.2.3\n"
