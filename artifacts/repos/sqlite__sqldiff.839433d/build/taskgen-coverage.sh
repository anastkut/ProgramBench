#!/bin/bash
set -euo pipefail

# Navigate to the source directory (where this script is located)
cd "$(dirname "$0")"

# Run gcov on the coverage data files
gcov -b sqldiff-cov-sqldiff.gcda > /dev/null 2>&1

# Parse the gcov output for sqldiff.c using Python for better JSON handling
python3 <<'PYTHON'
import re
import json

# Read the gcov file
with open('sqldiff.c.gcov', 'r') as f:
    lines = f.readlines()

total_lines = 0
executed_lines = 0
uncovered_regions = []
in_region = False
region_start = 0
region_end = 0
prev_line_num = 0

for line in lines:
    # Match lines like "    31:  123:  code" or "#####:  123:  code"
    match = re.match(r'^\s*(#####|[0-9]+):\s*(\d+):', line)
    if match:
        total_lines += 1
        line_num = int(match.group(2))
        
        if match.group(1) == '#####':
            # Uncovered line
            if not in_region:
                # Start a new region
                in_region = True
                region_start = line_num
                region_end = line_num
            elif line_num == prev_line_num + 1:
                # Continue the current region
                region_end = line_num
            else:
                # Gap detected, close current region and start new one
                region_count = region_end - region_start + 1
                uncovered_regions.append((f"sqldiff.c:{region_start}-{region_end}", region_count))
                region_start = line_num
                region_end = line_num
            prev_line_num = line_num
        else:
            # Covered line - close any open region
            executed_lines += 1
            if in_region:
                region_count = region_end - region_start + 1
                uncovered_regions.append((f"sqldiff.c:{region_start}-{region_end}", region_count))
                in_region = False
                prev_line_num = 0

# Close any remaining region
if in_region:
    region_count = region_end - region_start + 1
    uncovered_regions.append((f"sqldiff.c:{region_start}-{region_end}", region_count))

# Calculate percentage
if total_lines > 0:
    percent = round((executed_lines / total_lines) * 100, 1)
else:
    percent = 0.0

# Sort regions by count (descending)
uncovered_regions.sort(key=lambda x: x[1], reverse=True)

# Convert to the required format
uncovered_list = [[region, count] for region, count in uncovered_regions]

# Output JSON
result = {
    "percent": percent,
    "uncovered": uncovered_list
}
print(json.dumps(result))
PYTHON
