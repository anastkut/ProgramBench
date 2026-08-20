import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_help_flag():
    """--help displays usage help message"""
    result = subprocess.run(
        [EXE, "--help"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert "usage: blzpack [options] INFILE OUTFILE" in result.stdout
    assert "-1                     compress faster (default)" in result.stdout
    assert "-9                     compress better" in result.stdout
    assert "-d, --decompress       decompress" in result.stdout
    assert "-v, --verbose          verbose mode" in result.stdout

def test_help_short_flag():
    """-h displays usage help message"""
    result = subprocess.run(
        [EXE, "-h"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    assert "usage: blzpack [options] INFILE OUTFILE" in result.stdout
    assert "-s, --safe             use safe depacker" in result.stdout
