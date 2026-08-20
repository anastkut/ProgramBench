import os
import subprocess
import tempfile
from pathlib import Path

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_missing_input_file():
    """Report error when input file does not exist"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        output = tmpdir / "output.blz"
        
        result = subprocess.run(
            [EXE, "nonexistent.txt", str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert "blzpack: unable to open input file" in result.stderr

def test_missing_input_file_decompress():
    """Report error when input file does not exist during decompression"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        output = tmpdir / "output.txt"
        
        result = subprocess.run(
            [EXE, "-d", "nonexistent.blz", str(output)],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 1
        assert "blzpack: unable to open input file" in result.stderr
