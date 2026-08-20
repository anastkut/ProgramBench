import os
import subprocess

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")

def test_version_flag():
    """--version displays version and copyright information"""
    result = subprocess.run(
        [EXE, "--version"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    assert len(lines) == 6
    assert lines[0] == "blzpack 1.3.0"
    assert "Copyright (c) 2002-2020 Joergen Ibsen" in result.stdout
    assert "Licensed under the zlib license (Zlib)." in result.stdout

def test_version_short_flag():
    """-V displays version and copyright information"""
    result = subprocess.run(
        [EXE, "-V"],
        capture_output=True,
        text=True
    )
    
    assert result.returncode == 0
    lines = result.stdout.strip().split('\n')
    assert len(lines) == 6
    assert lines[0] == "blzpack 1.3.0"
    assert "Copyright (c) 2002-2020 Joergen Ibsen" in result.stdout
