import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_combine_level_checksum_verbose():
    """Combine compression level, checksum, and verbose options"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "-9", "-c", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should be present
        assert "in 14 out 40 ratio 285% time" in result.stderr
        # Output should have checksum (different from non-checksum version)
        output_bytes = output_file.read_bytes()
        assert output_bytes == bytes.fromhex("626c7a1a00000001000000102c1949070000000eb4e89e84480400656c6c6f2c20576f726c64210a")

def test_combine_all_options():
    """Combine level 9, checksum, block size, and verbose"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        # Create larger input to test block size
        input_file.write_text("Test data for compression.\n" * 50)
        
        result = subprocess.run(
            [EXE, "-9", "-c", "-b", "2k", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should show statistics
        assert "in 1350 out 60 ratio 4% time" in result.stderr
        # Output should match expected from probe
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a000000010000002476e11b94000005469cccac7a540000657374206461746120666f7220636f6d2e007072657373696f6e2e0aacbb00401a")

def test_combine_decompress_safe_verbose():
    """Combine decompression with safe depacker and verbose"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        compressed.write_bytes(bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-d", "-s", "-v", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should be present
        assert "in 40 out 14 ratio 285% time" in result.stderr
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_combine_decompress_checksum_safe():
    """Combine decompression with checksum verification and safe depacker"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Compressed data with checksum
        compressed.write_bytes(bytes.fromhex("626c7a1a00000001000000102c1949070000000eb4e89e84480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-d", "-c", "-s", str(compressed), str(output)],
            capture_output=True
        )
        
        assert result.returncode == 0
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_combine_block_size_verbose():
    """Combine block size and verbose options"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "-b", "1k", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should be present
        assert "in 14 out 40 ratio 285% time" in result.stderr
        # Output file should match expected bytes
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a")

def test_combine_level_block_size():
    """Combine compression level and block size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmnopqrstuvwxyz\n")
        
        result = subprocess.run(
            [EXE, "-5", "-b", "512", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        # Should produce compressed output matching probe data
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a0000000100000047000000000000003f0000000041000042434445464748494a4b4c4d4e4f5051000052535455565758595a3031323334353600003738396162636465666768696a6b6c6d02006e6f707172737475767778797a0a")

def test_optimal_compression():
    """Use optimal compression level"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog.\n")
        
        result = subprocess.run(
            [EXE, "--optimal", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        # Should produce compressed output matching probe data
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a0000000100000037000000000000005a00000000540000686520717569636b2062726f776e206600006f78206a756d7073206f7665722074680b0065206c617a7920646f672e2020b82c0a")

def test_optimal_with_verbose():
    """Combine optimal compression with verbose mode"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "--optimal", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should be present
        assert "in 14 out 40 ratio 285% time" in result.stderr
        # Output file should match expected bytes
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a")

def test_optimal_with_checksum():
    """Combine optimal compression with checksum"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "--optimal", "-c", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        # Should produce compressed output with checksum
        output_bytes = output_file.read_bytes()
        # Check that it has the BriefLZ signature
        assert output_bytes[:4] == bytes.fromhex("626c7a1a")
        assert len(output_bytes) == 40

def test_compression_level_6():
    """Test compression level 6"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmnopqrstuvwxyz\n")
        
        result = subprocess.run(
            [EXE, "-6", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        # Should produce compressed output
        output_bytes = output_file.read_bytes()
        assert output_bytes[:4] == bytes.fromhex("626c7a1a")

def test_compression_level_7():
    """Test compression level 7"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("The quick brown fox jumps over the lazy dog.\n")
        
        result = subprocess.run(
            [EXE, "-7", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        output_bytes = output_file.read_bytes()
        assert output_bytes[:4] == bytes.fromhex("626c7a1a")

def test_compression_level_8():
    """Test compression level 8"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Test data for compression.\n" * 10)
        
        result = subprocess.run(
            [EXE, "-8", str(input_file), str(output_file)],
            capture_output=True
        )
        
        assert result.returncode == 0
        output_bytes = output_file.read_bytes()
        assert output_bytes[:4] == bytes.fromhex("626c7a1a")
