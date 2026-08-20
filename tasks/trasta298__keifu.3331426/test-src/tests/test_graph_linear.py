"""Tests for linear commit history graph rendering.

Note: keifu is a TUI application that requires a terminal device. The graph rendering
logic is tested via Rust unit tests in /work/tests/graph_test.rs (test_linear_history).

This module documents the expected behavior but cannot test it via subprocess since
the TUI fails with "No such device or address (os error 6)" when stdin is not a TTY.

Expected behavior (from Rust tests):
- Linear history (C3 -> C2 -> C1) renders as a single vertical line
- All commits are on lane 0
- Uses Unicode pipe character (│) for vertical connections
- Uses circle character (○) for commit nodes
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_linear_history_tui_launches():
    """Linear history repository launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with linear history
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
        
        # Create linear history: C1 -> C2 -> C3
        for i in range(1, 4):
            test_file = os.path.join(tmpdir, f"file{i}.txt")
            with open(test_file, "w") as f:
                f.write(f"content {i}\n")
            subprocess.run(
                ["git", "add", f"file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Commit {i}"],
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


def test_linear_history_with_many_commits():
    """Linear history with many commits launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with many linear commits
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
        
        # Create 10 linear commits
        for i in range(1, 11):
            test_file = os.path.join(tmpdir, f"file{i}.txt")
            with open(test_file, "w") as f:
                f.write(f"content {i}\n")
            subprocess.run(
                ["git", "add", f"file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Commit {i}"],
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


def test_linear_history_single_commit():
    """Linear history with single commit launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with single commit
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
        
        # Create single commit
        test_file = os.path.join(tmpdir, "file1.txt")
        with open(test_file, "w") as f:
            f.write("content 1\n")
        subprocess.run(
            ["git", "add", "file1.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "Initial commit"],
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


def test_linear_history_with_tags():
    """Linear history with tags launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with linear history and tags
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
        
        # Create linear history with tags
        for i in range(1, 4):
            test_file = os.path.join(tmpdir, f"file{i}.txt")
            with open(test_file, "w") as f:
                f.write(f"content {i}\n")
            subprocess.run(
                ["git", "add", f"file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Commit {i}"],
                cwd=tmpdir,
                capture_output=True
            )
            # Tag each commit
            subprocess.run(
                ["git", "tag", f"v1.{i}"],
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
