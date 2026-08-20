"""Tests for BriefLZ file format header structure."""

import os
import subprocess
import tempfile
import struct

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_header_signature():
    """Verify compressed file starts with 'blz' signature followed by 0x1A."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a simple file
        with open(input_file, "w") as f:
            f.write("Hello, World!\n")
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read and verify header signature
        with open(output_file, "rb") as f:
            header = f.read(4)
        
        # First 4 bytes should be 'blz\x1A' (0x626C7A1A)
        assert header == b'blz\x1a'


def test_header_contains_compressed_size():
    """Verify header contains compressed block size."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file
        with open(input_file, "w") as f:
            f.write("Test data for header verification.\n")
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(24)
        
        # Verify header is exactly 24 bytes
        assert len(header) == 24
        
        # Bytes 8-11 contain compressed size (big-endian)
        compressed_size = struct.unpack('>I', header[8:12])[0]
        
        # Verify compressed size is in the file
        with open(output_file, "rb") as f:
            full_data = f.read()
        
        # Total file size should be header (24) + compressed data
        # Assert the exact relationship
        assert len(full_data) == 24 + compressed_size
        
        # Also verify the signature is correct
        assert header[:4] == b'blz\x1a'


def test_header_contains_original_size():
    """Verify header contains original file size."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file with known size
        original_data = "A" * 1000
        with open(input_file, "w") as f:
            f.write(original_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(24)
        
        # Bytes 16-19 contain original size (big-endian)
        original_size = struct.unpack('>I', header[16:20])[0]
        
        # Original size should match input
        assert original_size == 1000


def test_header_structure_consistency():
    """Verify header structure is consistent across different files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Test with multiple different files
        test_data = [
            ("Small file", "X" * 10),
            ("Medium file", "Y" * 500),
            ("Large file", "Z" * 5000)
        ]
        
        # Assert we have exactly 3 test cases
        assert len(test_data) == 3
        
        for name, data in test_data:
            input_file = os.path.join(tmpdir, f"input_{name}.txt")
            output_file = os.path.join(tmpdir, f"output_{name}.blz")
            
            with open(input_file, "w") as f:
                f.write(data)
            
            # Compress
            result = subprocess.run(
                [EXE, input_file, output_file],
                capture_output=True
            )
            
            assert result.returncode == 0
            
            # Read and verify header
            with open(output_file, "rb") as f:
                header = f.read(24)
            
            # All files should have same signature
            assert header[:4] == b'blz\x1a'
            
            # Header should be exactly 24 bytes
            assert len(header) == 24
            
            # Original size should match (big-endian)
            original_size = struct.unpack('>I', header[16:20])[0]
            assert original_size == len(data)


def test_decompress_truncated_file():
    """Test decompression of a truncated compressed file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        truncated_file = os.path.join(tmpdir, "truncated.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create and compress a file
        with open(input_file, "w") as f:
            f.write("Test data for truncation.\n" * 50)
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read compressed file and truncate it
        with open(compressed_file, "rb") as f:
            compressed_data = f.read()
        
        # Truncate to just the header
        with open(truncated_file, "wb") as f:
            f.write(compressed_data[:30])
        
        # Try to decompress - should fail
        result = subprocess.run(
            [EXE, "-d", truncated_file, output_file],
            capture_output=True,
            text=True
        )
        
        # Should fail with non-zero exit code and specific error message
        assert result.returncode == 1
        assert "error reading block from compressed file" in result.stderr


def test_decompress_invalid_header():
    """Test decompression of a file with invalid header."""
    with tempfile.TemporaryDirectory() as tmpdir:
        invalid_file = os.path.join(tmpdir, "invalid.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create a file with invalid signature
        with open(invalid_file, "wb") as f:
            f.write(b'INVALID_SIGNATURE_DATA' + b'\x00' * 100)
        
        # Try to decompress - should fail
        result = subprocess.run(
            [EXE, "-d", invalid_file, output_file],
            capture_output=True,
            text=True
        )
        
        # Should fail with non-zero exit code and specific error message
        assert result.returncode == 1
        assert "invalid header in compressed file" in result.stderr
