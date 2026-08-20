"""Tests for text file compression."""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_compress_repeated_sentence():
    """Compress a text file with repeated sentences."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        
        # Create file with repeated sentence
        sentence = "The quick brown fox jumps over the lazy dog. "
        text = sentence * 100
        with open(input_file, "w") as f:
            f.write(text)
        
        # Compress with verbose mode
        result = subprocess.run(
            [EXE, "-v", input_file, output_file],
            capture_output=True,
            text=True
        )
        
        assert result.returncode == 0
        
        # Check compression ratio is very low
        lines = result.stderr.strip().split('\n')
        stats_line = lines[-1]
        # Check the full stats line
        assert stats_line == "in 4500 out 80 ratio 1% time 0.00"
        
        # Extract ratio percentage
        ratio_part = stats_line.split("ratio")[1].split("%")[0].strip()
        ratio = int(ratio_part)
        
        # Should achieve good compression (ratio < 10%)
        assert ratio < 10


def test_compress_text_decompresses_correctly():
    """Verify that compressed text decompresses correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        compressed_file = os.path.join(tmpdir, "compressed.blz")
        output_file = os.path.join(tmpdir, "output.txt")
        
        # Create text file
        original_text = "The quick brown fox jumps over the lazy dog. " * 100
        with open(input_file, "w") as f:
            f.write(original_text)
        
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
        
        # Verify decompressed text matches original
        with open(output_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_paragraph_text():
    """Compress a text file with natural language paragraphs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create text with repeated paragraphs
        paragraph = """Lorem ipsum dolor sit amet, consectetur adipiscing elit.
Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.
Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris.
"""
        original_text = paragraph * 50
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify decompressed text matches original
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_text_with_newlines():
    """Compress text with various newline patterns."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create text with newlines
        lines = ["Line number " + str(i) for i in range(1000)]
        original_text = "\n".join(lines) + "\n"
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify decompressed text matches original
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_text_with_special_characters():
    """Compress text containing special characters."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create text with special characters
        original_text = "Hello! @#$%^&*() World? " * 200
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify decompressed text matches original
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_empty_lines():
    """Compress text with many empty lines."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create text with empty lines
        original_text = "\n" * 1000
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress
        result = subprocess.run(
            [EXE, input_file, output_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Decompress
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        assert result.returncode == 0
        
        # Verify decompressed text matches original
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_with_varying_match_distances():
    """Compress text with patterns at varying distances to trigger match heuristics."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create data with patterns at different distances
        # This should trigger different match comparison paths
        part1 = "PATTERN" * 10
        filler = "X" * 100
        part2 = "PATTERN" * 10
        original_text = part1 + filler + part2 + filler + part1
        
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress with optimal mode to trigger more match comparisons
        result = subprocess.run(
            [EXE, "--optimal", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text


def test_compress_alternating_patterns():
    """Compress text with alternating patterns to trigger next match comparisons."""
    with tempfile.TemporaryDirectory() as tmpdir:
        input_file = os.path.join(tmpdir, "input.txt")
        output_file = os.path.join(tmpdir, "output.blz")
        decompressed_file = os.path.join(tmpdir, "decompressed.txt")
        
        # Create alternating patterns that should trigger next match comparisons
        original_text = ""
        for i in range(100):
            original_text += "ABCDEFGHIJ" + "K" * (i % 5)
        
        with open(input_file, "w") as f:
            f.write(original_text)
        
        # Compress with level 9
        result = subprocess.run(
            [EXE, "-9", input_file, output_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        # Decompress and verify
        result = subprocess.run(
            [EXE, "-d", output_file, decompressed_file],
            capture_output=True
        )
        
        assert result.returncode == 0
        
        with open(decompressed_file, "r") as f:
            decompressed_text = f.read()
        
        assert decompressed_text == original_text
