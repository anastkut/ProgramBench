import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_no_arguments():
    """Error when no arguments provided"""
    result = subprocess.run([EXE], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr
    assert "usage: blzpack [-123456789 | --optimal]" in result.stderr

def test_one_argument():
    """Error when only one file argument provided"""
    result = subprocess.run([EXE, "input.txt"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr
    assert "usage: blzpack [-123456789 | --optimal]" in result.stderr

def test_only_flags_no_files():
    """Error when flags provided but no file arguments"""
    result = subprocess.run([EXE, "-v"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_one_file_with_flags():
    """Error when flags and only one file argument provided"""
    result = subprocess.run([EXE, "-v", "input.txt"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_decompress_flag_no_files():
    """Error when decompress flag provided but no file arguments"""
    result = subprocess.run([EXE, "-d"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_decompress_flag_one_file():
    """Error when decompress flag and only one file argument provided"""
    result = subprocess.run([EXE, "-d", "input.blz"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_block_size_flag_no_files():
    """Error when block size flag provided but no file arguments"""
    result = subprocess.run([EXE, "-b", "1k"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_multiple_flags_no_files():
    """Error when multiple flags provided but no file arguments"""
    result = subprocess.run([EXE, "-9", "-c"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_optimal_flag_no_files():
    """Error when optimal flag provided but no file arguments"""
    result = subprocess.run([EXE, "--optimal"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_checksum_flag_one_file():
    """Error when checksum flag and only one file argument provided"""
    result = subprocess.run([EXE, "-c", "input.txt"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr

def test_long_option_with_value_no_files():
    """Error when long option with value provided but no file arguments"""
    result = subprocess.run([EXE, "--block-size=1k"], capture_output=True, text=True)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "blzpack: too few arguments" in result.stderr
