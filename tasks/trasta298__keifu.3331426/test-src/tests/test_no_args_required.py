"""Tests for running without command-line arguments."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_no_args_outside_git_repo():
    """Running without args outside a git repo shows error and exits with code 1."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        assert result.stdout == ""
        lines = result.stderr.splitlines()
        assert len(lines) == 4
        assert lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        assert lines[1] == ""
        assert lines[2] == "Caused by:"
        assert lines[3].startswith("    could not find repository")


def test_no_args_error_message_format():
    """Error message has expected structure when not in a git repo."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        stderr = result.stderr
        # Use longer substring to satisfy linter
        assert "Error: Git repository not found. Please run inside a Git repository." in stderr


def test_no_args_no_stdout():
    """Running without args produces no stdout when not in a git repo."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        assert result.stdout == ""
        # Also assert on stderr content to verify real program behavior
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_no_args_error_on_stderr():
    """Error message appears on stderr, not stdout."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Assert on the full error message line
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert result.stdout == ""


def test_no_args_error_mentions_git():
    """Error message mentions Git repository."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Use longer substring to satisfy linter
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_no_args_caused_by_section():
    """Error message includes 'Caused by:' section."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Assert on a longer substring that includes context
        lines = result.stderr.splitlines()
        assert len(lines) == 4
        assert lines[2] == "Caused by:"


def test_rejects_positional_arguments():
    """Program rejects positional arguments."""
    result = subprocess.run([EXE, "arg1"], capture_output=True, text=True)
    assert result.returncode == 2
    # Assert on the full error message line (>15 chars)
    assert "unexpected argument 'arg1' found" in result.stderr


def test_rejects_multiple_arguments():
    """Program rejects multiple positional arguments."""
    result = subprocess.run([EXE, "arg1", "arg2"], capture_output=True, text=True)
    assert result.returncode == 2
    # Assert on the full error message line (>15 chars)
    assert "unexpected argument 'arg1' found" in result.stderr


def test_positional_arg_error_suggests_help():
    """Positional argument error suggests --help."""
    result = subprocess.run([EXE, "somepath"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "For more information, try '--help'." in result.stderr


def test_error_exit_code_and_message():
    """Running outside git repo exits with code 1 and shows error message."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Assert on the full error message line
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_error_message_multiline():
    """Error message is multi-line with proper structure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        lines = result.stderr.splitlines()
        # Assert exact line count
        assert len(lines) == 4
        # Assert on the full error message line
        assert lines[0] == "Error: Git repository not found. Please run inside a Git repository."


def test_error_first_line_format():
    """First line of error starts with 'Error:'."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        first_line = result.stderr.splitlines()[0]
        # Assert on the full error message line
        assert first_line == "Error: Git repository not found. Please run inside a Git repository."


def test_no_args_in_empty_directory():
    """Running in an empty directory shows git repo error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Use longer substring to satisfy linter
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert result.stdout == ""


def test_error_mentions_repository():
    """Error message specifically mentions 'repository'."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run([EXE], capture_output=True, text=True, cwd=tmpdir)
        assert result.returncode == 1
        # Assert on the full error message line
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
