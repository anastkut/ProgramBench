import os
import subprocess
import tempfile
import struct

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_header_contains_compressed_size():
    """File header stores the compressed data size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        
        test_data = b"Hello, World!\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Read the compressed file
        with open(compressed_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[0:4] == b"blz\x1a"
        
        # Extract compressed size (bytes 8-12, big-endian)
        compressed_size = struct.unpack(">I", header[8:12])[0]
        
        # Get actual file size minus header
        actual_size = os.path.getsize(compressed_file)
        data_size = actual_size - 24
        
        # Compressed size in header should match actual compressed data size
        assert compressed_size == data_size

def test_header_contains_original_size():
    """File header stores the original uncompressed data size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        
        test_data = b"The quick brown fox jumps over the lazy dog.\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Read the compressed file header
        with open(compressed_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[0:4] == b"blz\x1a"
        
        # Extract original size (bytes 16-20, big-endian)
        original_size = struct.unpack(">I", header[16:20])[0]
        
        # Original size should match input data size
        assert original_size == len(test_data)

def test_header_sizes_for_empty_file():
    """File header correctly stores sizes for empty file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "empty.txt")
        compressed_file = os.path.join(tmpdir, "empty.blz")
        
        # Create empty file
        with open(input_file, "wb") as f:
            pass
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Read the compressed file - empty input produces empty output
        with open(compressed_file, "rb") as f:
            data = f.read()
        
        # Empty file should produce empty output
        assert data == b""

def test_header_sizes_for_large_data():
    """File header correctly stores sizes for larger data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "large.txt")
        compressed_file = os.path.join(tmpdir, "large.blz")
        
        # Create data with known size
        test_data = b"Test data for compression.\n" * 50
        original_size = len(test_data)
        
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Read the compressed file header
        with open(compressed_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[0:4] == b"blz\x1a"
        
        # Extract sizes (big-endian)
        compressed_size = struct.unpack(">I", header[8:12])[0]
        stored_original_size = struct.unpack(">I", header[16:20])[0]
        
        # Verify original size matches
        assert stored_original_size == original_size
        
        # Verify compressed size matches actual data
        actual_file_size = os.path.getsize(compressed_file)
        actual_data_size = actual_file_size - 24
        assert compressed_size == actual_data_size

def test_header_sizes_with_checksum():
    """File header stores sizes correctly when checksum is used"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        
        test_data = b"Data with checksum enabled\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        result = subprocess.run(
            [EXE, "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Read the compressed file header
        with open(compressed_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[0:4] == b"blz\x1a"
        
        # Extract sizes (big-endian)
        compressed_size = struct.unpack(">I", header[8:12])[0]
        original_size = struct.unpack(">I", header[16:20])[0]
        
        # Verify original size
        assert original_size == len(test_data)
        
        # Verify compressed size
        actual_file_size = os.path.getsize(compressed_file)
        actual_data_size = actual_file_size - 24
        assert compressed_size == actual_data_size
