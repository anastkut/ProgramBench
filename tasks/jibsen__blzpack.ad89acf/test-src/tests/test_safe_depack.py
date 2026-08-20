import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_safe_depack_basic():
    """Safe depacker decompresses valid data correctly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Valid compressed data from probe
        compressed.write_bytes(bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True
        )
        
        assert result.returncode == 0
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_safe_depack_with_verbose():
    """Safe depacker works with verbose mode"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Valid compressed data from probe
        compressed.write_bytes(bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-s", "-v", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")
        # Verbose output shows statistics
        assert "in 40 out 14 ratio 285% time" in result.stderr

def test_safe_depack_truncated_data():
    """Safe depacker detects truncated compressed data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "corrupted.blz"
        output = tmpdir / "output.txt"
        
        # Create a truncated compressed file
        header = bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000")
        # Truncated data - not enough bytes to decompress
        truncated_data = bytes.fromhex("480400656c")
        compressed.write_bytes(header + truncated_data)
        
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        # Safe depacker should detect the error
        assert result.returncode == 1
        assert "error reading block from compressed file" in result.stderr

def test_safe_depack_invalid_compressed_data():
    """Safe depacker detects invalid compressed data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "corrupted.blz"
        output = tmpdir / "output.txt"
        
        # Create a file with invalid compressed data
        header = bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000")
        # Invalid data that will fail gamma decoding
        invalid_data = bytes.fromhex("ffffffffffffffff")
        compressed.write_bytes(header + invalid_data)
        
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        # Safe depacker should detect the error
        assert result.returncode == 1
        assert "error reading block from compressed file" in result.stderr

def test_safe_depack_with_checksum():
    """Safe depacker works with checksum verification"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Valid compressed data with checksum from probe
        compressed.write_bytes(bytes.fromhex("626c7a1a00000001000000102c1949070000000eb4e89e84480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-s", "-c", "-d", str(compressed), str(output)],
            capture_output=True
        )
        
        assert result.returncode == 0
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_safe_depack_empty_file():
    """Safe depacker handles empty compressed file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "empty.blz"
        output = tmpdir / "output.txt"
        
        # Create empty compressed file (just header, no data)
        header = bytes.fromhex("626c7a1a0000000100000000000000000000000000000000")
        compressed.write_bytes(header)
        
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        # Should succeed with empty output
        assert result.returncode == 0
        assert output.read_bytes() == b""

def test_safe_depack_multiple_blocks():
    """Safe depacker handles files with multiple blocks"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Create a larger file that might use multiple blocks
        input_file.write_text("A" * 1000)
        
        # Compress with safe depacker in mind
        result = subprocess.run(
            [EXE, str(input_file), str(compressed)],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with safe depacker
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True
        )
        
        assert result.returncode == 0
        assert output.read_text() == "A" * 1000

def test_safe_depack_with_block_size():
    """Safe depacker works with custom block size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        input_file.write_text("Test data for compression.\n" * 20)
        
        # Compress with custom block size
        result = subprocess.run(
            [EXE, "-b", "1k", str(input_file), str(compressed)],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with safe depacker
        result = subprocess.run(
            [EXE, "-s", "-d", str(compressed), str(output)],
            capture_output=True
        )
        
        assert result.returncode == 0
        assert output.read_text() == "Test data for compression.\n" * 20
