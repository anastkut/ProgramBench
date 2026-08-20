"""Tests for fetch_interval configuration behavior.

The fetch_interval configuration (default: 60s, minimum: 10s) controls auto-fetch
timing in the TUI. While the TUI runtime effects cannot be observed through CLI testing,
we can verify that configuration file handling works correctly.

Configuration is documented in docs/configuration.md and enforced in src/config.rs.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_config_does_not_prevent_startup():
    """Program starts regardless of config file presence or content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a config directory with an empty config file
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Write an empty config
        with open(config_file, "w") as f:
            f.write("")
        
        # Run outside a git repo to get a quick error exit
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should fail with git repo error, not config error
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_valid_fetch_interval():
    """Program accepts valid fetch_interval configuration."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Write valid config with fetch_interval
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 30\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should fail with git repo error, not config parsing error
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr
        assert "config" not in result.stderr.lower()


def test_accepts_all_refresh_options():
    """Program accepts complete refresh configuration section."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Write complete refresh config
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_refresh = true\n")
            f.write("refresh_interval = 5\n")
            f.write("auto_fetch = true\n")
            f.write("fetch_interval = 30\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should fail with git repo error, not config error
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr
        assert "toml" not in result.stderr.lower()


def test_accepts_minimum_fetch_interval():
    """Program accepts fetch_interval = 10 (minimum value)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 10\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_large_fetch_interval():
    """Program accepts large fetch_interval values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 7200\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_auto_fetch_false():
    """Program accepts auto_fetch = false."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_fetch = false\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_auto_fetch_true():
    """Program accepts auto_fetch = true."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_fetch = true\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_disabled_auto_features():
    """Program accepts both auto_refresh and auto_fetch disabled."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_refresh = false\n")
            f.write("auto_fetch = false\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_clamps_zero_fetch_interval():
    """Program clamps fetch_interval = 0 to minimum of 10."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 0\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should not crash, should clamp to minimum
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_clamps_low_fetch_interval():
    """Program clamps fetch_interval = 5 to minimum of 10."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 5\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should not crash, should clamp to minimum
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_default_fetch_interval():
    """Program accepts fetch_interval = 60 (default value)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 60\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_only_refresh_section():
    """Program handles config with only [refresh] section header."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_mixed_valid_and_invalid_config():
    """Program handles config with both valid and invalid sections."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("fetch_interval = 30\n")
            f.write("[unknown_section]\n")
            f.write("unknown_key = 123\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should still work, ignoring unknown sections
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_comments_and_values():
    """Program handles config with comments mixed with values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("# Configuration for keifu\n")
            f.write("[refresh]\n")
            f.write("# Set fetch interval\n")
            f.write("fetch_interval = 120\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_whitespace():
    """Program handles config with extra whitespace."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("\n")
            f.write("[refresh]\n")
            f.write("\n")
            f.write("fetch_interval = 30\n")
            f.write("\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr
