import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_level_1_flag_compresses():
    """Level 1 compression flag produces valid output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Level 1 compression test\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with -1 flag
        result = subprocess.run(
            [EXE, "-1", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_1_is_default():
    """Level 1 is the default compression level"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_default = os.path.join(tmpdir, "compressed_default.blz")
        compressed_level1 = os.path.join(tmpdir, "compressed_level1.blz")
        output_default = os.path.join(tmpdir, "output_default.txt")
        output_level1 = os.path.join(tmpdir, "output_level1.txt")
        
        test_data = b"Default level test\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress without level flag
        subprocess.run([EXE, input_file, compressed_default], capture_output=True)
        
        # Compress with -1 flag
        subprocess.run([EXE, "-1", input_file, compressed_level1], capture_output=True)
        
        # Both should produce valid compressed files that decompress correctly
        subprocess.run([EXE, "-d", compressed_default, output_default], capture_output=True)
        subprocess.run([EXE, "-d", compressed_level1, output_level1], capture_output=True)
        
        with open(output_default, "rb") as f:
            default_data = f.read()
        with open(output_level1, "rb") as f:
            level1_data = f.read()
        
        # Both should decompress to the original data
        assert default_data == test_data
        assert level1_data == test_data

def test_level_1_with_verbose():
    """Level 1 compression works with verbose mode"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        
        test_data = b"Level 1 verbose test\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        result = subprocess.run(
            [EXE, "-1", "-v", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Should have verbose output on stderr with statistics
        output = result.stderr.decode()
        lines = output.strip().split('\n')
        stats_line = lines[-1]
        if '\r' in stats_line:
            stats_line = stats_line.split('\r')[-1]
        
        # Verify the statistics format by parsing the line
        # Format is "in X out Y ratio Z% time T.TT"
        parts = stats_line.split()
        assert len(parts) == 8
        assert parts[0] == "in"
        assert parts[2] == "out"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"
        # Verify numeric values are present
        assert parts[1].isdigit()
        assert parts[3].isdigit()

def test_level_1_compresses_compressible_data():
    """Level 1 compresses highly compressible data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "compressible.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create highly compressible data
        test_data = b"Z" * 2000 + b"\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 1
        result = subprocess.run(
            [EXE, "-1", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify compressed file is smaller
        compressed_size = os.path.getsize(compressed_file)
        assert compressed_size < len(test_data)
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_1_with_block_size():
    """Level 1 compression works with block size option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Level 1 with block size\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 1 and block size
        result = subprocess.run(
            [EXE, "-1", "-b", "2k", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_1_with_checksum():
    """Level 1 compression works with checksum option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Level 1 with checksum\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 1 and checksum
        result = subprocess.run(
            [EXE, "-1", "-c", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", "-c", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_1_binary_data():
    """Level 1 handles binary data correctly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "binary.bin")
        compressed_file = os.path.join(tmpdir, "binary.blz")
        output_file = os.path.join(tmpdir, "output.bin")
        
        # Create binary data
        test_data = bytes(range(256)) * 10
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 1
        result = subprocess.run(
            [EXE, "-1", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data
