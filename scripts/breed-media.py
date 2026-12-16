#!/usr/bin/env python3
"""Reproducible CPU breed previews; host CI still checks GPU rendering."""
import importlib.util
import json
from pathlib import Path
import subprocess

def main():
    ROOT = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('preview', ROOT/'scripts/coat-preview.py')
    p = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p)
    layout = json.loads((ROOT/'art/atlas-layout.json').read_text())
    w, _, atlas = p.image.read(ROOT/'src/cat-atlas.png')
    _, _, mask = p.image.read(ROOT/'src/cat-mask.png')
    cw, ch = layout['cell_px']
    animations = {a['name']: a for a in layout['animations']}
    from media_frames import warm_frames
    warm_frames(p, [(p.check.load(ROOT/f'coats/{breed}.json'), a['first']+i, amount)
                    for breed in ('persian', 'scottish-fold') for amount in (0, .3, 1)
                    for pose in (('walk', 'sit', 'loaf', 'run', 'look_up') if breed == 'persian'
                                 else ('walk', 'sit', 'loaf'))
                    for a in [animations[pose]] for i in range(a['frames'])],
                w, atlas, mask, layout)
    scratch = ROOT/'.lane/breeds'
    scratch.mkdir(parents=True, exist_ok=True)
    for breed in ('persian', 'scottish-fold'):
        coat = p.check.load(ROOT/f'coats/{breed}.json')
        p.render(coat, ROOT/f'docs/img/{breed}.png')
        frames = []
        # Show every chonk extreme in the same walk/sit/loaf sequence.
        for amount in (0, .3, 1):
            for pose in ('walk', 'sit', 'loaf'):
                a = animations[pose]
                for i in range(a['frames']):
                    pixels = p.frame(coat, a['first']+i, w, atlas, mask, layout, amount)
                    path = scratch/f'{breed}-{amount}-{pose}-{i}.png'
                    p.image.write(path, cw, ch, pixels)
                    frames.extend(['-delay', str(round(100/a['fps'])), str(path)])
        subprocess.run(['magick', *frames, '-background', '#eef1f4',
                        '-alpha', 'remove', '-resize', '100%', '-loop', '0',
                        str(ROOT/f"media/breed-{breed}.gif")], check=True)
        print(f'{breed}: still and animated chonk 0/0.3/1 previews', flush=True)

    # Baseline is the last breed implementation, pinned for reproducible review.
    # Each sheet has the original five poses on the left and the revised poses on the right.
    review = ROOT/'media/review'
    review.mkdir(parents=True, exist_ok=True)
    for breed in ('persian', 'scottish-fold'):
        before = scratch/f'{breed}-before.png'
        # Keep the approved baseline from the existing comparison sheet; no repository
        # history access is needed to regenerate the current previews.
        subprocess.run(['magick', str(review/f'{breed}-before-after.png'),
                        '-crop', f'{cw*5}x{ch}+0+0', '+repage', str(before)], check=True)
        subprocess.run(['magick', str(before), str(ROOT/f'docs/img/{breed}.png'),
                        '+append', '-background', '#eef1f4', '-alpha', 'remove',
                        str(review/f'{breed}-before-after.png')], check=True)

    # Sit and walk head details, nearest-neighbour enlargement for outline review.
    subprocess.run(['magick', str(scratch/'persian-before.png'), '-crop', '510x165+0+0', '+repage', str(scratch/'heads-before.png')], check=True)
    subprocess.run(['magick', str(ROOT/'docs/img/persian.png'), '-crop', '510x165+0+0', '+repage', str(scratch/'heads-after.png')], check=True)
    subprocess.run(['magick', str(scratch/'heads-before.png'), str(scratch/'heads-after.png'), '-append', '-filter', 'point', '-resize', '300%', str(review/'persian-face-zoom.png')], check=True)

    # Walk at default and maximum weight, enlarged without smoothing the outline.
    walk = animations['walk']['first']
    frames = []
    for amount in (.3, 1):
        path = scratch/f'persian-walk-{amount}.png'
        p.image.write(path, cw, ch, p.frame(p.check.load(ROOT/'coats/persian.json'),
                      walk, w, atlas, mask, layout, amount))
        frames.append(str(path))
    subprocess.run(['magick', *frames, '+append', '-background', '#eef1f4',
                    '-alpha', 'remove', '-filter', 'point', '-resize', '300%',
                    str(review/'persian-walk-after.png')], check=True)

    # Inspect every walk and trot cell, plus the planted standing pose, at all weights.
    for pose in ('walk', 'run', 'look_up'):
        a = animations[pose]
        rows = []
        for amount in (0, .3, 1):
            cells = []
            for i in range(a['frames']):
                path = scratch/f'persian-{amount}-{pose}-{i}.png'
                p.image.write(path, cw, ch, p.frame(p.check.load(ROOT/'coats/persian.json'),
                              a['first']+i, w, atlas, mask, layout, amount))
                cells.append(str(path))
            row = scratch/f'{pose}-{amount}-row.png'
            subprocess.run(['magick', *cells, '+append', str(row)], check=True)
            rows.append(str(row))
        subprocess.run(['magick', *rows, '-append', '-background', '#eef1f4',
                        '-alpha', 'remove', str(scratch/f'persian-{pose}-all.png')], check=True)


if __name__ == '__main__':
    main()
