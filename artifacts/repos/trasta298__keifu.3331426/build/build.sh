#!/usr/bin/env bash
set -euo pipefail

# Change to the directory containing this script
cd "$(dirname "$0")"

# Build keifu in release mode
cargo build --release -j "$(nproc)"

# Create output directory
mkdir -p taskgen-out

# Copy the executable
cp target/release/keifu taskgen-out/executable
