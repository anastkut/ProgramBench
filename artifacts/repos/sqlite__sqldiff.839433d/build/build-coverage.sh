#!/bin/bash
set -euo pipefail

# Navigate to the source directory (where this script is located)
cd "$(dirname "$0")"

# Clean previous build
make clean 2>/dev/null || true
rm -rf taskgen-out

# Configure the build
./configure

# Build sqlite3.c and sqlite3.o with coverage flags
make -j"$(nproc)" sqlite3.c

# Compile sqlite3.o with coverage instrumentation
gcc -DNDEBUG -fPIC -O2 -g --coverage \
    -DSQLITE_ENABLE_MATH_FUNCTIONS -DSQLITE_ENABLE_PERCENTILE \
    -DSQLITE_HAVE_ZLIB=1 -DSQLITE_THREADSAFE=1 \
    -D_HAVE_SQLITE_CONFIG_H -DBUILD_sqlite \
    -I. -Isrc -Iext/rtree -Iext/icu -Iext/fts3 -Iext/session -Iext/misc \
    -c sqlite3.c -o sqlite3-cov.o

# Build sqldiff with coverage instrumentation
gcc -DNDEBUG -fPIC -O2 -g --coverage \
    -DSQLITE_ENABLE_MATH_FUNCTIONS -DSQLITE_ENABLE_PERCENTILE \
    -DSQLITE_HAVE_ZLIB=1 -DSQLITE_THREADSAFE=1 \
    -D_HAVE_SQLITE_CONFIG_H -DBUILD_sqlite \
    -I. -Isrc -Iext/rtree -Iext/icu -Iext/fts3 -Iext/session -Iext/misc \
    -o sqldiff-cov tool/sqldiff.c sqlite3-cov.o \
    -Wl,-rpath,/usr/local/lib -lm -lz

# Create output directory
mkdir -p taskgen-out

# Copy the executable
cp sqldiff-cov taskgen-out/executable-cov

# Verify it works
./taskgen-out/executable-cov --help > /dev/null
