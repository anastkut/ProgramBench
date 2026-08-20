"""Tests for BriefLZ file format version field."""

import os
import subprocess
import tempfile
import struct

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_version_field_present():
    """Verify version field is present in header."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file
        with open(input_file, "w") as f:
            f.write("Version test data\n")
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(24)
        
        # Bytes 4-7 contain version (big-endian)
        version = struct.unpack('>I', header[4:8])[0]
        
        # Version should be exactly 1 based on probe data
        assert version == 1


def test_version_consistency():
    """Verify version field is consistent across different compressions."""
    with tempfile.TemporaryDirectory() as tmpdir:
        versions = []
        
        # Compress multiple files
        for i in range(5):
            input_file = os.path.join(tmpdir, f"input_{i}.txt")
            output_file = os.path.join(tmpdir, f"output_{i}.blz")
            
            with open(input_file, "w") as f:
                f.write(f"Test data {i}\n" * 100)
            
            # Compress
            result = subprocess.run(
                [EXE, input_file, output_file],
                capture_output=True
            )
            
            assert result.returncode == 0
            
            # Read version (big-endian)
            with open(output_file, "rb") as f:
                header = f.read(8)
            
            version = struct.unpack('>I', header[4:8])[0]
            versions.append(version)
        
        # Assert we have exactly 5 versions
        assert len(versions) == 5
        
        # All versions should be the same
        assert len(set(versions)) == 1
        
        # And they should all be version 1
        assert versions[0] == 1


def test_version_with_different_compression_levels():
    """Verify version field is same regardless of compression level."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        
        # Create input file
        with open(input_file, "w") as f:
            f.write("Test data for version check\n" * 50)
        
        versions = []
        
        # Test with different compression levels
        for level in ["-1", "-9"]:
            output_file = os.path.join(tmpdir, f"output{level}.blz")
            
            # Compress
            result = subprocess.run(
                [EXE, level, input_file, output_file],
                capture_output=True
            )
            
            assert result.returncode == 0
            
            # Read version (big-endian)
            with open(output_file, "rb") as f:
                header = f.read(8)
            
            version = struct.unpack('>I', header[4:8])[0]
            versions.append(version)
        
        # All versions should be the same
        assert versions[0] == versions[1]
        
        # And they should be version 1
        assert versions[0] == 1


def test_version_with_checksum():
    """Verify version field is present when using checksum."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file
        with open(input_file, "w") as f:
            f.write("Checksum version test\n" * 100)
        
        # Compress with checksum
        result = subprocess.run(
            [EXE, "-c", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[:4] == b'blz\x1a'
        
        # Bytes 4-7 contain version (big-endian)
        version = struct.unpack('>I', header[4:8])[0]
        
        # Version should be 1
        assert version == 1


def test_version_with_block_size():
    """Verify version field is present when using custom block size."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file
        with open(input_file, "w") as f:
            f.write("Block size version test\n" * 100)
        
        # Compress with custom block size
        result = subprocess.run(
            [EXE, "-b", "4k", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(24)
        
        # Verify signature
        assert header[:4] == b'blz\x1a'
        
        # Bytes 4-7 contain version (big-endian)
        version = struct.unpack('>I', header[4:8])[0]
        
        # Version should be 1
        assert version == 1


def test_version_with_optimal_compression():
    """Verify version field with optimal compression mode."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create a file
        with open(input_file, "w") as f:
            f.write("Optimal compression version test\n" * 50)
        
        # Compress with optimal mode
        result = subprocess.run(
            [EXE, "--optimal", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Read header
        with open(output_file, "rb") as f:
            header = f.read(8)
        
        # Bytes 4-7 contain version (big-endian)
        version = struct.unpack('>I', header[4:8])[0]
        
        # Version should be 1
        assert version == 1
