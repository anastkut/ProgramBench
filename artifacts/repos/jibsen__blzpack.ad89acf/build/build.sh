#!/usr/bin/env bash
set -euo pipefail

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create build directory
rm -rf build
mkdir -p build
cd build

# Configure with CMake
cmake -DCMAKE_BUILD_TYPE=Release ..

# Build with all available cores
cmake --build . --config Release -j "$(nproc)"

# Create output directory and copy the executable
cd "$SCRIPT_DIR"
mkdir -p taskgen-out
cp build/blzpack taskgen-out/executable
chmod +x taskgen-out/executable
