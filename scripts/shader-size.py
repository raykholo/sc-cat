#!/usr/bin/env python3
"""Print packaged shader byte sizes and enforce headroom below the host limit."""
from pathlib import Path
import sys

sizes = [(Path(p), Path(p).stat().st_size) for p in sys.argv[1:]]
for path, size in sizes:
    print(f'{path.name}: {size} bytes (limit 61440)')
oversized = [path.name for path, size in sizes if size > 60 * 1024]
if oversized:
    sys.exit('shader size error: exceeds 60 KiB: ' + ', '.join(oversized))
