import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_level_2_compresses():
    """Level 2 compression produces valid output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"The quick brown fox jumps over the lazy dog.\n" * 5
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 2
        result = subprocess.run(
            [EXE, "-2", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_5_compresses():
    """Level 5 compression produces valid output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"Intermediate compression level test.\n" * 10
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 5
        result = subprocess.run(
            [EXE, "-5", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_level_8_compresses():
    """Level 8 compression produces valid output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        test_data = b"High compression level test data.\n" * 15
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Compress with level 8
        result = subprocess.run(
            [EXE, "-8", input_file, compressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", compressed_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        with open(output_file, "rb") as f:
            decompressed_data = f.read()
        assert decompressed_data == test_data

def test_all_intermediate_levels():
    """All intermediate levels 2-8 produce valid compressed output"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        
        test_data = b"Testing all compression levels from 2 to 8.\n" * 20
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Test each level from 2 to 8
        levels = list(range(2, 9))
        assert len(levels) == 7
        
        for level in levels:
            compressed_file = os.path.join(tmpdir, f"compressed_{level}.blz")
            output_file = os.path.join(tmpdir, f"output_{level}.txt")
            
            # Compress
            result = subprocess.run(
                [EXE, f"-{level}", input_file, compressed_file],
                capture_output=True
            )
            assert result.returncode == 0
            
            # Decompress
            result = subprocess.run(
                [EXE, "-d", compressed_file, output_file],
                capture_output=True
            )
            assert result.returncode == 0
            
            # Verify
            with open(output_file, "rb") as f:
                decompressed_data = f.read()
            assert decompressed_data == test_data

def test_intermediate_levels_with_complex_patterns():
    """Intermediate levels handle complex repeating patterns"""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "complex.txt")
        
        # Create complex pattern data
        test_data = (b"pattern1" * 15 + b"pattern2" * 15 + 
                     b"pattern1" * 15 + b"pattern3" * 15)
        with open(input_file, "wb") as f:
            f.write(test_data)
        
        # Test with levels 3, 5, 7
        for level in [3, 5, 7]:
            compressed_file = os.path.join(tmpdir, f"complex_{level}.blz")
            output_file = os.path.join(tmpdir, f"output_{level}.txt")
            
            # Compress
            result = subprocess.run(
                [EXE, f"-{level}", input_file, compressed_file],
                capture_output=True
            )
            assert result.returncode == 0
            
            # Decompress
            subprocess.run([EXE, "-d", compressed_file, output_file], capture_output=True)
            
            # Verify
            with open(output_file, "rb") as f:
                decompressed_data = f.read()
            assert decompressed_data == test_data
