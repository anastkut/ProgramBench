#!/usr/bin/env bash
set -euo pipefail

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Change to build-coverage directory
cd build-coverage

# Run gcov on the source files
gcov -abcfu CMakeFiles/brieflz.dir/src/*.c.gcno -o CMakeFiles/brieflz.dir/src > /dev/null 2>&1 || true

# Parse gcov output to calculate coverage
python3 <<'PYTHON_EOF'
import re
import os
import json
from collections import defaultdict

# Find all .gcov files in current directory
gcov_files = [f for f in os.listdir('.') if f.endswith('.gcov')]

total_lines = 0
covered_lines = 0
uncovered_regions = []

# Process each gcov file
for gcov_file in gcov_files:
    # Skip files that are not in src/ directory
    if not any(src in gcov_file for src in ['brieflz.c', 'depack.c', 'depacks.c']):
        continue
    
    with open(gcov_file, 'r') as f:
        lines = f.readlines()
    
    # Extract the source filename from the gcov file
    source_file = None
    for line in lines:
        if line.startswith('        -:    0:Source:'):
            source_file = line.split('Source:')[1].strip()
            # Get just the filename part
            source_file = os.path.basename(source_file)
            break
    
    if not source_file:
        continue
    
    # Track uncovered line ranges
    current_uncovered_start = None
    current_uncovered_lines = []
    
    for line in lines:
        # Parse gcov line format: execution_count:line_number:source_code
        match = re.match(r'\s*([#=\-\d]+):\s*(\d+):', line)
        if not match:
            continue
        
        exec_count = match.group(1).strip()
        line_num = int(match.group(2))
        
        # Skip line 0 (metadata)
        if line_num == 0:
            continue
        
        # Check if this is an executable line
        if exec_count == '-':
            # Non-executable line (comment, blank, etc.)
            if current_uncovered_start is not None:
                # End current uncovered region
                if current_uncovered_lines:
                    start = current_uncovered_start
                    end = current_uncovered_lines[-1]
                    count = len(current_uncovered_lines)
                    uncovered_regions.append([f"{source_file}:{start}-{end}", count])
                current_uncovered_start = None
                current_uncovered_lines = []
        elif exec_count in ['#####', '=====']:
            # Uncovered executable line
            total_lines += 1
            if current_uncovered_start is None:
                current_uncovered_start = line_num
            current_uncovered_lines.append(line_num)
        elif exec_count.isdigit() or exec_count == '0':
            # Covered line
            total_lines += 1
            covered_lines += 1
            # End current uncovered region
            if current_uncovered_start is not None:
                start = current_uncovered_start
                end = current_uncovered_lines[-1]
                count = len(current_uncovered_lines)
                uncovered_regions.append([f"{source_file}:{start}-{end}", count])
                current_uncovered_start = None
                current_uncovered_lines = []
    
    # Handle any remaining uncovered region at end of file
    if current_uncovered_start is not None and current_uncovered_lines:
        start = current_uncovered_start
        end = current_uncovered_lines[-1]
        count = len(current_uncovered_lines)
        uncovered_regions.append([f"{source_file}:{start}-{end}", count])

# Calculate percentage
if total_lines > 0:
    percent = (covered_lines / total_lines) * 100.0
else:
    percent = 0.0

# Sort uncovered regions by count (descending)
uncovered_regions.sort(key=lambda x: x[1], reverse=True)

# Output JSON
result = {
    "percent": round(percent, 1),
    "uncovered": uncovered_regions
}

print(json.dumps(result))
PYTHON_EOF
