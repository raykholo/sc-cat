#!/usr/bin/env python3
"""Compare fresh serial, parallel and cached mask bytes for representative cells."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'art'))
import make_cat as art
import coat_mask as mask


def main():
    out = ROOT/'.lane/mask-check'
    # Include the tail/paw boundary, ordinary motion and the separate Persian head.
    frames = {0, 44, len(art.frame_list())-1}
    results = []
    for name, workers, cache in [('serial', 1, False), ('parallel', 2, True), ('cached', 2, True)]:
        directory = out/('parallel' if cache else name)
        mask.render(art, directory, workers=workers, cache=cache, frames=frames)
        results.append((directory/'cat-mask.png').read_bytes())
    assert results[0] == results[1] == results[2], 'serial/parallel/cache PNG bytes differ'
    w, h, actual = mask.image.read(out/'serial/cat-mask.png')
    sw, sh, shipped = mask.image.read(ROOT/'src/cat-mask.png')
    assert (w, h) == (sw, sh)
    cw, ch = art.LAYOUT['cell_px']
    for n in frames:
        ox, oy = n % art.LAYOUT['columns']*cw, n // art.LAYOUT['columns']*ch
        for y in range(ch):
            start = ((oy+y)*w+ox)*4
            assert actual[start:start+cw*4] == shipped[start:start+cw*4], (n, y)
    print('mask: fresh serial, parallel, cached and shipped sample bytes match')


if __name__ == '__main__':
    main()
