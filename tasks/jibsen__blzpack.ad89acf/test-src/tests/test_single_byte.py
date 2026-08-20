import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_compress_single_byte():
    """Compress a single-byte file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "single.txt")
        outfile = os.path.join(tmpdir, "single.blz")
        
        with open(infile, 'wb') as f:
            f.write(b"A")
        
        result = subprocess.run([EXE, infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Read the compressed file and verify exact bytes
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        assert compressed_data == bytes.fromhex("626c7a1a000000010000000100000000000000010000000041")

def test_decompress_single_byte():
    """Decompress a single-byte compressed file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "single.blz")
        outfile = os.path.join(tmpdir, "single.txt")
        
        # Write the compressed single-byte file
        with open(infile, 'wb') as f:
            f.write(bytes.fromhex("626c7a1a000000010000000100000000000000010000000041"))
        
        result = subprocess.run([EXE, "-d", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""
        
        # Verify decompressed content
        with open(outfile, 'rb') as f:
            content = f.read()
        assert content == b"A"

def test_roundtrip_single_byte():
    """Compress and decompress single byte preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "original.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        decompressed = os.path.join(tmpdir, "decompressed.txt")
        
        with open(original, 'wb') as f:
            f.write(b"X")
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            content = f.read()
        assert content == b"X"

def test_single_byte_different_values():
    """Compress different single-byte values"""
    with tempfile.TemporaryDirectory() as tmpdir:
        for byte_val in [0x00, 0x41, 0x7F, 0xFF]:
            infile = os.path.join(tmpdir, f"byte_{byte_val:02x}.txt")
            outfile = os.path.join(tmpdir, f"byte_{byte_val:02x}.blz")
            decompressed = os.path.join(tmpdir, f"byte_{byte_val:02x}_out.txt")
            
            # Write single byte
            with open(infile, 'wb') as f:
                f.write(bytes([byte_val]))
            
            # Compress
            subprocess.run([EXE, infile, outfile], check=True)
            
            # Decompress
            subprocess.run([EXE, "-d", outfile, decompressed], check=True)
            
            # Verify content matches
            with open(decompressed, 'rb') as f:
                content = f.read()
            assert content == bytes([byte_val])

def test_single_byte_verbose():
    """Compress single byte with verbose mode shows stats"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "single.txt")
        outfile = os.path.join(tmpdir, "single.blz")
        
        with open(infile, 'wb') as f:
            f.write(b"Z")
        
        result = subprocess.run([EXE, "-v", infile, outfile], 
                              capture_output=True, text=True)
        
        assert result.returncode == 0
        output = result.stderr.strip()
        lines = output.split('\n')
        assert len(lines) == 2
        stats_line = lines[1]
        assert stats_line.startswith("in 1 out ")
        parts = stats_line.split()
        assert parts[0] == "in"
        assert parts[1] == "1"
        assert parts[2] == "out"

def test_single_byte_header_structure():
    """Single byte compression produces correct header structure"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "single.txt")
        outfile = os.path.join(tmpdir, "single.blz")
        
        with open(infile, 'wb') as f:
            f.write(b"B")
        
        subprocess.run([EXE, infile, outfile], check=True)
        
        # Read the compressed file
        with open(outfile, 'rb') as f:
            compressed_data = f.read()
        
        # Verify header structure
        assert len(compressed_data) == 25
        assert compressed_data[:4] == b'blz\x1a'  # Signature
        # Last byte should be 'B' (0x42)
        assert compressed_data[-1] == 0x42

def test_single_byte_with_level_9():
    """Compress single byte with level 9"""
    with tempfile.TemporaryDirectory() as tmpdir:
        infile = os.path.join(tmpdir, "single.txt")
        outfile = os.path.join(tmpdir, "single.blz")
        decompressed = os.path.join(tmpdir, "decompressed.txt")
        
        with open(infile, 'wb') as f:
            f.write(b"M")
        
        # Compress with level 9
        subprocess.run([EXE, "-9", infile, outfile], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", outfile, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            content = f.read()
        assert content == b"M"
