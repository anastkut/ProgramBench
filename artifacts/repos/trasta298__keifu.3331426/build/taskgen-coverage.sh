#!/usr/bin/env bash
set -euo pipefail

# Change to the directory containing this script
cd "$(dirname "$0")"

# Find llvm tools
LLVM_PROFDATA=$(find $(rustc --print sysroot) -name llvm-profdata 2>/dev/null | head -1)
LLVM_COV=$(find $(rustc --print sysroot) -name llvm-cov 2>/dev/null | head -1)

# Merge profraw files into profdata
$LLVM_PROFDATA merge -sparse *.profraw -o merged.profdata 2>/dev/null || true

# Export coverage data as JSON to a temporary file
$LLVM_COV export taskgen-out/executable-cov --instr-profile=merged.profdata --format=text 2>/dev/null > /tmp/coverage_export.json

# Parse the JSON and extract coverage information
python3 <<'PYTHON'
import json
import sys
import os

# Read coverage JSON from file
with open('/tmp/coverage_export.json', 'r') as f:
    coverage_data = json.load(f)

# Get the source directory (current working directory)
src_dir = os.getcwd()

# Filter files to only include project source (exclude dependencies and stdlib)
project_files = []
for file_data in coverage_data['data'][0]['files']:
    filename = file_data['filename']
    # Only include files from current_dir/src/
    if filename.startswith(src_dir + '/src/'):
        project_files.append(file_data)

# Calculate total coverage and find uncovered regions
total_lines = 0
covered_lines = 0
uncovered_regions = []

for file_data in project_files:
    filename = file_data['filename']
    summary = file_data['summary']
    
    lines_count = summary['lines']['count']
    lines_covered = summary['lines']['covered']
    
    total_lines += lines_count
    covered_lines += lines_covered
    
    # Extract relative path
    rel_path = filename.replace(src_dir + '/', '')
    
    # Parse segments to find uncovered line ranges
    segments = file_data.get('segments', [])
    
    # Build a list of uncovered line ranges
    uncovered_ranges = []
    current_range_start = None
    
    for i, segment in enumerate(segments):
        line = segment[0]
        count = segment[2]
        is_region_entry = segment[3]
        
        # If count is 0, this is uncovered
        if count == 0 and is_region_entry:
            if current_range_start is None:
                current_range_start = line
        elif count > 0 and current_range_start is not None:
            # End of uncovered range
            uncovered_ranges.append((current_range_start, line - 1))
            current_range_start = None
    
    # If we have an open range at the end, close it
    if current_range_start is not None and segments:
        last_line = segments[-1][0]
        uncovered_ranges.append((current_range_start, last_line))
    
    # Add uncovered ranges to the list
    for start, end in uncovered_ranges:
        uncovered_count = end - start + 1
        if uncovered_count > 0:
            region_str = f"{rel_path}:{start}-{end}"
            uncovered_regions.append([region_str, uncovered_count])
    
    # If no segments but file has uncovered lines, report whole file
    if not segments and lines_count > lines_covered:
        uncovered_count = lines_count - lines_covered
        if uncovered_count > 0:
            uncovered_regions.append([f"{rel_path}:1-{lines_count}", uncovered_count])

# Calculate percentage
if total_lines > 0:
    percent = (covered_lines / total_lines) * 100
else:
    percent = 0.0

# Sort uncovered regions by uncovered line count (descending)
uncovered_regions.sort(key=lambda x: x[1], reverse=True)

# Output JSON
result = {
    "percent": round(percent, 1),
    "uncovered": uncovered_regions
}

print(json.dumps(result))
PYTHON
