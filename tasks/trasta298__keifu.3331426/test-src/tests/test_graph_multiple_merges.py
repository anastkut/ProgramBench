"""Tests for multiple merge commits in graph layout.

Note: keifu is a TUI application that requires a terminal device. The graph rendering
logic is tested via Rust unit tests in /work/tests/graph_test.rs (test_multiple_merges).

This module documents the expected behavior but cannot test it via subprocess since
the TUI fails with "No such device or address (os error 6)" when stdin is not a TTY.

Expected behavior (from Rust tests):
- Multiple merge commits are rendered with proper lane assignments
- Each merge shows connections to all parent commits
- Lanes are reused efficiently after merges complete
- Complex merge patterns maintain visual clarity
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_multiple_merges_tui_launches():
    """Repository with multiple merges launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with multiple merges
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
        
        # Create first feature branch and commit (C2)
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
        
        # First merge (C4)
        subprocess.run(
            ["git", "merge", "feature1", "-m", "C4 merge feature1"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create second feature branch and commit (C5)
        subprocess.run(
            ["git", "checkout", "-b", "feature2"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file5 = os.path.join(tmpdir, "file5.txt")
        with open(test_file5, "w") as f:
            f.write("content 5\n")
        subprocess.run(
            ["git", "add", "file5.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C5"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Switch back to master and create commit (C6)
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file6 = os.path.join(tmpdir, "file6.txt")
        with open(test_file6, "w") as f:
            f.write("content 6\n")
        subprocess.run(
            ["git", "add", "file6.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C6"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Second merge (C7)
        subprocess.run(
            ["git", "merge", "feature2", "-m", "C7 merge feature2"],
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


def test_sequential_merges_same_branch():
    """Repository with sequential merges from same branch launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with sequential merges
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
        
        # Create feature branch
        subprocess.run(
            ["git", "checkout", "-b", "feature"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Multiple commits on feature branch
        for i in range(2, 5):
            test_file_i = os.path.join(tmpdir, f"file{i}.txt")
            with open(test_file_i, "w") as f:
                f.write(f"content {i}\n")
            subprocess.run(
                ["git", "add", f"file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"C{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            
            # Merge into master after each commit
            subprocess.run(
                ["git", "checkout", "master"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "merge", "feature", "-m", f"Merge C{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "checkout", "feature"],
                cwd=tmpdir,
                capture_output=True
            )
        
        subprocess.run(
            ["git", "checkout", "master"],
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


def test_parallel_branches_with_merges():
    """Repository with parallel branches and merges launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with parallel branches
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
        
        # Create develop branch with commits
        subprocess.run(
            ["git", "checkout", "-b", "develop"],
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
        
        # Create feature branch from develop
        subprocess.run(
            ["git", "checkout", "-b", "feature"],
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
        
        # Merge feature into develop
        subprocess.run(
            ["git", "checkout", "develop"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "feature", "-m", "Merge feature"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Merge develop into master
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "develop", "-m", "Merge develop"],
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


def test_criss_cross_merges():
    """Repository with criss-cross merge pattern launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with criss-cross merges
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
        
        # Create branch A
        subprocess.run(
            ["git", "checkout", "-b", "branchA"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file2 = os.path.join(tmpdir, "fileA.txt")
        with open(test_file2, "w") as f:
            f.write("content A\n")
        subprocess.run(
            ["git", "add", "fileA.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C2 on A"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Create branch B from C1
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "checkout", "-b", "branchB"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file3 = os.path.join(tmpdir, "fileB.txt")
        with open(test_file3, "w") as f:
            f.write("content B\n")
        subprocess.run(
            ["git", "add", "fileB.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C3 on B"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Merge B into A
        subprocess.run(
            ["git", "checkout", "branchA"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "branchB", "-m", "Merge B into A"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Merge A into B (criss-cross)
        subprocess.run(
            ["git", "checkout", "branchB"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "branchA", "-m", "Merge A into B"],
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
