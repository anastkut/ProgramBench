"""Tests for octopus merge (commits with more than 2 parents) graph rendering.

Note: keifu is a TUI application that requires a terminal device. The graph rendering
logic is tested via Rust unit tests in /work/tests/graph_test.rs (test_octopus_merge).

This module documents the expected behavior but cannot test it via subprocess since
the TUI fails with "No such device or address (os error 6)" when stdin is not a TTY.

Expected behavior (from Rust tests):
- Octopus merges (3+ parents) are rendered with connections to all parents
- Each parent branch is shown on its own lane
- The merge commit shows multiple merge lines converging
- Unicode box-drawing characters are used for all connections
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_octopus_merge_tui_launches():
    """Repository with octopus merge launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with octopus merge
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
            ["git", "checkout", "-b", "branch1"],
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
            ["git", "checkout", "-b", "branch2"],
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
        
        # Create third branch from C1 and commit (C4)
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "checkout", "-b", "branch3"],
            cwd=tmpdir,
            capture_output=True
        )
        test_file4 = os.path.join(tmpdir, "file4.txt")
        with open(test_file4, "w") as f:
            f.write("content 4\n")
        subprocess.run(
            ["git", "add", "file4.txt"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "commit", "-m", "C4"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Switch back to master and create octopus merge
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        # Octopus merge: merge all three branches at once
        subprocess.run(
            ["git", "merge", "branch1", "branch2", "branch3", "-m", "Octopus merge"],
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


def test_octopus_merge_four_branches():
    """Repository with octopus merge of four branches launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with octopus merge of 4 branches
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
        
        # Create four branches from C1
        for i in range(1, 5):
            subprocess.run(
                ["git", "checkout", "master"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "checkout", "-b", f"branch{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            test_file_i = os.path.join(tmpdir, f"file{i+1}.txt")
            with open(test_file_i, "w") as f:
                f.write(f"content {i+1}\n")
            subprocess.run(
                ["git", "add", f"file{i+1}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"C{i+1}"],
                cwd=tmpdir,
                capture_output=True
            )
        
        # Switch back to master and create octopus merge
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        # Octopus merge: merge all four branches at once
        subprocess.run(
            ["git", "merge", "branch1", "branch2", "branch3", "branch4", "-m", "Octopus merge 4 branches"],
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


def test_octopus_merge_with_subsequent_commits():
    """Repository with octopus merge followed by more commits launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with octopus merge and subsequent commits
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
        
        # Create three branches from C1
        for i in range(1, 4):
            subprocess.run(
                ["git", "checkout", "master"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "checkout", "-b", f"branch{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            test_file_i = os.path.join(tmpdir, f"file{i+1}.txt")
            with open(test_file_i, "w") as f:
                f.write(f"content {i+1}\n")
            subprocess.run(
                ["git", "add", f"file{i+1}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"C{i+1}"],
                cwd=tmpdir,
                capture_output=True
            )
        
        # Switch back to master and create octopus merge
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "branch1", "branch2", "branch3", "-m", "Octopus merge"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Add more commits after the octopus merge
        for i in range(5, 7):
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


def test_multiple_octopus_merges():
    """Repository with multiple octopus merges launches TUI (fails without TTY)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a git repository with multiple octopus merges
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
        
        # First octopus merge
        for i in range(1, 4):
            subprocess.run(
                ["git", "checkout", "master"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "checkout", "-b", f"set1-branch{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            test_file_i = os.path.join(tmpdir, f"set1-file{i}.txt")
            with open(test_file_i, "w") as f:
                f.write(f"set1 content {i}\n")
            subprocess.run(
                ["git", "add", f"set1-file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Set1 C{i}"],
                cwd=tmpdir,
                capture_output=True
            )
        
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "set1-branch1", "set1-branch2", "set1-branch3", "-m", "First octopus merge"],
            cwd=tmpdir,
            capture_output=True
        )
        
        # Second octopus merge
        for i in range(1, 4):
            subprocess.run(
                ["git", "checkout", "master"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "checkout", "-b", f"set2-branch{i}"],
                cwd=tmpdir,
                capture_output=True
            )
            test_file_i = os.path.join(tmpdir, f"set2-file{i}.txt")
            with open(test_file_i, "w") as f:
                f.write(f"set2 content {i}\n")
            subprocess.run(
                ["git", "add", f"set2-file{i}.txt"],
                cwd=tmpdir,
                capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Set2 C{i}"],
                cwd=tmpdir,
                capture_output=True
            )
        
        subprocess.run(
            ["git", "checkout", "master"],
            cwd=tmpdir,
            capture_output=True
        )
        subprocess.run(
            ["git", "merge", "set2-branch1", "set2-branch2", "set2-branch3", "-m", "Second octopus merge"],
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
