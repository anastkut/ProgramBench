#!/bin/bash
set -euo pipefail

# Navigate to the source directory (where this script is located)
cd "$(dirname "$0")"

# Configure the build
./configure

# Build sqldiff
make -j"$(nproc)" sqldiff

# Create output directory
mkdir -p taskgen-out

# Copy the executable
cp sqldiff taskgen-out/executable

# Verify it works
./taskgen-out/executable --help > /dev/null
