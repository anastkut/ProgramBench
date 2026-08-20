import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_verbose_compress():
    """Verbose mode displays compression statistics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output goes to stderr
        assert "in 14 out 40 ratio 285% time" in result.stderr
        # Output file should be created
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a")

def test_verbose_decompress():
    """Verbose mode displays decompression statistics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        compressed.write_bytes(bytes.fromhex("626c7a1a0000000100000010000000000000000e00000000480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-v", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output goes to stderr
        assert "in 40 out 14 ratio 285% time" in result.stderr
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_verbose_with_level_9():
    """Verbose mode works with compression level 9"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("The quick brown fox jumps over the lazy dog. The quick brown fox jumps over the lazy dog.\n")
        
        result = subprocess.run(
            [EXE, "-9", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Check verbose output format
        assert "in 90 out 79 ratio 87% time" in result.stderr

def test_verbose_with_checksum():
    """Verbose mode works with checksum option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Hello, World!\n")
        
        result = subprocess.run(
            [EXE, "-c", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should still show statistics
        assert "in 14 out 40 ratio 285% time" in result.stderr
        # Output file should have checksum
        assert output_file.read_bytes() == bytes.fromhex("626c7a1a00000001000000102c1949070000000eb4e89e84480400656c6c6f2c20576f726c64210a")

def test_verbose_large_file():
    """Verbose mode displays statistics for larger files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        # Create a file with repeated data (compresses well)
        input_file.write_text("Test data for compression.\n" * 50)
        
        result = subprocess.run(
            [EXE, "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Check that statistics are shown
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "-"
        assert "in 1350 out 60 ratio 4% time" in lines[1]

def test_verbose_with_block_size():
    """Verbose mode works with custom block size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("Test data for compression.\n" * 50)
        
        result = subprocess.run(
            [EXE, "-b", "2k", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should show statistics
        assert "in 1350 out 60 ratio 4% time" in result.stderr

def test_verbose_decompress_with_checksum():
    """Verbose mode works with checksum during decompression"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        compressed = tmpdir / "compressed.blz"
        output = tmpdir / "output.txt"
        
        # Compressed data with checksum
        compressed.write_bytes(bytes.fromhex("626c7a1a00000001000000102c1949070000000eb4e89e84480400656c6c6f2c20576f726c64210a"))
        
        result = subprocess.run(
            [EXE, "-c", "-v", "-d", str(compressed), str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should be present
        assert "in 40 out 14 ratio 285% time" in result.stderr
        assert output.read_bytes() == bytes.fromhex("48656c6c6f2c20576f726c64210a")

def test_verbose_optimal_compression():
    """Verbose mode works with optimal compression"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        input_file = tmpdir / "input.txt"
        output_file = tmpdir / "output.blz"
        
        input_file.write_text("The quick brown fox jumps over the lazy dog.\n")
        
        result = subprocess.run(
            [EXE, "--optimal", "-v", str(input_file), str(output_file)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        # Verbose output should show statistics
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        assert lines[0] == "-"
        assert "in 45 out 75 ratio 166% time" in lines[1]
