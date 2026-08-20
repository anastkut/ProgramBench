"""Tests for delete branch behavior.

The delete branch feature allows users to delete local branches by pressing 'd'.
Delete operations only work with local branches, not remote branches. The current
HEAD branch cannot be deleted.

Since keifu is a TUI application that requires a terminal device and keyboard input,
these tests verify that the program correctly handles repositories in various scenarios
where branch deletion would be used, but cannot test the actual delete branch UI behavior.
"""

import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_repo_with_deletable_local_branches_starts():
    """Program should start in a repository with local branches that can be deleted."""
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
        
        # Create multiple local branches (not on HEAD)
        subprocess.run(["git", "branch", "feature-one"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-two"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "old-branch"], cwd=repo_path, check=True)
        
        # Run the program (on master, so other branches can be deleted)
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_remote_branches_cannot_delete_starts():
    """Program should start in a repository with remote branches (which cannot be deleted via 'd')."""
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


def test_repo_with_only_head_branch_starts():
    """Program should start in a repository with only the HEAD branch (no branches to delete)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo_path = Path(tmpdir) / "repo"
        repo_path.mkdir()
        
        # Initialize git repo
        subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_path, check=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_path, check=True)
        
        # Create initial commit (only master/main branch exists)
        (repo_path / "file.txt").write_text("initial content\n")
        subprocess.run(["git", "add", "file.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_merged_and_unmerged_branches_starts():
    """Program should start in a repository with both merged and unmerged branches."""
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
        
        # Create a merged branch
        subprocess.run(["git", "checkout", "-b", "merged-feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "merged.txt").write_text("merged content\n")
        subprocess.run(["git", "add", "merged.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Merged feature"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "merge", "merged-feature", "--no-ff", "-m", "Merge merged-feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Create an unmerged branch
        subprocess.run(["git", "checkout", "-b", "unmerged-feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "unmerged.txt").write_text("unmerged content\n")
        subprocess.run(["git", "add", "unmerged.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Unmerged feature"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_current_branch_cannot_delete_starts():
    """Program should start in a repository where current branch (HEAD) cannot be deleted."""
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
        
        # Create another branch but stay on master
        subprocess.run(["git", "branch", "other"], cwd=repo_path, check=True)
        
        # Run the program (on master, which is HEAD and cannot be deleted)
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_detached_head_for_deletion_starts():
    """Program should start in a repository with detached HEAD (all branches can be deleted)."""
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
        
        # Create branches
        subprocess.run(["git", "branch", "feature"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "develop"], cwd=repo_path, check=True)
        
        # Checkout a commit directly (detached HEAD)
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_path, check=True, capture_output=True, text=True)
        commit_hash = result.stdout.strip()
        subprocess.run(["git", "checkout", commit_hash], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_stale_branches_starts():
    """Program should start in a repository with stale branches (old, inactive branches)."""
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
        
        # Create old feature branch
        subprocess.run(["git", "checkout", "-b", "old-feature"], cwd=repo_path, check=True, capture_output=True)
        (repo_path / "old.txt").write_text("old content\n")
        subprocess.run(["git", "add", "old.txt"], cwd=repo_path, check=True)
        subprocess.run(["git", "commit", "-m", "Old feature"], cwd=repo_path, check=True, capture_output=True)
        
        # Switch back to master and create more commits
        subprocess.run(["git", "checkout", "master"], cwd=repo_path, check=True, capture_output=True)
        for i in range(3):
            (repo_path / f"new{i}.txt").write_text(f"new content {i}\n")
            subprocess.run(["git", "add", f"new{i}.txt"], cwd=repo_path, check=True)
            subprocess.run(["git", "commit", "-m", f"New commit {i}"], cwd=repo_path, check=True, capture_output=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_multiple_local_branches_same_commit_starts():
    """Program should start in a repository with multiple local branches pointing to same commit."""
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
        
        # Create multiple branches at the same commit
        subprocess.run(["git", "branch", "branch-a"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "branch-b"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "branch-c"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_repo_with_protected_branch_pattern_starts():
    """Program should start in a repository with branches that might be protected (e.g., main, master)."""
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
        
        # Create main branch (common protected branch name)
        subprocess.run(["git", "branch", "main"], cwd=repo_path, check=True)
        
        # Create develop branch
        subprocess.run(["git", "branch", "develop"], cwd=repo_path, check=True)
        
        # Create feature branches
        subprocess.run(["git", "branch", "feature-1"], cwd=repo_path, check=True)
        subprocess.run(["git", "branch", "feature-2"], cwd=repo_path, check=True)
        
        # Run the program
        result = subprocess.run([EXE], cwd=repo_path, capture_output=True, text=True)
        
        # Should fail with TTY error, not repository error
        assert result.returncode == 1
        assert "No such device or address" in result.stderr
        assert "Git repository not found" not in result.stderr
