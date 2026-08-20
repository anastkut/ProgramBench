import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_lossless_text_data():
    """Compression and decompression preserves text data exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"The quick brown fox jumps over the lazy dog.\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_binary_data():
    """Compression and decompression preserves binary data exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "binary.bin")
        compressed_file = os.path.join(tmpdir, "binary.blz")
        output_file = os.path.join(tmpdir, "output.bin")
        
        # Create binary data with all byte values
        test_data = bytes(range(256))
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_repetitive_data():
    """Compression and decompression preserves highly repetitive data exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "repeat.txt")
        compressed_file = os.path.join(tmpdir, "repeat.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create highly repetitive data
        test_data = b"A" * 1000
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_mixed_content():
    """Compression and decompression preserves mixed content exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "mixed.dat")
        compressed_file = os.path.join(tmpdir, "mixed.blz")
        output_file = os.path.join(tmpdir, "output.dat")
        
        # Create mixed content: text, binary, repetitive
        test_data = b"Hello World!\n" + bytes(range(50)) + b"X" * 100 + b"\n\r\t\0"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_with_different_compression_levels():
    """All compression levels preserve data exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        
        test_data = b"Test data for different compression levels.\n" * 10
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Test with level 1, 9, and optimal
        for level_flag in ["-1", "-9", "--optimal"]:
            compressed_file = os.path.join(tmpdir, f"compressed_{level_flag}.blz")
            output_file = os.path.join(tmpdir, f"output_{level_flag}.txt")
            
            # Compress
            result = subprocess.run(
                [EXE, level_flag, input_file, compressed_file],
                capture_output=True
            )
            assert result.returncode == 0
            
            # Decompress
            result = subprocess.run(
                [EXE, "-d", compressed_file, output_file],
                capture_output=True
            )
            assert result.returncode == 0
            
            # Verify byte-for-byte identical
            with open(output_file, "rb") as f:
                decompressed_data = f.read()
            assert decompressed_data == test_data

def test_lossless_null_bytes():
    """Compression and decompression preserves null bytes exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "nulls.bin")
        compressed_file = os.path.join(tmpdir, "nulls.blz")
        output_file = os.path.join(tmpdir, "output.bin")
        
        # Create data with null bytes
        test_data = b"Before\x00\x00\x00After\x00End"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_large_file():
    """Compression and decompression preserves larger files exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "large.txt")
        compressed_file = os.path.join(tmpdir, "large.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create larger file (5KB)
        test_data = b"Line of text for testing.\n" * 200
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_lossless_with_safe_decompressor():
    """Safe decompressor preserves data exactly"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Testing safe decompressor mode.\n" * 10
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress with safe flag
        result = subprocess.run(
            [EXE, "-d", "-s", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify byte-for-byte identical
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_safe_decompressor_detects_truncated_file():
    """Safe decompressor detects truncated compressed file"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        corrupted_file = os.path.join(tmpdir, "corrupted.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Data to be compressed and then truncated.\n"
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress
        subprocess.run([EXE, input_file, compressed_file], capture_output=True)
        
        # Truncate the compressed file
        with open(compressed_file, "rb") as f:
            compressed_data = f.read()
        with open(corrupted_file, "wb") as f:
            f.write(compressed_data[:len(compressed_data) - 5])
        
        # Try to decompress with safe flag - should fail
        result = subprocess.run(
            [EXE, "-d", "-s", corrupted_file, output_file],
            capture_output=True
        )
        assert result.returncode == 1
        assert b"error reading block from compressed file" in result.stderr
