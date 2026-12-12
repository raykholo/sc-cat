#!/usr/bin/env python3
"""Check the light SolidCat app themes against WCAG contrast thresholds."""
import argparse
import json
from pathlib import Path


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    bright, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (bright + 0.05) / (dark + 0.05)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('themes', type=Path, help='Applied app crates/look/themes directory')
args = parser.parse_args()
count = 0
failures = []
for path in sorted(args.themes.glob('solidcat*.json')):
    theme = json.loads(path.read_text())
    if theme['base'] != 'light':
        continue
    count += 1
    colors = theme['colors']
    text = contrast(colors['text'], colors['panel'])
    accent = contrast(colors['accent'], colors['panel'])
    print(f"{theme['name']}: text {text:.2f}:1, accent {accent:.2f}:1")
    if text < 4.5 or accent < 3.0:
        failures.append(path.stem)
assert count == 4, f'Expected four light SolidCat themes, got {count}'
assert not failures, f'Insufficient contrast: {", ".join(failures)}'
