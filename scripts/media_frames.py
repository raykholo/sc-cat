"""Parallel, content-addressed frame renders shared by the media generators."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile


def _initialize(root, w, atlas, mask, layout):
    global preview, inputs
    spec = importlib.util.spec_from_file_location('media_preview', root/'scripts/coat-preview.py')
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)
    inputs = w, atlas, mask, layout


def _render(job):
    key, file, n, amount, path = job
    if not path.exists():
        data = preview.frame(file, n, *inputs, amount)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary.write(data)
        Path(temporary.name).replace(path)
    return key, path


def warm_frames(p, jobs, w, atlas, mask, layout):
    """Precompute unique (coat, cell, weight) jobs; reuse them in ordinary frame calls."""
    root = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256(atlas + mask)
    digest.update(json.dumps(layout, sort_keys=True).encode())
    digest.update((root/'coats/default.json').read_bytes())
    for path in sorted((root/'scripts').glob('*.py')):
        digest.update(path.name.encode()); digest.update(path.read_bytes())
    for name in ('chonk-bounds.json', 'persian-heads.json'):
        digest.update((root/'src'/name).read_bytes())
    directory = root/'.lane/media-frame-cache'/digest.hexdigest()
    directory.mkdir(parents=True, exist_ok=True)

    def key(file, n, amount):
        return json.dumps([file, n, amount], sort_keys=True)

    unique = {}
    for file, n, amount in jobs:
        signature = key(file, n, amount)
        path = directory/(hashlib.sha256(signature.encode()).hexdigest()+'.rgba')
        unique[signature] = signature, file, n, amount, path
    cores = int(os.environ.get('CAT_BUILD_WORKERS', '2'))
    if cores < 1:
        raise ValueError('CAT_BUILD_WORKERS must be positive')
    with ProcessPoolExecutor(max_workers=cores, initializer=_initialize,
                             initargs=(root, w, atlas, mask, layout)) as pool:
        paths = dict(pool.map(_render, unique.values()))
    original = p.frame

    def frame(file, n, width, colors, labels, geometry, amount=.3, size=1):
        path = paths.get(key(file, n, amount)) if size == 1 else None
        if path is not None:
            return bytearray(path.read_bytes())
        return original(file, n, width, colors, labels, geometry, amount, size)
    p.frame = frame
