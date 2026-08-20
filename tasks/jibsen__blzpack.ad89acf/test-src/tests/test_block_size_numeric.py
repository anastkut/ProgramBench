import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_block_size_numeric_1024():
    """Test block size with numeric value 1024 bytes"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input - 3000 bytes of repeating digits
        with open(input_file, "w") as f:
            f.write("0123456789" * 300)
        
        # Compress with -b 1024
        result = subprocess.run(
            [EXE, "-b", "1024", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it matches expected output
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        
        # Verify the file has the expected header and content from probe
        assert compressed_content == bytes.fromhex("626c7a1a000000010000000f000000000000040000000000307f0031323334353637383942f709626c7a1a000000010000000f000000000000040000000000347f0035363738393031323342f709626c7a1a000000010000000f00000000000003b800000000387d0039303132333435363742df09")

def test_block_size_numeric_2048():
    """Test block size with numeric value 2048 bytes"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("B" * 5000)
        
        # Compress with -b 2048
        result = subprocess.run(
            [EXE, "-b", "2048", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:4] == b'blz\x1a'
        
        # Verify verbose output shows stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line.startswith("in 5000 out ")

def test_block_size_numeric_decompression():
    """Test that file compressed with numeric block size can be decompressed"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        original_content = "0123456789" * 300
        
        # Create test input
        with open(input_file, "w") as f:
            f.write(original_content)
        
        # Compress with -b 1024
        result = subprocess.run(
            [EXE, "-b", "1024", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify content
        with open(output_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == original_content

def test_block_size_numeric_long_form():
    """Test block size numeric value with --block-size long form"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("C" * 3000)
        
        # Compress with --block-size=1024
        result = subprocess.run(
            [EXE, "--block-size=1024", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:4] == b'blz\x1a'
        
        # Verify verbose output shows stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line.startswith("in 3000 out ")

def test_block_size_numeric_complex_pattern():
    """Test block size with complex repeating pattern to trigger compression heuristics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input with complex pattern that might trigger different match heuristics
        # Mix of short and long repeating patterns
        pattern = "ABCDEFGH" * 10 + "XYZ" * 20 + "123456789" * 15
        with open(input_file, "w") as f:
            f.write(pattern * 50)
        
        # Compress with numeric block size
        result = subprocess.run(
            [EXE, "-b", "512", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:4] == b'blz\x1a'
        
        # Decompress and verify
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_content = f.read()
        
        assert decompressed_content == pattern * 50

def test_block_size_numeric_small_value():
    """Test block size with very small numeric value"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 200)
        
        # Compress with small block size (256 bytes)
        result = subprocess.run(
            [EXE, "-b", "256", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:4] == b'blz\x1a'
        
        # Verify verbose output shows stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line.startswith("in 200 out ")
