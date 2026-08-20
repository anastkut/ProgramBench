import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_binary_data():
    """Compress binary data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "binary.dat")
        outfile = os.path.join(tmpdir, "binary.blz")
        
        data = bytes(range(256))
        with open(infile, 'wb') as f:
            f.write(data)
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        # Read the compressed file and verify it has the BriefLZ header
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data[:3] == b'blz'

def test_decompress_binary_data():
    """Decompress binary data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "binary.dat")
        compressed = os.path.join(tmpdir, "binary.blz")
        decompressed = os.path.join(tmpdir, "binary_out.dat")
        
        data = bytes(range(256))
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", compressed, decompressed], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        with open(decompressed, 'rb') as f:
            result_data = f.read()
        assert result_data == data

def test_binary_roundtrip_all_bytes():
    """Roundtrip all possible byte values"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "allbytes.dat")
        compressed = os.path.join(tmpdir, "allbytes.blz")
        decompressed = os.path.join(tmpdir, "allbytes_out.dat")
        
        data = bytes(range(256))
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result = f.read()
        assert result == data

def test_binary_zeros():
    """Compress and decompress binary zeros"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "zeros.dat")
        compressed = os.path.join(tmpdir, "zeros.blz")
        decompressed = os.path.join(tmpdir, "zeros_out.dat")
        
        data = b'\x00' * 1000
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result = f.read()
        assert result == data

def test_binary_ones():
    """Compress and decompress binary ones"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "ones.dat")
        compressed = os.path.join(tmpdir, "ones.blz")
        decompressed = os.path.join(tmpdir, "ones_out.dat")
        
        data = b'\xFF' * 500
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result = f.read()
        assert result == data

def test_binary_alternating_pattern():
    """Compress and decompress alternating binary pattern"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "pattern.dat")
        compressed = os.path.join(tmpdir, "pattern.blz")
        decompressed = os.path.join(tmpdir, "pattern_out.dat")
        
        data = b'\x00\xFF' * 100
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result = f.read()
        assert result == data

def test_binary_random_data():
    """Compress and decompress random binary data"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "random.dat")
        compressed = os.path.join(tmpdir, "random.blz")
        decompressed = os.path.join(tmpdir, "random_out.dat")
        
        import random
        random.seed(42)
        data = bytes([random.randint(0, 255) for _ in range(500)])
        
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result = f.read()
        assert result == data

def test_binary_verbose_mode():
    """Binary compression with verbose mode shows statistics"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "binary.dat")
        outfile = os.path.join(tmpdir, "binary.blz")
        
        data = bytes(range(256))
        with open(infile, 'wb') as f:
            f.write(data)
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        # Check for the complete statistics line
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        # Parse the stats line to verify format
        assert stats_line.startswith("in 256 out ")
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[1] == "256"
        assert parts[2] == "out"
        assert parts[4] == "ratio"
        assert parts[5].endswith("%")
        assert parts[6] == "time"
        assert parts[7] == "0.00"

def test_binary_highly_compressible():
    """Highly compressible binary data shows good ratio"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "zeros.dat")
        outfile = os.path.join(tmpdir, "zeros.blz")
        
        data = b'\x00' * 1000
        with open(infile, 'wb') as f:
            f.write(data)
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr
        # Check for the complete statistics line
        lines = output.strip().split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        assert stats_line == "in 1000 out 30 ratio 3% time 0.00"

def test_binary_safe_decompressor():
    """Decompress binary data with safe decompressor"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "binary.dat")
        compressed = os.path.join(tmpdir, "binary.blz")
        decompressed = os.path.join(tmpdir, "binary_out.dat")
        
        data = bytes(range(256))
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, original, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "-s", compressed, decompressed], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        
        with open(decompressed, 'rb') as f:
            result_data = f.read()
        assert result_data == data

def test_binary_with_level_9():
    """Compress binary data with level 9"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "binary.dat")
        compressed = os.path.join(tmpdir, "binary.blz")
        decompressed = os.path.join(tmpdir, "binary_out.dat")
        
        data = bytes(range(256))
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, "-9", original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result_data = f.read()
        assert result_data == data

def test_binary_with_optimal():
    """Compress binary data with optimal compression"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "binary.dat")
        compressed = os.path.join(tmpdir, "binary.blz")
        decompressed = os.path.join(tmpdir, "binary_out.dat")
        
        # Create binary data with patterns
        data = bytes(range(128)) * 2
        with open(original, 'wb') as f:
            f.write(data)
        
        subprocess.run([EXE, "--optimal", original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            result_data = f.read()
        assert result_data == data
