"""Tests for branch search behavior.

The branch search feature provides fuzzy search for branches via the '/' key,
with a dropdown UI showing matching results. Users can navigate results with
arrow keys or Ctrl+j/k, and jump to a selected branch with Enter.

Since keifu is a TUI application that requires a terminal device and keyboard input,
these tests verify that the program correctly handles repositories with multiple
branches (the precondition for search), but cannot test the actual search UI behavior.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repo_with_multiple_branches_for_search_starts():
    """Program should start in a repository with multiple branches (search precondition)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create multiple branches
        subprocess.run(["git", "branch", "feature-one"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-two"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "bugfix-123"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "develop"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_similarly_named_branches_starts():
    """Program should start in a repository with similarly named branches (fuzzy search scenario)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create branches with similar names (good for fuzzy search testing)
        subprocess.run(["git", "branch", "feature-auth"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-auth-login"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-auth-logout"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-authentication"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_single_branch_starts():
    """Program should start in a repository with a single branch (minimal search scenario)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit (only master/main branch)
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_many_branches_starts():
    """Program should start in a repository with many branches (stress test for search)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create many branches
        for i in range(20):
            subprocess.run(["git", "branch", f"branch-{i:02d}"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_special_characters_in_branch_names_starts():
    """Program should start in a repository with special characters in branch names."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create branches with special characters
        subprocess.run(["git", "branch", "feature/auth"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "bugfix/issue-123"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "release/v1.0.0"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "hotfix/critical_fix"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_numeric_branch_names_starts():
    """Program should start in a repository with numeric branch names."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create branches with numeric names
        subprocess.run(["git", "branch", "123"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "456-feature"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "v2.0"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_long_branch_names_starts():
    """Program should start in a repository with very long branch names."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create branches with long names
        long_name = "feature-with-a-very-long-descriptive-name-that-explains-everything"
        subprocess.run(["git", "branch", long_name], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "another-long-branch-name-for-testing-purposes"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_mixed_local_and_remote_branches_for_search_starts():
    """Program should start in a repository with both local and remote branches for search."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create local repository
        repo_path = Path(tmpdir) / "repo"
        subprocess.run(["git", "clone", str(remote_path), str(repo_path)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create and push initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Create local branches
        subprocess.run(["git", "branch", "local-feature"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "local-bugfix"], cwd=repo_path, check=True)
        
        # Create and push remote branches
        subprocess.run(["git", "checkout", "-b", "remote-feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "remote.txt").write_text("remote content\n")
        subprocess.run(["git", "add", "remote.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Remote feature"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "remote-feature"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr
