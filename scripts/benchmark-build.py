#!/usr/bin/env python3
"""Queue-only cold build comparison against HEAD, with byte and timing evidence."""
import base64
import sys
import zlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path.cwd()
REPORT = ROOT/'.lane/benchmark-results'
REPORT.mkdir(parents=True, exist_ok=True)
files = [str(p.relative_to(ROOT)) for p in ROOT.rglob('*')
         if p.is_file() and not any(part in ('.git', '.lane', 'dist', '__pycache__', '.pytest_cache')
                                    for part in p.relative_to(ROOT).parts)]
baseline = json.loads(zlib.decompress(base64.b64decode(sys.argv[1]))) if len(sys.argv) > 1 else None
# Include new implementation files without requiring staging.
files += ['scripts/media_frames.py', 'scripts/check-mask-render.py']
results = {}
for version in ('before', 'after'):
    dest = ROOT/'.lane'/version
    dest.mkdir(parents=True, exist_ok=False)
    for name in dict.fromkeys(files):
        source = ROOT/name
        if not source.is_file():
            continue
        target = dest/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    if version == 'before':
        for name in ('art/coat_mask.py', 'scripts/coat-preview.py',
                     'scripts/breed-media.py', 'scripts/chonk-media.py', 'build.sh'):
            (dest/name).write_bytes(baseline[name].encode() if baseline is not None else
                                    subprocess.check_output(['git', 'show', f'HEAD:{name}']))
    # Force generation without deleting anything: source timestamp exceeds mask.
    os.utime(dest/'art/make_cat.py', None)
    env = dict(os.environ, CAT_DIST='.lane/dist', CAT_BUILD_WORKERS=os.environ.get('CAT_BUILD_WORKERS', '2'))
    start = time.monotonic()
    with (REPORT/f'{version}.log').open('w') as log:
        run = subprocess.run(['bash', 'build.sh'], cwd=dest, env=env,
                             stdout=log, stderr=subprocess.STDOUT)
    results[version] = dict(seconds=time.monotonic()-start, exit=run.returncode)
    (REPORT/'timings.json').write_text(json.dumps(results, indent=2))
    if run.returncode:
        print((REPORT/f'{version}.log').read_text()[-8000:], flush=True)
        raise SystemExit(run.returncode)
a, b = (ROOT/'.lane'/name for name in ('before', 'after'))
manifest = {}
for folder in ('src/cat-mask.png', '.lane/dist/pkg'):
    paths = [Path(folder)] if folder.endswith('.png') else [p.relative_to(a) for p in (a/folder).iterdir()]
    if not folder.endswith('.png'):
        assert {p.name for p in (a/folder).iterdir()} == {p.name for p in (b/folder).iterdir()}
    for path in paths:
        raw = (a/path).read_bytes()
        assert raw == (b/path).read_bytes(), str(path)
        manifest[str(path)] = hashlib.sha256(raw).hexdigest()
(REPORT/'identical.json').write_text(json.dumps(manifest, indent=2))
print('Mask and every package file byte-identical:', results, flush=True)
subprocess.run(['python3', 'scripts/check-mask-render.py'], cwd=b, check=True)
subprocess.run(['python3', '-m', 'unittest', 'discover', '-s', 'tests'], cwd=b, check=True)
# Representative before/after crop; rendering happens only on the worker.
for version, dest in [('before', a), ('after', b)]:
    subprocess.run(['magick', str(dest/'docs/img/persian.png'), '-crop',
                    '170x180+0+0', '+repage', str(REPORT/f'build-speed-{version}.png')], check=True)
print('Validation complete', flush=True)
