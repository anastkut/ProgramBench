import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_block_size_1k_lowercase():
    """Test block size with lowercase k suffix"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 1k
        result = subprocess.run(
            [EXE, "-b", "1k", "-v", input_file, output_file],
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
        assert last_line == "in 10000 out 300 ratio 3% time 0.00"

def test_block_size_1k_uppercase():
    """Test block size with uppercase K suffix"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 1K
        result = subprocess.run(
            [EXE, "-b", "1K", "-v", input_file, output_file],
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
        assert last_line == "in 10000 out 300 ratio 3% time 0.00"

def test_block_size_2k():
    """Test block size with 2k suffix"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -b 2k
        result = subprocess.run(
            [EXE, "-b", "2k", "-v", input_file, output_file],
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
        assert last_line == "in 10000 out 150 ratio 1% time 0.00"

def test_block_size_k_decompression():
    """Test that file compressed with k suffix can be decompressed"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        original_content = "A" * 10000
        
        # Create test input
        with open(input_file, "w") as f:
            f.write(original_content)
        
        # Compress with -b 1k
        result = subprocess.run(
            [EXE, "-b", "1k", input_file, compressed_file],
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

def test_block_size_k_with_level():
    """Test block size k suffix combined with compression level"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with -9 -b 1k
        result = subprocess.run(
            [EXE, "-9", "-b", "1k", "-v", input_file, output_file],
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
        assert last_line == "in 10000 out 300 ratio 3% time 0.00"

def test_block_size_k_long_form():
    """Test block size k suffix with --block-size long form"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with --block-size=1k
        result = subprocess.run(
            [EXE, "--block-size=1k", "-v", input_file, output_file],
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
        assert last_line == "in 10000 out 300 ratio 3% time 0.00"
