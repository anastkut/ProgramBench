"""Tests for repository discovery from subdirectories."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_discovers_repo_from_subdirectory():
    """Discovers Git repository from subdirectories."""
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
        
        # Create a subdirectory
        subdir = os.path.join(tmpdir, "subdir")
        os.makedirs(subdir)
        
        # Run keifu from subdirectory - should find parent repo
        # Since it requires a TTY, it will fail with "No such device or address"
        # but NOT with "Git repository not found"
        result = subprocess.run(
            [EXE],
            cwd=subdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Should fail because of missing TTY, not because repo wasn't found
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_discovers_repo_from_nested_subdirectory():
    """Discovers Git repository from deeply nested subdirectories."""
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
        
        # Create nested subdirectories
        nested_dir = os.path.join(tmpdir, "a", "b", "c")
        os.makedirs(nested_dir)
        
        # Run keifu from nested subdirectory
        result = subprocess.run(
            [EXE],
            cwd=nested_dir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        # Should fail because of missing TTY, not because repo wasn't found
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_error_from_subdirectory_without_repo():
    """Shows error when run from subdirectory that has no parent repo."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a subdirectory but no git repo
        subdir = os.path.join(tmpdir, "subdir")
        os.makedirs(subdir)
        
        # Run keifu from subdirectory
        result = subprocess.run(
            [EXE],
            cwd=subdir,
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert result.stdout == ""
        assert "Error: Git repository not found. Please run inside a Git repository." in result.stderr
        assert "could not find repository at '.'" in result.stderr
