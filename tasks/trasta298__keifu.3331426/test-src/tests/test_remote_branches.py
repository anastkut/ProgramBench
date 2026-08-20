"""Tests for remote branch display behavior.

Remote branches are displayed in the commit graph alongside local branches.
Delete operations only work with local branches, not remote branches.

Since keifu is a TUI application that requires a terminal device, these tests verify
that the program correctly handles repositories with remote branches, but cannot
test the actual TUI display behavior.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repo_with_remote_branches_starts():
    """Program should start in a repository with remote branches."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create local repository
        repo_path = Path(tmpdir) / "repo"
        subprocess.run(["git", "clone", str(remote_path), str(repo_path)], check=True, capture_output=True)
        
        # Configure git
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit and push
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_multiple_remote_branches_starts():
    """Program should start in a repository with multiple remote branches."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create local repository
        repo_path = Path(tmpdir) / "repo"
        subprocess.run(["git", "clone", str(remote_path), str(repo_path)], check=True, capture_output=True)
        
        # Configure git
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit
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


def test_repo_with_remote_only_branch_starts():
    """Program should start in a repository with a remote-only branch (not checked out locally)."""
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
        
        # Create and push a remote-only branch
        subprocess.run(["git", "checkout", "-b", "remote-only"], cwd=repo1_path, check=True, capture_output=True)
        (repo1_path / "remote.txt").write_text("remote content\n")
        subprocess.run(["git", "add", "remote.txt"], cwd=repo1_path, check=True)
        subprocess.run(["git", "commit", "-m", "Remote commit"], cwd=repo1_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "remote-only"], cwd=repo1_path, check=True, capture_output=True)
        
        # Clone to a second repository (will have origin/remote-only but not local remote-only)
        repo2_path = Path(tmpdir) / "repo2"
        subprocess.run(["git", "clone", str(remote_path), str(repo2_path)], check=True, capture_output=True)
        
        # Run the program in repo2
        result = subprocess.run([EXE], cwd=repo2_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_diverged_remote_branch_starts():
    """Program should start in a repository where local and remote branches have diverged."""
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
        
        # Create local commit (not pushed)
        (repo_path / "local.txt").write_text("local content\n")
        subprocess.run(["git", "add", "local.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Local commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_multiple_remotes_starts():
    """Program should start in a repository with multiple remotes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create two bare repositories to act as remotes
        remote1_path = Path(tmpdir) / "remote1.git"
        remote2_path = Path(tmpdir) / "remote2.git"
        subprocess.run(["git", "init", "--bare", str(remote1_path)], check=True, capture_output=True)
        subprocess.run(["git", "init", "--bare", str(remote2_path)], check=True, capture_output=True)
        
        # Create local repository
        repo_path = Path(tmpdir) / "repo"
        subprocess.run(["git", "clone", str(remote1_path), str(repo_path)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Add second remote
        subprocess.run(["git", "remote", "add", "upstream", str(remote2_path)], cwd=repo_path, check=True)
        
        # Create and push initial commit
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_ahead_remote_branch_starts():
    """Program should start in a repository where remote branch is ahead of local."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create first local repository to push commits
        repo1_path = Path(tmpdir) / "repo1"
        subprocess.run(["git", "clone", str(remote_path), str(repo1_path)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo1_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo1_path, check=True)
        
        # Create and push initial commit
        (repo1_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo1_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo1_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo1_path, check=True, capture_output=True)
        
        # Clone to second repository
        repo2_path = Path(tmpdir) / "repo2"
        subprocess.run(["git", "clone", str(remote_path), str(repo2_path)], check=True, capture_output=True)
        
        # Push another commit from repo1
        (repo1_path / "file2.txt").write_text("more content\n")
        subprocess.run(["git", "add", "file2.txt"], cwd=repo1_path, check=True)
        subprocess.run(["git", "commit", "-m", "Second commit"], cwd=repo1_path, check=True, capture_output=True)
        subprocess.run(["git", "push", "origin", "master"], cwd=repo1_path, check=True, capture_output=True)
        
        # Fetch in repo2 (now origin/master is ahead of local master)
        subprocess.run(["git", "fetch"], cwd=repo2_path, check=True, capture_output=True)
        
        # Run the program in repo2
        result = subprocess.run([EXE], cwd=repo2_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_behind_remote_branch_starts():
    """Program should start in a repository where local branch is ahead of remote."""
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
        
        # Create local commit (not pushed, so local is ahead)
        (repo_path / "file2.txt").write_text("local content\n")
        subprocess.run(["git", "add", "file2.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Local commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_stale_remote_branch_starts():
    """Program should start in a repository with a stale remote branch (deleted on remote)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a bare repository to act as remote
        remote_path = Path(tmpdir) / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote_path)], check=True, capture_output=True)
        
        # Create first local repository
        repo1_path = Path(tmpdir) / "repo1"
        subprocess.run(["git", "clone", str(remote_path), str(repo1_path)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo1_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo1_path, check=True)
        
        # Create and push initial commit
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
        
        # Clone to second repository
        repo2_path = Path(tmpdir) / "repo2"
        subprocess.run(["git", "clone", str(remote_path), str(repo2_path)], check=True, capture_output=True)
        
        # Delete feature branch from remote (via repo1)
        subprocess.run(["git", "push", "origin", "--delete", "feature"], cwd=repo1_path, check=True, capture_output=True)
        
        # repo2 still has origin/feature in its cache (stale)
        # Run the program in repo2
        result = subprocess.run([EXE], cwd=repo2_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr
