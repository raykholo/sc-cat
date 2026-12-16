#!/usr/bin/env python3
"""Put the six default-chonk sit previews on a light README background."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('image', ROOT / 'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)
COATS = ('default', 'tabby', 'tuxedo', 'calico', 'persian', 'scottish-fold')


def main():
    previews = [image.read(ROOT / f'docs/img/{coat}.png') for coat in COATS]
    width, height, _ = previews[0]
    if width % 5 or any((w, h) != (width, height) for w, h, _ in previews):
        raise ValueError('expected six matching five-pose preview sheets')
    # coat-golden.py puts sit first; each sheet uses the original chonk (0.3).
    cell = width // 5
    banner_width = cell * len(COATS)
    background = (238, 241, 244)
    pixels = bytearray(bytes((*background, 255)) * (banner_width * height))
    for coat, (_, _, source) in enumerate(previews):
        for y in range(height):
            for x in range(cell):
                src = (y * width + x) * 4
                dst = (y * banner_width + coat * cell + x) * 4
                alpha = source[src + 3]
                for channel in range(3):
                    pixels[dst + channel] = (source[src + channel] * alpha
                                            + background[channel] * (255 - alpha) + 127) // 255
    output = ROOT / 'docs/img/coats.png'
    image.write(output, banner_width, height, pixels)
    if output.stat().st_size >= 300_000:
        raise ValueError('README coat banner must stay below 300 KB')
    print(f'coats.png: {banner_width}x{height}, {output.stat().st_size} bytes')


if __name__ == '__main__':
    main()
