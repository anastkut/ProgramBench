import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_optimal_basic():
    """Test basic compression with --optimal flag"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("Hello, World! This is a test file for compression.")
        
        # Compress with --optimal
        result = subprocess.run(
            [EXE, "--optimal", input_file, output_file],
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

def test_compress_optimal_verbose():
    """Test compression with --optimal and verbose output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("Hello, World! This is a test file for compression.")
        
        # Compress with --optimal -v
        result = subprocess.run(
            [EXE, "--optimal", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        assert result.stdout == ""
        
        # Check verbose output contains expected fields
        lines = result.stderr.strip().split('\n')
        assert len(lines) == 2
        
        # Last line should contain compression stats (time may vary, so check the part before it)
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 50 out 82 ratio 164%"

def test_compress_optimal_decompression():
    """Test that --optimal compressed file can be decompressed correctly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        original_content = "Hello, World! This is a test file for compression."
        
        # Create test input
        with open(input_file, "w") as f:
            f.write(original_content)
        
        # Compress with --optimal
        result = subprocess.run(
            [EXE, "--optimal", input_file, compressed_file],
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

def test_compress_optimal_highly_compressible():
    """Test --optimal compression on highly compressible data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create highly compressible input
        with open(input_file, "w") as f:
            f.write("AAAAAAAAAA" * 1000)
        
        # Compress with --optimal -v
        result = subprocess.run(
            [EXE, "--optimal", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check that compression ratio is 0% (highly compressed)
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 10000 out 30 ratio 0%"

def test_compress_optimal_with_block_size():
    """Test --optimal compression combined with block size option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("A" * 10000)
        
        # Compress with --optimal -b 2k
        result = subprocess.run(
            [EXE, "--optimal", "-b", "2k", "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Read the compressed file to verify it has content
        with open(output_file, "rb") as f:
            content = f.read()
        assert content[:4] == b'blz\x1a'
        
        # Verify it produces output with expected stats (time may vary)
        lines = result.stderr.strip().split('\n')
        last_line = lines[-1]
        stats_part = last_line.split(' time ')[0]
        assert stats_part == "in 10000 out 150 ratio 1%"

def test_compress_optimal_silent_mode():
    """Test --optimal compression in silent mode (no verbose)"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create test input
        with open(input_file, "w") as f:
            f.write("Test data for optimal compression mode.")
        
        # Compress with --optimal (no -v)
        result = subprocess.run(
            [EXE, "--optimal", input_file, output_file],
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

def test_compress_optimal_with_overlapping_matches():
    """Optimal compression handles overlapping match patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "overlapping.txt")
        compressed_file = os.path.join(tmpdir, "overlapping.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create data with overlapping patterns that require careful match selection
        test_data = b"aaabbbaaabbbaaabbb" * 30 + b"xxyyzxxyyzxxyyz" * 30
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with optimal
        result = subprocess.run(
            [EXE, "--optimal", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_compress_optimal_with_varying_offsets():
    """Optimal compression with matches at varying offsets"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "offsets.txt")
        compressed_file = os.path.join(tmpdir, "offsets.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create data with matches at different distances
        test_data = (b"X" * 100 + b"MATCH" + b"Y" * 50 + b"MATCH" + 
                     b"Z" * 200 + b"MATCH" + b"W" * 10 + b"MATCH")
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with optimal
        result = subprocess.run(
            [EXE, "--optimal", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data
