import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_decompress_simple_file():
    """Decompress a compressed file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        # Compress
        subprocess.run([EXE, infile, compressed], check=True)
        
        # Decompress
        result = subprocess.run([EXE, "-d", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Hello, World!"

def test_decompress_verbose_mode():
    """Decompress with verbose mode shows statistics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        # Compress
        subprocess.run([EXE, infile, compressed], check=True)
        
        # Decompress with verbose
        result = subprocess.run([EXE, "-d", "-v", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        # Parse the stats line to verify format
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[2] == "out"
        assert parts[3] == "13"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"
        assert parts[7] == "0.00"

def test_decompress_silent_on_success():
    """Decompression is silent on success without -v flag"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Test data")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Verify the file was actually decompressed with correct content
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Test data"

def test_decompress_creates_output_file():
    """Decompression creates the output file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Data to compress and decompress")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Data to compress and decompress"

def test_decompress_nonexistent_input():
    """Decompressing nonexistent file fails"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "nonexistent.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        result = subprocess.run([EXE, "-d", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 1
        assert result.stderr != ""

def test_decompress_with_long_option():
    """Decompress using --decompress long option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Test content")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "--decompress", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Test content"

def test_decompress_verbose_long_option():
    """Decompress with --verbose long option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Hello!")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "--verbose", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        # Parse the stats line to verify format
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[2] == "out"
        assert parts[3] == "6"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"
        assert parts[7] == "0.00"

def test_decompress_safe_mode():
    """Decompress using safe depacker"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Hello, World!")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "-s", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Hello, World!"

def test_decompress_safe_long_option():
    """Decompress using --safe long option"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Test content")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "--safe", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        with open(outfile, 'r') as f:
            content = f.read()
        assert content == "Test content"

def test_decompress_safe_verbose():
    """Decompress with safe mode and verbose"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "input.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        outfile = os.path.join(tmpdir, "output.txt")
        
        with open(infile, 'w') as f:
            f.write("Data")
        
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "-s", "-v", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[2] == "out"
        assert parts[3] == "4"
