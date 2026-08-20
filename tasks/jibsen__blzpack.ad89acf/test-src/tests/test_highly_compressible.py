"""Tests for highly compressible data compression."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_compress_repeated_character():
    """Compress a file with 10000 repeated 'A' characters."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create file with 10000 'A' characters (no newline)
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with verbose mode
        result = subprocess.run(
            [EXE, "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it was created with content
        with open(output_file, "rb") as f:
            compressed_data = f.read()
        
        # Verify the file has the blz header and exact size
        assert compressed_data[:3] == b'blz'
        assert len(compressed_data) == 30
        
        # Check compression ratio is 0%
        lines = result.stderr.strip().split('\n')
        stats_line = lines[-1]
        assert stats_line == "in 10000 out 30 ratio 0% time 0.00"


def test_compress_repeated_character_decompresses_correctly():
    """Verify that highly compressed data decompresses correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create file with 10000 'A' characters
        original_data = "A" * 10000
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify decompressed data matches original
        with open(output_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_large_repeated_sequence():
    """Compress a file with 50000 repeated 'B' characters."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create file with 50000 'B' characters
        with open(input_file, "w") as f:
            f.write("B" * 50000)
        
        # Compress with verbose mode
        result = subprocess.run(
            [EXE, "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check compression ratio is 0%
        lines = result.stderr.strip().split('\n')
        stats_line = lines[-1]
        # Check the full stats line
        assert stats_line.startswith("in 50000 out ")
        assert stats_line.endswith(" ratio 0% time 0.00")


def test_compress_zeros():
    """Compress a file with repeated zero bytes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.bin")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.bin")
        
        # Create file with 5000 zero bytes
        original_data = b'\x00' * 5000
        with open(input_file, "wb") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check compression ratio is 0%
        lines = result.stderr.strip().split('\n')
        stats_line = lines[-1]
        # Check the full stats line
        assert stats_line.startswith("in 5000 out ")
        assert stats_line.endswith(" ratio 0% time 0.00")
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(decompressed_file, "rb") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_repeated_pattern():
    """Compress a file with a repeated short pattern."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create file with repeated pattern
        pattern = "ABC"
        original_data = pattern * 3000
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with verbose mode
        result = subprocess.run(
            [EXE, "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check compression ratio is very low
        lines = result.stderr.strip().split('\n')
        stats_line = lines[-1]
        # Check the full stats line contains expected parts
        assert stats_line.startswith("in 9000 out ")
        assert stats_line.endswith(" ratio 0% time 0.00")
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_with_optimal_mode():
    """Compress highly repetitive data with optimal mode."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create file with repeated pattern that has multiple match opportunities
        # This should trigger the match comparison heuristics
        pattern = "ABCDEFGH"
        original_data = pattern * 1000
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with optimal mode
        result = subprocess.run(
            [EXE, "--optimal", input_file, output_file],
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


def test_compress_overlapping_patterns():
    """Compress data with overlapping patterns to trigger match heuristics."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create data with overlapping patterns
        # This should trigger different match comparison paths
        original_data = "AAABBBCCCAAABBBCCC" * 500
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with level 9 to trigger more match comparisons
        result = subprocess.run(
            [EXE, "-9", input_file, output_file],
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
