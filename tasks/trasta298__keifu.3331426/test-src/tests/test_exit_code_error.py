"""
Tests for exit-code-error behavior family.

Verifies that keifu exits with code 1 when run outside a Git repository.
"""

import os
import subprocess
import tempfile


EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_exit_code_1_when_not_in_git_repo():
    """Exit with code 1 when run outside a git repository."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert "could not find repository at '.'" in result.stderr


def test_stderr_message_when_not_in_git_repo():
    """Verify the exact error message format when not in a git repository."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 4
        assert lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        assert lines[1] == ""
        assert lines[2] == "Caused by:"


def test_stdout_empty_when_not_in_git_repo():
    """Verify stdout is empty and stderr contains error when error occurs."""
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


def test_error_message_first_line():
    """Verify the first line of the error message is exact."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        first_line = result.stderr.split('\n')[0]
        assert first_line == "Error: Git repository not found. Please run inside a Git repository."


def test_error_contains_caused_by_section():
    """Verify the error includes a 'Caused by:' section with details."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "could not find repository at '.'" in result.stderr
        assert "class=Repository (6)" in result.stderr


def test_error_in_subdirectory_without_git():
    """Exit with code 1 when run in a subdirectory without git repository."""
    with tempfile.TemporaryDirectory() as tmpdir:
        subdir = os.path.join(tmpdir, "subdir")
        os.makedirs(subdir)
        result = subprocess.run(
            [EXE],
            cwd=subdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_error_message_structure():
    """Verify the complete structure of the error message."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        stderr_lines = result.stderr.strip().split('\n')
        assert len(stderr_lines) == 4
        # First line is the main error
        assert stderr_lines[0] == "Error: Git repository not found. Please run inside a Git repository."
        # Second line is blank
        assert stderr_lines[1] == ""
        # Third line starts with "Caused by:"
        assert stderr_lines[2] == "Caused by:"
        # Fourth line contains the detailed error
        assert "could not find repository at '.'" in stderr_lines[3]


def test_error_message_caused_by_indentation():
    """Verify the 'Caused by:' section has proper indentation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        stderr_lines = result.stderr.strip().split('\n')
        # The fourth line (index 3) should start with spaces (indentation)
        assert stderr_lines[3].startswith("    ")
        assert "could not find repository at '.'" in stderr_lines[3]


def test_error_code_not_found_in_message():
    """Verify the error message contains the NotFound error code."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "code=NotFound (-3)" in result.stderr


def test_no_output_on_stdout_when_error():
    """Ensure no output is written to stdout when an error occurs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert result.stdout == ""
        # Assert on the actual error content to distinguish from help-only
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_error_message_mentions_current_directory():
    """Verify the error message references the current directory ('.')."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "could not find repository at '.'" in result.stderr


def test_error_in_deeply_nested_directory():
    """Exit with code 1 when run in a deeply nested directory without git."""
    with tempfile.TemporaryDirectory() as tmpdir:
        deep_path = os.path.join(tmpdir, "a", "b", "c", "d")
        os.makedirs(deep_path)
        result = subprocess.run(
            [EXE],
            cwd=deep_path,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr


def test_error_message_complete_format():
    """Verify the complete error message matches expected format."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        assert result.returncode == 1
        # Check that stderr contains all expected components with longer substrings
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert "could not find repository" in result.stderr
        assert "class=Repository (6)" in result.stderr
        assert "code=NotFound (-3)" in result.stderr
