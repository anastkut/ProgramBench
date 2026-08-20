import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_block_size_1g_lowercase():
    """Test block size with lowercase g suffix"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 1g
        result = subprocess.run(
            [EXE, "-b", "1g", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:3] == b'blz'
        
        # Verify it produces output with stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line == "in 10000 out 30 ratio 0% time 0.00"

def test_block_size_1g_uppercase():
    """Test block size with uppercase G suffix"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 1G
        result = subprocess.run(
            [EXE, "-b", "1G", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:3] == b'blz'
        
        # Verify it produces output with stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line == "in 10000 out 30 ratio 0% time 0.00"

def test_block_size_g_decompression():
    """Test that file compressed with g suffix can be decompressed"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        original_content = "A" * 10000
        
        # Create test input
        with open(input_file, "w") as f:
            f.write(original_content)
        
        # Compress with -b 1g
        result = subprocess.run(
            [EXE, "-b", "1g", input_file, compressed_file],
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

def test_block_size_g_with_level():
    """Test block size g suffix combined with compression level"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -1 -b 1g (use -1 to avoid memory issues)
        result = subprocess.run(
            [EXE, "-1", "-b", "1g", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:3] == b'blz'
        
        # Verify it produces output with stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line == "in 10000 out 30 ratio 0% time 0.00"

def test_block_size_g_long_form():
    """Test block size g suffix with --block-size long form"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with --block-size=1g
        result = subprocess.run(
            [EXE, "--block-size=1g", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            compressed_content = f.read()
        assert compressed_content[:3] == b'blz'
        
        # Verify it produces output with stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        assert last_line == "in 10000 out 30 ratio 0% time 0.00"

def test_block_size_g_silent_mode():
    """Test block size g suffix in silent mode"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 1g (no -v)
        result = subprocess.run(
            [EXE, "-b", "1g", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Read the file to verify it has the expected content
        with open(output_file, "rb") as f:
            content = f.read()
        assert content[:3] == b'blz'
        assert len(content) == 30
