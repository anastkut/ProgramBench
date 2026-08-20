"""Tests for multi-block compression with different block sizes."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_compress_with_small_block_size():
    """Compress a file with a small block size to force multiple blocks."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a 10KB file
        data = "A" * 10240
        with open(input_file, "w") as f:
            f.write(data)
        
        # Compress with 1k block size and verbose mode
        result = subprocess.run(
            [EXE, "-b", "1k", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify verbose output shows compression stats
        stderr_lines = result.stderr.strip().split('\n')
        # Last line should be the final stats
        stats_line = stderr_lines[-1]
        
        # Assert the exact format
        assert stats_line.startswith("in 10240 out ")
        assert " ratio 2% time " in stats_line


def test_compress_with_block_size_suffix_k():
    """Compress with block size using 'k' suffix."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a 5KB file
        original_data = "Test data for compression.\n" * 200
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with 2k block size
        result = subprocess.run(
            [EXE, "-b", "2k", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress to verify correctness
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_with_block_size_suffix_m():
    """Compress with block size using 'm' suffix."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a 100KB file
        data = "B" * 102400
        with open(input_file, "w") as f:
            f.write(data)
        
        # Compress with 1m block size
        result = subprocess.run(
            [EXE, "-b", "1m", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify verbose output
        stderr_lines = result.stderr.strip().split('\n')
        stats_line = stderr_lines[-1]
        
        # Assert the exact format
        assert stats_line.startswith("in 102400 out ")
        assert " ratio 0% time " in stats_line


def test_compress_large_file_multiple_blocks():
    """Compress a large file that requires multiple blocks."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a 50KB file with repeated pattern
        pattern = "The quick brown fox jumps over the lazy dog.\n"
        original_data = pattern * 1000
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with 10k block size
        result = subprocess.run(
            [EXE, "-b", "10k", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify verbose output shows stats
        stderr_lines = result.stderr.strip().split('\n')
        stats_line = stderr_lines[-1]
        
        # Assert the exact format
        assert stats_line.startswith("in 45000 out ")
        assert " ratio 0% time " in stats_line
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_exact_block_boundary():
    """Compress a file that is exactly one block size."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a file that is exactly 1024 bytes
        original_data = "X" * 1024
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with 1k block size
        result = subprocess.run(
            [EXE, "-b", "1k", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_with_block_size_and_checksum():
    """Compress with both block size and checksum options."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a 20KB file
        original_data = "Block and checksum test.\n" * 800
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with 5k block size and checksum
        result = subprocess.run(
            [EXE, "-b", "5k", "-c", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress with checksum verification
        result = subprocess.run(
            [EXE, "-d", "-c", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data
