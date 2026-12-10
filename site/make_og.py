#!/usr/bin/env python3
"""Regenerate og.png locally with ImageMagick and an installed Noto Sans font.

Run: python3 site/make_og.py [font-file]
No network access is needed. Pass a font file to override fontconfig's choice.
"""
from pathlib import Path
import subprocess
import sys


def main():
    font = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(
        ['fc-match', '-f', '%{file}', 'Noto Sans:style=Bold'], text=True
    )
    if not Path(font).is_file():
        sys.exit('Install Noto Sans or pass an existing font file')
    subprocess.run([
        'magick', '-size', '1200x630', 'xc:#fbf6ef',
        '-fill', '#ec7924', '-draw',
        'polygon 180,280 193,180 256,236 '
        'polygon 323,236 387,180 400,280',
        '-fill', '#ffd1a3', '-draw',
        'polygon 200,266 201,207 240,241 '
        'polygon 339,241 378,207 381,266',
        '-fill', '#faa85f', '-draw', 'polygon 180,280 290,217 400,280 290,344',
        '-fill', '#ec7924', '-draw', 'polygon 180,280 290,344 290,470 180,407',
        '-fill', '#bf5d17', '-draw', 'polygon 290,344 400,280 400,407 290,470',
        '-font', font, '-fill', '#2d2015', '-pointsize', '68',
        '-annotate', '+540+285', 'SolidCAT:', '-pointsize', '48',
        '-annotate', '+540+362', 'SolidCraft with a cat',
        str(Path(__file__).with_name('og.png')),
    ], check=True)


if __name__ == '__main__':
    main()
