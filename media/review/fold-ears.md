# Fold ears in every pose

The mask now carries the actual head rig in reserved cell 215. The Fold inverse
warp uses that rig instead of axis-aligned head-mask coordinates. This keeps the
fold attached to sideways and inverted heads and includes the original outline.
The CPU mirror and shader hash are updated. The animated shader is 59,206 bytes,
under 61,440; the shared shader change saves 26 minified bytes.

`fold-ear-review.png` contains before/after frame pairs at chonk 0, 0.3, and 1.
Rows are sit, stretch, side, ride_dangle, ride_twist, and duck. The pairs were
visually inspected. Sideways ears and inverted ears received particular attention. The ordinary
breed stills and animation were regenerated too.

All poses were rendered at all three chonk values. The new marker-render test
finds visible ear-inner mask texels that bypass the fold, excluding mouth and
tongue ink (which also uses part 8). It passes. The outline ratchet decreases
from 190 frame/chonk entries to 183, with no additions. The seven removed entries
are duck 146 at 0, ride_twist 126 at 1, and side 95/97/103/105/109 at 0.

The final queued `bash build.sh` completed successfully. Every golden matched
exactly. Only the three Scottish Fold goldens were refreshed, to record the
corrected ear silhouettes at chonk 0, 0.3, and 1. House goldens were unchanged.
The build's all-cell identity check reported 8,877,825 pixels with zero differences.

Full unittest discovery ran 40 tests. It reported five failures plus two import errors.
The worker lacks pytest; test_chonk_bounds and test_mask_doc cannot import.
The Fold literal allowance was updated and independently passed after review.
The remaining failures concern unchanged fur/Persian mirror allowances, stale
Persian nap ratchet entries, and existing tabby walk pieces. The fur and Persian
function bodies were independently verified unchanged against the starting
revision. These full-suite failures remain for follow-up; pytest was not run.
