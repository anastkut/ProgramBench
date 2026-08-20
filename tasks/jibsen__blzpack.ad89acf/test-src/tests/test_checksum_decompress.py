import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_checksum_decompress_valid():
    """Test decompression with checksum verification of valid file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create test input
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c flag
        result = subprocess.run(
            [EXE, "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with -c flag to verify checksum
        result = subprocess.run(
            [EXE, "-d", "-c", compressed_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Verify content matches original
        with open(output_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == test_data

def test_checksum_decompress_verbose():
    """Test decompression with checksum and verbose output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create test input
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c flag
        result = subprocess.run(
            [EXE, "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with -c -v flags
        result = subprocess.run(
            [EXE, "-d", "-c", "-v", compressed_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Verify verbose output shows stats
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        # First line is "-", second line has stats
        stats_line = lines[1]
        # Check the full stats line format: "in <num> out <num> ratio <num>% time <num>"
        assert "in 60 out 1350 ratio" in stats_line
        assert stats_line.startswith("in ")

def test_checksum_decompress_without_flag():
    """Test decompression of checksummed file without -c flag still works"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create test input
        test_data = "Hello, World!\n"
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c flag
        result = subprocess.run(
            [EXE, "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress without -c flag (should still work)
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Verify content matches original
        with open(output_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == test_data

def test_checksum_decompress_round_trip():
    """Test full round trip with checksum: compress and decompress"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create test input with binary-like data
        test_data = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 100
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c -9 flags
        result = subprocess.run(
            [EXE, "-c", "-9", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with -c flag
        result = subprocess.run(
            [EXE, "-d", "-c", compressed_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Verify content matches original
        with open(output_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == test_data

def test_checksum_decompress_corrupted_data():
    """Test decompression with corrupted compressed data triggers error handling"""
    with tempfile.TemporaryDirectory() as tmpdir:
        compressed_file = os.path.join(tmpdir, "corrupted.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create a corrupted compressed file with valid header but bad data
        # This should trigger error paths in depacks.c
        with open(compressed_file, "wb") as f:
            # Write a valid-looking header
            f.write(b'blz\x1a')  # signature
            f.write(b'\x00\x00\x00\x01')  # version
            f.write(b'\x00\x00\x00\x20')  # compressed size (32 bytes)
            f.write(b'\x00\x00\x00\x00')  # CRC32
            f.write(b'\x00\x00\x00\x10')  # original size (16 bytes)
            f.write(b'\x00\x00\x00\x00')  # original CRC32
            # Write corrupted compressed data that will trigger error paths
            f.write(b'\xFF' * 32)  # Invalid compressed data
        
        # Try to decompress - should fail
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True,
            text=True
        )
        
        # Should exit with error code and show error message
        assert result.returncode == 1
        assert "an error occured while decompressing" in result.stderr

def test_checksum_decompress_safe_mode():
    """Test decompression with safe mode flag"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create test input
        test_data = "Test data for safe decompression.\n" * 20
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with checksum
        result = subprocess.run(
            [EXE, "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with -s (safe) and -c flags
        result = subprocess.run(
            [EXE, "-d", "-s", "-c", compressed_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Verify content matches original
        with open(output_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == test_data

def test_checksum_decompress_safe_mode_corrupted():
    """Test safe mode decompression with corrupted data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        compressed_file = os.path.join(tmpdir, "corrupted.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create a corrupted compressed file
        with open(compressed_file, "wb") as f:
            # Write a valid-looking header
            f.write(b'blz\x1a')  # signature
            f.write(b'\x00\x00\x00\x01')  # version
            f.write(b'\x00\x00\x00\x20')  # compressed size (32 bytes)
            f.write(b'\x00\x00\x00\x00')  # CRC32
            f.write(b'\x00\x00\x00\x10')  # original size (16 bytes)
            f.write(b'\x00\x00\x00\x00')  # original CRC32
            # Write corrupted compressed data
            f.write(b'\xFF' * 32)
        
        # Try to decompress with safe mode - should fail
        result = subprocess.run(
            [EXE, "-d", "-s", compressed_file, output_file],
            capture_output=True,
            text=True
        )
        
        # Should exit with error code and show error message
        assert result.returncode == 1
        assert "an error occured while decompressing" in result.stderr
