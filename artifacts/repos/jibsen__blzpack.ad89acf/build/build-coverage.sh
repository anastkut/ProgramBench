#!/usr/bin/env bash
set -euo pipefail

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create build directory for coverage
rm -rf build-coverage
mkdir -p build-coverage
cd build-coverage

# Configure with CMake and coverage flags
cmake -DCMAKE_BUILD_TYPE=Debug \
      -DCMAKE_C_FLAGS_DEBUG='-g -O0 --coverage' \
      ..

# Build with all available cores
cmake --build . --config Debug -j "$(nproc)"

# Create output directory and copy the executable
cd "$SCRIPT_DIR"
mkdir -p taskgen-out
cp build-coverage/blzpack taskgen-out/executable-cov
chmod +x taskgen-out/executable-cov
