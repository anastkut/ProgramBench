"""Tests for handling medium-sized files (several kilobytes)."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_compress_5kb_file():
    """Compress a 5KB file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a 5KB file
        original_data = "Medium size file content.\n" * 200
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Verify compressed file has correct header
        with open(output_file, "rb") as f:
            compressed_data = f.read()
        
        assert compressed_data[:4] == b'blz\x1a'
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_10kb_file_with_level_9():
    """Compress a 10KB file with level 9 compression."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a 10KB file
        data = "This is test data for compression testing.\n" * 250
        with open(input_file, "w") as f:
            f.write(data)
        
        # Compress with level 9
        result = subprocess.run(
            [EXE, "-9", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify verbose output - last line should have stats
        stderr_lines = result.stderr.strip().split('\n')
        stats_line = stderr_lines[-1]
        
        # Assert the exact format of the stats line
        assert stats_line.startswith("in 10750 out ")
        assert " ratio 0% time " in stats_line


def test_compress_medium_binary_file():
    """Compress a medium-sized binary file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.bin")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.bin")
        
        # Create a 8KB binary file with pattern
        pattern = bytes(range(256))
        original_data = pattern * 32
        with open(input_file, "wb") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "rb") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_compress_medium_file_with_checksum():
    """Compress a medium file with checksum enabled."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create a 6KB file
        original_data = "Data with checksum verification.\n" * 200
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress with checksum
        result = subprocess.run(
            [EXE, "-c", input_file, output_file],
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


def test_decompress_with_safe_mode():
    """Decompress a file using safe mode."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create a medium file
        original_data = "Safe decompression test data.\n" * 200
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress with safe mode
        result = subprocess.run(
            [EXE, "-d", "-s", compressed_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(output_file, "r") as f:
            decompressed_data = f.read()
        
        assert decompressed_data == original_data


def test_decompress_corrupted_file_with_safe_mode():
    """Test safe decompression with a corrupted file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        corrupted_file = os.path.join(tmpdir, "corrupted.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create and compress a file
        original_data = "Test data for corruption.\n" * 100
        with open(input_file, "w") as f:
            f.write(original_data)
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read compressed file and corrupt it
        with open(compressed_file, "rb") as f:
            compressed_data = f.read()
        
        # Corrupt the data by modifying bytes in the compressed stream
        # Keep header intact but corrupt the compressed data
        corrupted_data = compressed_data[:24] + b'\xff' * 10 + compressed_data[34:]
        
        with open(corrupted_file, "wb") as f:
            f.write(corrupted_data)
        
        # Try to decompress with safe mode - should fail
        result = subprocess.run(
            [EXE, "-d", "-s", corrupted_file, output_file],
            capture_output=True,
            text=True
        )
        
        # Should fail with non-zero exit code and error message
        assert result.returncode == 1
        assert result.stderr != ""
