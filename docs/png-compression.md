# Lossless PNG repacking

`build.sh` rewrites both shipped RGBA images through `scripts/coat-image.py`
before packaging. The writer tries all five PNG filters for each row using
copies of the same level-nine deflate history. It selects the smallest actual
compressed row, resolving ties by filter number. A sync flush exposes each
row's cost while preserving the compression dictionary. The codec uses only
the standard library; no colour conversion or premultiplication occurs.

Measured file sizes:

| Image | Before (bytes) | After (bytes) | Reduction |
| --- | ---: | ---: | ---: |
| cat-mask.png | 2,632,377 | 1,567,076 | 40.47% |
| cat-atlas.png | 2,355,289 | 2,221,067 | 5.70% |
| Total | 4,987,666 | 3,788,143 | 24.05% |

Both images remain 2040 by 4455. The verification decoded the original and
rewritten files with the standard-library decoder and compared every RGBA
byte, including RGB under zero alpha and the mask's coordinate alpha.
`tests/test_coat_image.py` repeats the comparison against the original
filter-zero writer, checks that repacking reduces the shipped file sizes, and anchors the
shipped pixel data to hashes recorded before this change. It also exercises
zero alpha and channel wraparound on a small synthetic mask.

A paired run on the same worker completed `bash build.sh` with the original
writer in 22:59.24 and with the new writer in 22:51.56: 7.68 seconds faster
(0.56%). This single pair is effectively unchanged within scheduling noise;
it does not establish a speed improvement. All goldens matched in both runs.
No goldens were refreshed, including the house references.

The first walk cell's atlas and mask crops are in `media/review/`, with
`-png-before` and `-png-after` suffixes. Both pairs were inspected and match.
The mask crops force alpha to 255 solely to expose their data channels.
Neither the drawing geometry nor shader changed.

The workers lacked pytest, so `python3 -m pytest -q tests` could not start.
The full pytest suite remains a CI check. Both PNG regression functions passed
when invoked directly using only the standard library. The local
`python3 scripts/oxford-check.py origin/main` reported zero unreviewed matches.
