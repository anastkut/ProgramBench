import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_simple_text():
    """Compress a simple text file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_verbose_mode():
    """Compress with verbose mode shows statistics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        # Verbose output goes to stderr
        output = result.stderr
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        # Parse the stats line to verify format
        assert stats_line.startswith("in 13 out ")
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[1] == "13"
        assert parts[2] == "out"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"
        assert parts[7] == "0.00"

def test_compress_creates_output_file():
    """Compression creates the output file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Test data for compression")
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_silent_on_success():
    """Compression is silent on success without -v flag"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Some text to compress")
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Verify the file was actually created with valid content
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_level_1():
    """Compress with level 1 (faster)"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("x" * 100)
        
        result = subprocess.run([EXE, "-1", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_level_9():
    """Compress with level 9 (better compression)"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("y" * 100)
        
        result = subprocess.run([EXE, "-9", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_verbose_shows_ratio():
    """Verbose mode shows compression ratio"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        # Parse the stats line to verify format
        assert stats_line.startswith("in 13 out ")
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[1] == "13"
        assert parts[2] == "out"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"

def test_compress_nonexistent_input():
    """Compressing nonexistent file fails"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "nonexistent.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 1
        assert result.stderr != ""

def test_compress_with_optimal():
    """Compress with optimal compression mode"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        # Create data that benefits from optimal compression
        with open(infile, 'wb') as f:
            f.write(b"ABCDEFGH" * 100)
        
        result = subprocess.run([EXE, "--optimal", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_with_block_size():
    """Compress with custom block size"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'wb') as f:
            f.write(b"Test data " * 100)
        
        result = subprocess.run([EXE, "-b", "1k", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_with_checksum():
    """Compress with checksum enabled"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        result = subprocess.run([EXE, "-c", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_near_matches():
    """Compress data with near-duplicate patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        # Create data with similar but not identical patterns
        with open(infile, 'wb') as f:
            f.write(b"ABCDEFGH" * 10 + b"ABCDEFGI" * 10 + b"ABCDEFGJ" * 10)
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_varying_offsets():
    """Compress data with varying match offsets"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        # Create data that produces matches at different offsets
        data = b"X" * 100 + b"Y" * 50 + b"X" * 100 + b"Z" * 25 + b"Y" * 50
        with open(infile, 'wb') as f:
            f.write(data)
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_compress_intermediate_levels():
    """Compress with intermediate compression levels"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        
        # Create test data
        with open(infile, 'wb') as f:
            f.write(b"Test data " * 100)
        
        # Test levels 2-8
        levels = list(range(2, 9))
        assert len(levels) == 7  # Guard assertion to ensure loop runs
        
        for level in levels:
            outfile = os.path.join(tmpdir, f"output_{level}.blz")
            result = subprocess.run([EXE, f"-{level}", infile, outfile], 
                                  capture_output=True, text=True)
            
            assert result.returncode == 0
            
            # Read the compressed file and verify it has the BriefLZ header
            with open(outfile, 'rb') as f:
                compressed_data = f.read()
            assert compressed_data[:3] == b'blz'


def test_compress_with_block_size_suffixes():
    """Compress with different block size suffixes"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        
        with open(infile, 'wb') as f:
            f.write(b"Test data " * 100)
        
        # Test different suffixes
        for suffix in ["512k", "1m"]:
            outfile = os.path.join(tmpdir, f"output_{suffix}.blz")
            result = subprocess.run([EXE, "-b", suffix, infile, outfile], 
                                  capture_output=True, text=True)
            
            assert result.returncode == 0
            
            # Read the compressed file and verify it has the BriefLZ header
            with open(outfile, 'rb') as f:
                compressed_data = f.read()
            assert compressed_data[:3] == b'blz'

def test_compress_mixed_patterns():
    """Compress data with mixed repeating and unique patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        outfile = os.path.join(tmpdir, "output.blz")
        
        # Create data with mixed patterns
        data = b"AAAA" + b"BBBB" + b"CCCC" + b"DDDD"
        data = data * 50 + b"UNIQUE_DATA_HERE" + data * 50
        
        with open(infile, 'wb') as f:
            f.write(data)
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'
