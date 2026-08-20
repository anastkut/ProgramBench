import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_roundtrip_simple_text():
    """Compress and decompress simple text preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "original.txt")
        compressed = os.path.join(tmpdir, "compressed.blz")
        decompressed = os.path.join(tmpdir, "decompressed.txt")
        
        original_content = b"Hello, World!\n"
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        result = subprocess.run([EXE, original, compressed], 
                              capture_output=True, text=True)
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run([EXE, "-d", compressed, decompressed], 
                              capture_output=True, text=True)
        assert result.returncode == 0
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_binary_data():
    """Compress and decompress binary data preserves all bytes"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "binary.dat")
        compressed = os.path.join(tmpdir, "binary.blz")
        decompressed = os.path.join(tmpdir, "binary_out.dat")
        
        # Create binary data with all byte values 0-255
        original_content = bytes(range(256))
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_repetitive_data():
    """Compress and decompress highly repetitive data preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "repeat.txt")
        compressed = os.path.join(tmpdir, "repeat.blz")
        decompressed = os.path.join(tmpdir, "repeat_out.txt")
        
        # Create highly repetitive data
        original_content = b"A" * 1000
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_multiline_text():
    """Compress and decompress multiline text preserves newlines"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "multiline.txt")
        compressed = os.path.join(tmpdir, "multiline.blz")
        decompressed = os.path.join(tmpdir, "multiline_out.txt")
        
        original_content = b"Line 1\nLine 2\nLine 3\nLine 4\n"
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_with_level_9():
    """Compress with level 9 and decompress preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "data.txt")
        compressed = os.path.join(tmpdir, "data.blz")
        decompressed = os.path.join(tmpdir, "data_out.txt")
        
        original_content = b"The quick brown fox jumps over the lazy dog.\n" * 10
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress with level 9
        subprocess.run([EXE, "-9", original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_mixed_content():
    """Compress and decompress mixed text and binary preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "mixed.dat")
        compressed = os.path.join(tmpdir, "mixed.blz")
        decompressed = os.path.join(tmpdir, "mixed_out.dat")
        
        # Mix of text and binary data
        original_content = b"Text\x00\x01\x02\xFF\xFEMore text\n\r\t"
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_larger_file():
    """Compress and decompress larger file preserves content"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "large.txt")
        compressed = os.path.join(tmpdir, "large.blz")
        decompressed = os.path.join(tmpdir, "large_out.txt")
        
        # Create a larger file (10KB)
        original_content = b"Lorem ipsum dolor sit amet, consectetur adipiscing elit.\n" * 200
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_pattern_with_matches():
    """Compress and decompress data with repeating patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "pattern.txt")
        compressed = os.path.join(tmpdir, "pattern.blz")
        decompressed = os.path.join(tmpdir, "pattern_out.txt")
        
        # Create data with repeating patterns that trigger match heuristics
        original_content = b"ABCDEFGH" * 50 + b"IJKLMNOP" * 50
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_overlapping_patterns():
    """Compress and decompress data with overlapping patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "overlap.txt")
        compressed = os.path.join(tmpdir, "overlap.blz")
        decompressed = os.path.join(tmpdir, "overlap_out.txt")
        
        # Create data with overlapping patterns
        original_content = b"ABCABC" * 100 + b"DEFDEF" * 100
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_with_safe_decompressor():
    """Compress and decompress using safe decompressor"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "data.txt")
        compressed = os.path.join(tmpdir, "data.blz")
        decompressed = os.path.join(tmpdir, "data_out.txt")
        
        original_content = b"The quick brown fox jumps over the lazy dog.\n" * 20
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress with safe mode
        subprocess.run([EXE, "-d", "-s", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_varied_lengths():
    """Compress and decompress data with varied match lengths"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "varied.txt")
        compressed = os.path.join(tmpdir, "varied.blz")
        decompressed = os.path.join(tmpdir, "varied_out.txt")
        
        # Create data with varied repetition lengths
        original_content = b"A" * 10 + b"B" * 20 + b"C" * 30 + b"D" * 40 + b"E" * 50
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_complex_pattern():
    """Compress and decompress complex repeating pattern"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "complex.txt")
        compressed = os.path.join(tmpdir, "complex.blz")
        decompressed = os.path.join(tmpdir, "complex_out.txt")
        
        # Create complex pattern that might trigger different match heuristics
        pattern = b"0123456789" * 10
        original_content = pattern + pattern + pattern
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_short_matches():
    """Compress and decompress data with short matches"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "short.txt")
        compressed = os.path.join(tmpdir, "short.blz")
        decompressed = os.path.join(tmpdir, "short_out.txt")
        
        # Create data with short repeating patterns
        original_content = b"AB" * 200 + b"CD" * 200 + b"EF" * 200
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_long_matches():
    """Compress and decompress data with long matches"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "long.txt")
        compressed = os.path.join(tmpdir, "long.blz")
        decompressed = os.path.join(tmpdir, "long_out.txt")
        
        # Create data with long repeating patterns
        pattern = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        original_content = pattern * 100
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_near_offset():
    """Compress and decompress data with near offset matches"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "near.txt")
        compressed = os.path.join(tmpdir, "near.blz")
        decompressed = os.path.join(tmpdir, "near_out.txt")
        
        # Create data where matches are at nearby offsets
        original_content = b"ABC" + b"X" * 5 + b"ABC" + b"Y" * 5 + b"ABC"
        original_content = original_content * 50
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_far_offset():
    """Compress and decompress data with far offset matches"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "far.txt")
        compressed = os.path.join(tmpdir, "far.blz")
        decompressed = os.path.join(tmpdir, "far_out.txt")
        
        # Create data where matches are at distant offsets
        original_content = b"PATTERN" + b"X" * 1000 + b"PATTERN" + b"Y" * 1000 + b"PATTERN"
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress
        subprocess.run([EXE, original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content

def test_roundtrip_with_optimal_mode():
    """Compress with optimal mode and decompress"""
    with tempfile.TemporaryDirectory() as tmpdir:
        original = os.path.join(tmpdir, "optimal.txt")
        compressed = os.path.join(tmpdir, "optimal.blz")
        decompressed = os.path.join(tmpdir, "optimal_out.txt")
        
        # Create data that benefits from optimal compression
        original_content = b"The quick brown fox " * 100
        with open(original, 'wb') as f:
            f.write(original_content)
        
        # Compress with optimal mode
        subprocess.run([EXE, "--optimal", original, compressed], check=True)
        
        # Decompress
        subprocess.run([EXE, "-d", compressed, decompressed], check=True)
        
        # Verify content matches
        with open(decompressed, 'rb') as f:
            decompressed_content = f.read()
        assert decompressed_content == original_content
