import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_level_9_basic():
    """Test basic compression with -9 flag"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("Hello, World! This is a test file for compression.")
        
        # Compress with -9
        result = subprocess.run(
            [EXE, "-9", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(output_file, "rb") as f:
            content = f.read()
        
        # BriefLZ files start with "blz\x1a"
        assert content[:4] == b'blz\x1a'

def test_compress_level_9_verbose():
    """Test compression with -9 and verbose output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("Hello, World! This is a test file for compression.")
        
        # Compress with -9 -v
        result = subprocess.run(
            [EXE, "-9", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == ""
        
        # Check verbose output contains expected fields
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        
        # Last line should contain compression stats
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 50 out 82 ratio 164%"

def test_compress_level_9_decompression():
    """Test that -9 compressed file can be decompressed correctly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        original_content = "Hello, World! This is a test file for compression."
        
        # Create test input
        with open(input_file, "w") as f:
            f.write(original_content)
        
        # Compress with -9
        result = subprocess.run(
            [EXE, "-9", input_file, compressed_file],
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

def test_compress_level_9_highly_compressible():
    """Test -9 compression on highly compressible data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create highly compressible input
        with open(input_file, "w") as f:
            f.write("AAAAAAAAAA" * 1000)
        
        # Compress with -9 -v
        result = subprocess.run(
            [EXE, "-9", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check that compression ratio is 0% (highly compressed)
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 10000 out 30 ratio 0%"

def test_compress_level_9_with_block_size():
    """Test -9 compression combined with block size option"""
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
            content = f.read()
        assert content[:4] == b'blz\x1a'
        
        # Verify it produces output with expected stats
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 10000 out 300 ratio 3%"

def test_compress_level_9_with_patterns():
    """Level 9 handles data with various patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "patterns.txt")
        compressed_file = os.path.join(tmpdir, "patterns.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create data with overlapping patterns to trigger match comparisons
        test_data = b"ABCABCABCABC" * 20 + b"XYZXYZXYZXYZ" * 20 + b"123123123123" * 20
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 9
        result = subprocess.run(
            [EXE, "-9", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_compress_level_9_with_near_matches():
    """Level 9 handles data with near-duplicate patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "near_matches.txt")
        compressed_file = os.path.join(tmpdir, "near_matches.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create data with similar but not identical patterns
        test_data = (b"abcdefgh" * 10 + b"abcdefgi" * 10 + 
                     b"abcdefgj" * 10 + b"abcdefgk" * 10)
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 9
        result = subprocess.run(
            [EXE, "-9", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data
