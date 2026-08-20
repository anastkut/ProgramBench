"""Tests for create branch behavior.

The create branch feature allows users to create a new branch at the selected commit
by pressing 'b'. This opens a dialog to enter the branch name.

Since keifu is a TUI application that requires a terminal device and keyboard input,
these tests verify that the program correctly handles repositories in various scenarios
where branch creation would be used, but cannot test the actual create branch UI behavior.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repo_ready_for_branch_creation_starts():
    """Program should start in a repository where branch creation is possible."""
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
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_multiple_commits_for_branch_creation_starts():
    """Program should start in a repository with multiple commits (branch from any commit scenario)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create multiple commits
        for i in range(5):
            (repo_path / f"file{i}.txt").write_text(f"content {i}\n")
            subprocess.run(["git", "add", f"file{i}.txt"], cwd=repo_path, check=True)
            subprocess.run(["git", "commit", "-m", f"Commit {i}"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_existing_branches_for_new_branch_starts():
    """Program should start in a repository with existing branches (create additional branch scenario)."""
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
        
        # Create existing branches
        subprocess.run(["git", "branch", "develop"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_merge_commit_for_branch_creation_starts():
    """Program should start in a repository with merge commits (branch from merge commit scenario)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit on master
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create a feature branch and commit
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "feature.txt").write_text("feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Feature commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Switch back to master and merge
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "merge", "feature", "--no-ff", "-m", "Merge feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_detached_head_for_branch_creation_starts():
    """Program should start in a repository with detached HEAD (create branch from detached state)."""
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
        
        # Create another commit
        (repo_path / "file2.txt").write_text("more content\n")
        subprocess.run(["git", "add", "file2.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Second commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Get the first commit hash and checkout (detached HEAD)
        result = subprocess.run(["git", "rev-parse", "HEAD~1"], cwd=repo_path, check=True, capture_output=True, text=True)
        first_commit = result.stdout.strip()
        subprocess.run(["git", "checkout", first_commit], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_tag_for_branch_creation_starts():
    """Program should start in a repository with tags (create branch from tag scenario)."""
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
        
        # Create a tag
        subprocess.run(["git", "tag", "v1.0.0"], cwd=repo_path, check=True)
        
        # Create another commit
        (repo_path / "file2.txt").write_text("more content\n")
        subprocess.run(["git", "add", "file2.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Second commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_complex_history_for_branch_creation_starts():
    """Program should start in a repository with complex branching history."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit on master
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create feature branch
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "feature.txt").write_text("feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Feature commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Create develop branch from master
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "-b", "develop"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "develop.txt").write_text("develop content\n")
        subprocess.run(["git", "add", "develop.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Develop commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Merge feature into develop
        subprocess.run(["git", "merge", "feature", "--no-ff", "-m", "Merge feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_remote_commit_for_branch_creation_starts():
    """Program should start in a repository where branch can be created from remote commit."""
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
        
        # Create and push a feature branch
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "feature.txt").write_text("feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Feature commit"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Switch back to master
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr
