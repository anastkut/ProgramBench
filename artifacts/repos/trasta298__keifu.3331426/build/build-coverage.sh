#!/usr/bin/env bash
set -euo pipefail

# Change to the directory containing this script
cd "$(dirname "$0")"

# Build keifu with coverage instrumentation
RUSTFLAGS="-C instrument-coverage" cargo build --release -j "$(nproc)"

# Create output directory
mkdir -p taskgen-out

# Copy the coverage-instrumented executable
cp target/release/keifu taskgen-out/executable-cov
