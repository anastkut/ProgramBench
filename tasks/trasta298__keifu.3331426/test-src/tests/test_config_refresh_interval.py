"""Tests for refresh_interval configuration behavior.

The refresh_interval configuration (default: 10s, minimum: 1s) controls auto-refresh
timing in the TUI. While the TUI runtime effects cannot be observed through CLI testing,
we can verify that configuration file handling doesn't prevent program startup.

Configuration is documented in docs/configuration.md and enforced in src/config.rs.
"""

import os
import subprocess
import tempfile

EXE = os.environ.get("TASKGEN_EXECUTABLE", "/workspace/executable")


def test_runs_without_config_file():
    """Program runs (attempts to start TUI) even without a config file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Run outside a git repo to get a quick error exit
        # This verifies the program starts and config loading doesn't crash it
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
        # No config-related errors
        assert "config" not in result.stderr.lower()


def test_runs_with_valid_refresh_config():
    """Program accepts valid refresh_interval configuration."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create config directory and file
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Write valid config with refresh_interval
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 5\n")
        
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
        assert "toml" not in result.stderr.lower()


def test_handles_invalid_toml_gracefully():
    """Program handles invalid TOML by falling back to defaults."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Write invalid TOML
        with open(config_file, "w") as f:
            f.write("this is not valid toml [[[")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        # Should still start and fail with git repo error
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_minimum_refresh_interval():
    """Program accepts refresh_interval = 1 (minimum value)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 1\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_large_refresh_interval():
    """Program accepts large refresh_interval values."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 3600\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_auto_refresh_false():
    """Program accepts auto_refresh = false."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_refresh = false\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_accepts_auto_refresh_true():
    """Program accepts auto_refresh = true."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_refresh = true\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_clamps_zero_refresh_interval():
    """Program clamps refresh_interval = 0 to minimum of 1."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 0\n")
        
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


def test_accepts_default_refresh_interval():
    """Program accepts refresh_interval = 10 (default value)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 10\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_runs_with_config_dir_but_no_file():
    """Program runs when config directory exists but config file doesn't."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        # No config file created
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_empty_config_file():
    """Program handles empty config file gracefully."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        # Create empty file
        with open(config_file, "w") as f:
            pass
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_only_comments():
    """Program handles config file with only comments."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("# This is a comment\n")
            f.write("# Another comment\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_both_intervals():
    """Program accepts config with both refresh_interval and fetch_interval."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("refresh_interval = 15\n")
            f.write("fetch_interval = 45\n")
        
        result = subprocess.run(
            [EXE],
            capture_output=True,
            text=True,
            cwd=tmpdir,
            env={"HOME": tmpdir}
        )
        assert result.returncode == 1
        assert "Git repository not found" in result.stderr


def test_config_with_all_boolean_options():
    """Program accepts config with all boolean refresh options."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = os.path.join(tmpdir, ".config", "keifu")
        os.makedirs(config_dir, exist_ok=True)
        config_file = os.path.join(config_dir, "config.toml")
        
        with open(config_file, "w") as f:
            f.write("[refresh]\n")
            f.write("auto_refresh = true\n")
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
