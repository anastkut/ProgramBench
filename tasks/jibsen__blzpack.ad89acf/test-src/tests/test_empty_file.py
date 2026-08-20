import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_empty_file():
    """Compress an empty file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "empty.txt")
        outfile = os.path.join(tmpdir, "empty.blz")
        
        # Create empty file
        open(infile, 'w').close()
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Read the compressed file
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data == b""

def test_compress_empty_file_verbose():
    """Compress empty file with verbose mode shows zero stats"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "empty.txt")
        outfile = os.path.join(tmpdir, "empty.blz")
        
        open(infile, 'w').close()
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr.strip()
        # Empty file has no progress indicator
        assert output == "in 0 out 0 ratio 0% time 0.00"

def test_decompress_empty_file():
    """Decompress an empty compressed file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "empty.txt")
        compressed = os.path.join(tmpdir, "empty.blz")
        outfile = os.path.join(tmpdir, "empty_out.txt")
        
        open(infile, 'w').close()
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        with open(outfile, 'rb') as f:
            content = f.read()
        assert content == b""

def test_decompress_empty_file_verbose():
    """Decompress empty file with verbose mode shows zero stats"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "empty.txt")
        compressed = os.path.join(tmpdir, "empty.blz")
        outfile = os.path.join(tmpdir, "empty_out.txt")
        
        open(infile, 'w').close()
        subprocess.run([EXE, infile, compressed], check=True)
        
        result = subprocess.run([EXE, "-d", "-v", compressed, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr.strip()
        assert output == "in 0 out 0 ratio 0% time 0.00"

def test_roundtrip_empty_file():
    """Roundtrip empty file preserves emptiness"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "empty.txt")
        compressed = os.path.join(tmpdir, "empty.blz")
        decompressed = os.path.join(tmpdir, "empty_out.txt")
        
        open(original, 'w').close()
        
        subprocess.run([EXE, original, compressed], check=True)
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        with open(decompressed, 'rb') as f:
            content = f.read()
        assert content == b""

def test_empty_file_compressed_size():
    """Empty file compression produces an empty file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "empty.txt")
        outfile = os.path.join(tmpdir, "empty.blz")
        
        open(infile, 'w').close()
        
        subprocess.run([EXE, infile, outfile], check=True)
        
        # Read the compressed file
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data == b""
