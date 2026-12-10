#!/usr/bin/env python3
"""Check the shipped day palettes against WCAG contrast thresholds."""
import json
from pathlib import Path


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    bright, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (bright + 0.05) / (dark + 0.05)


root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / 'src/plugin.json').read_text())
cream = json.loads((root / 'src/day.json').read_text())
count = 0
for entry in manifest['themes']:
    theme = json.loads((root / 'src' / entry['source']).read_text())
    if theme['base'] != 'light':
        continue
    count += 1
    assert theme['radii'] == cream['radii'], entry['id']
    colors = theme['colors']
    text = contrast(colors['text'], colors['panel'])
    accent = contrast(colors['accent'], colors['panel'])
    print(f"{theme['name']}: text {text:.2f}:1, accent {accent:.2f}:1")
    assert text >= 4.5 and accent >= 3.0, entry['id']
assert count == 4, f'Expected four day backgrounds, got {count}'
