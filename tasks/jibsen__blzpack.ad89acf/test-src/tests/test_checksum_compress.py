import os
import subprocess
import tempfile
import struct

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_checksum_compress_basic():
    """Test compression with checksum flag includes CRC32"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c flag
        result = subprocess.run(
            [EXE, "-c", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        
        # Verify header starts with blz signature
        assert compressed_content[:4] == b'blz\x1a'
        
        # The header should be 24 bytes with checksum
        # Bytes 8-11 should contain the CRC32 (non-zero when -c is used)
        header = compressed_content[:24]
        crc32_bytes = header[8:12]
        crc32_value = struct.unpack('<I', crc32_bytes)[0]
        
        # With -c flag, CRC32 should be non-zero
        assert crc32_value != 0

def test_checksum_compress_verbose():
    """Test compression with checksum and verbose output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -c -v flags
        result = subprocess.run(
            [EXE, "-c", "-v", input_file, output_file],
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
        assert stats_line.startswith("in 1350 out ")
        assert "ratio" in stats_line and "time" in stats_line

def test_checksum_compress_with_level():
    """Test compression with checksum and compression level"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -9 -c flags
        result = subprocess.run(
            [EXE, "-9", "-c", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        
        # Verify header starts with blz signature
        assert compressed_content[:4] == b'blz\x1a'
        
        # Verify CRC32 is present
        header = compressed_content[:24]
        crc32_bytes = header[8:12]
        crc32_value = struct.unpack('<I', crc32_bytes)[0]
        assert crc32_value != 0

def test_checksum_compress_combined_options():
    """Test compression with checksum, level 9, block size, and verbose"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input - exact data from probe
        test_data = "Test data for compression.\n" * 50
        with open(input_file, "w") as f:
            f.write(test_data)
        
        # Compress with -9 -c -b 2k -v flags (from probe example)
        result = subprocess.run(
            [EXE, "-9", "-c", "-b", "2k", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it matches expected output from probe
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        
        # Verify exact output from probe
        assert compressed_content == bytes.fromhex("626c7a1a000000010000002476e11b94000005469cccac7a540000657374206461746120666f7220636f6d2e007072657373696f6e2e0aacbb00401a")
        
        # Verify verbose output shows the input/output sizes and ratio
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        assert stats_line == "in 1350 out 60 ratio 4% time 0.00"
