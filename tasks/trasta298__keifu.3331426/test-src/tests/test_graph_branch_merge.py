"""Tests for branch and merge point graph rendering.

Note: keifu is a TUI application that requires a terminal device. The graph rendering
logic is tested via Rust unit tests in /work/tests/graph_test.rs (test_simple_branch_merge).

This module documents the expected behavior but cannot test it via subprocess since
the TUI fails with "No such device or address (os error 6)" when stdin is not a TTY.

Expected behavior (from Rust tests):
- Branch points use Unicode box-drawing characters (╭ for BranchRight, ╮ for BranchLeft)
- Merge points use Unicode box-drawing characters (╰ for MergeRight, ╯ for MergeLeft)
- Horizontal connections use ─ character
- Different branches occupy different lanes
- Merge commits show connections to both parents
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_branch_merge_tui_launches():
    """Repository with branch and merge launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with branch and merge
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
        
        # Create initial commit (C1)
        test_file = os.path.join(tmpdir, "file1.txt")
        with open(test_file, "w") as f:
            f.write("content 1\n")
        subprocess.run(
            ["git", "add", "file1.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C1"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create feature branch and commit (C2)
        subprocess.run(
            ["git", "checkout", "-b", "feature"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file2 = os.path.join(tmpdir, "file2.txt")
        with open(test_file2, "w") as f:
            f.write("content 2\n")
        subprocess.run(
            ["git", "add", "file2.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C2"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Switch back to master and create commit (C3)
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file3 = os.path.join(tmpdir, "file3.txt")
        with open(test_file3, "w") as f:
            f.write("content 3\n")
        subprocess.run(
            ["git", "add", "file3.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C3"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Merge feature branch (C4)
        subprocess.run(
            ["git", "merge", "feature", "-m", "C4 merge"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Run keifu - should attempt to launch TUI
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        # Should fail because of missing TTY, not because of repo issues
        assert result.returncode == 1
        assert result.stdout == ""
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_multiple_branches_no_merge():
    """Repository with multiple branches but no merges launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with multiple branches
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
        
        # Create initial commit (C1)
        test_file = os.path.join(tmpdir, "file1.txt")
        with open(test_file, "w") as f:
            f.write("content 1\n")
        subprocess.run(
            ["git", "add", "file1.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C1"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create first branch and commit (C2)
        subprocess.run(
            ["git", "checkout", "-b", "feature1"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file2 = os.path.join(tmpdir, "file2.txt")
        with open(test_file2, "w") as f:
            f.write("content 2\n")
        subprocess.run(
            ["git", "add", "file2.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C2"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create second branch from C1 and commit (C3)
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "checkout", "-b", "feature2"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file3 = os.path.join(tmpdir, "file3.txt")
        with open(test_file3, "w") as f:
            f.write("content 3\n")
        subprocess.run(
            ["git", "add", "file3.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C3"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Run keifu - should attempt to launch TUI
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        # Should fail because of missing TTY, not because of repo issues
        assert result.returncode == 1
        assert result.stdout == ""
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_fast_forward_merge():
    """Repository with fast-forward merge launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with fast-forward merge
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
        
        # Create initial commit (C1)
        test_file = os.path.join(tmpdir, "file1.txt")
        with open(test_file, "w") as f:
            f.write("content 1\n")
        subprocess.run(
            ["git", "add", "file1.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C1"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create feature branch and commit (C2)
        subprocess.run(
            ["git", "checkout", "-b", "feature"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file2 = os.path.join(tmpdir, "file2.txt")
        with open(test_file2, "w") as f:
            f.write("content 2\n")
        subprocess.run(
            ["git", "add", "file2.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C2"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Switch back to master and fast-forward merge
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "feature"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Run keifu - should attempt to launch TUI
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        # Should fail because of missing TTY, not because of repo issues
        assert result.returncode == 1
        assert result.stdout == ""
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr


def test_branch_merge_with_conflict_resolution():
    """Repository with merge conflict resolution launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with merge that had conflicts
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
        
        # Create initial commit (C1)
        test_file = os.path.join(tmpdir, "shared.txt")
        with open(test_file, "w") as f:
            f.write("line 1\n")
        subprocess.run(
            ["git", "add", "shared.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C1"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create feature branch and modify file (C2)
        subprocess.run(
            ["git", "checkout", "-b", "feature"],
            cwd=tmpdir,
            capture_output=True
        )
        with open(test_file, "w") as f:
            f.write("line 1\nfeature line\n")
        subprocess.run(
            ["git", "add", "shared.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C2"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Switch back to master and modify same file (C3)
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        with open(test_file, "w") as f:
            f.write("line 1\nmaster line\n")
        subprocess.run(
            ["git", "add", "shared.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C3"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Merge with conflict resolution (use ours strategy)
        subprocess.run(
            ["git", "merge", "feature", "-X", "ours", "-m", "C4 merge"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Run keifu - should attempt to launch TUI
        result = subprocess.run(
            [EXE],
            cwd=tmpdir,
            capture_output=True,
            text=True
        )
        
        # Should fail because of missing TTY, not because of repo issues
        assert result.returncode == 1
        assert result.stdout == ""
        assert "No such device or address (os error 6)" in result.stderr
        assert "Git repository not found" not in result.stderr
