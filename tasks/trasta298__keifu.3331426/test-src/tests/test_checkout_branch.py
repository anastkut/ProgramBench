"""Tests for checkout branch behavior.

The checkout feature allows users to checkout a selected branch or commit by pressing Enter.
When checking out origin/xxx, it creates or updates a local branch. Upstream is set only when
creating a new branch. If the local branch exists but points to a different commit, it is
force-updated to match the remote.

Since keifu is a TUI application that requires a terminal device and keyboard input,
these tests verify that the program correctly handles repositories in various checkout
scenarios, but cannot test the actual checkout UI behavior.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repo_with_multiple_branches_to_checkout_starts():
    """Program should start in a repository with multiple branches available for checkout."""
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
        subprocess.run(["git", "branch", "develop"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_remote_branch_to_checkout_starts():
    """Program should start in a repository with remote branches available for checkout."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create first local repository to push branches
        repo1_path = Path(tmpdir) / "repo1"
        subprocess.run(["git", "clone", str(remote_path), str(repo1_path)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo1_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo1_path, check=True)
        
        # Create and push master
        (repo1_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo1_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo1_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo1_path, check=True, capture_output=True)
        
        # Create and push a feature branch
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo1_path, check=True, capture_output=True)
        (repo1_path / "feature.txt").write_text("feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo1_path, check=True)
        subprocess.run(["git", "commit", "-m", "Feature commit"], cwd=repo1_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "feature"], cwd=repo1_path, check=True, capture_output=True)
        
        # Clone to a second repository (will have origin/feature available for checkout)
        repo2_path = Path(tmpdir) / "repo2"
        subprocess.run(["git", "clone", str(remote_path), str(repo2_path)], check=True, capture_output=True)
        
        # Run the program in repo2
        result = subprocess.run([EXE], cwd=repo2_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_detached_head_starts():
    """Program should start in a repository with detached HEAD (checkout commit scenario)."""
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


def test_repo_with_diverged_local_and_remote_starts():
    """Program should start in a repository where local and remote branches have diverged (force-update scenario)."""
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
        
        # Create a feature branch and push
        subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "feature.txt").write_text("feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Feature commit"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Amend the commit (diverge from remote)
        (repo_path / "feature.txt").write_text("modified feature content\n")
        subprocess.run(["git", "add", "feature.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "--amend", "-m", "Modified feature commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_tag_to_checkout_starts():
    """Program should start in a repository with tags that can be checked out."""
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


def test_repo_with_annotated_tag_starts():
    """Program should start in a repository with annotated tags."""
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
        
        # Create an annotated tag
        subprocess.run(["git", "tag", "-a", "v1.0.0", "-m", "Release 1.0.0"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_merge_commit_to_checkout_starts():
    """Program should start in a repository with merge commits available for checkout."""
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


def test_repo_with_conflicting_branch_names_starts():
    """Program should start in a repository with local and remote branches having same name."""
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
        
        # Run the program (both local feature and origin/feature exist)
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_orphan_branch_starts():
    """Program should start in a repository with an orphan branch."""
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
        
        # Create an orphan branch with a separate history
        subprocess.run(["git", "checkout", "--orphan", "orphan"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "rm", "-rf", "."], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "orphan.txt").write_text("orphan content\n")
        subprocess.run(["git", "add", "orphan.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Orphan commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Switch back to master
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr
