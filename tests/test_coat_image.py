"""PNG repacking preserves every channel, including data under zero alpha."""
import importlib.util
import hashlib
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('coat_image', ROOT/'scripts/coat-image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)


def unfiltered(path, w, h, pixels):
    """The original writer's filter-zero, level-nine encoding."""
    def chunk(kind, data):
        return (struct.pack('>I', len(data)) + kind + data
                + struct.pack('>I', zlib.crc32(kind + data)))
    raw = b''.join(b'\0' + pixels[y*w*4:(y+1)*w*4] for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'
                     + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, 6, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def test_shipped_images_lossless(tmp_path):
    # Decoded hashes of the current shipped images, including alpha-zero mask data.
    # The mask includes body ownership for the sideways ride_dangle limbs.
    original = {
        'cat-mask.png': '2c53d55c029750a89dec4d9fe350fde6e2131c4e8daf13fbd2cce7938c3c0926',
        'cat-atlas.png': '866b3bbd2903c1a637e9bd8d3d5cbd0811d2045cbe993a83cb61f98e611b9885',
    }
    shipped_sizes = {'cat-mask.png': 2632377, 'cat-atlas.png': 2355289}
    for name in ('cat-mask.png', 'cat-atlas.png'):
        w, h, pixels = image.read_stdlib(ROOT/'src'/name)
        assert hashlib.sha256(pixels).hexdigest() == original[name]
        old, new = tmp_path/'old.png', tmp_path/'new.png'
        unfiltered(old, w, h, pixels)
        image.write(new, w, h, pixels)
        assert image.read_stdlib(old) == image.read_stdlib(new)
        assert new.stat().st_size < shipped_sizes[name]


def test_hidden_channels_and_wraparound(tmp_path):
    pixels = bytes((0, 255, 128, 0, 255, 0, 127, 0) * 8)
    path = tmp_path/'mask.png'
    image.write(path, 4, 4, pixels)
    assert image.read_stdlib(path) == (4, 4, bytearray(pixels))
