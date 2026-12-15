The reduced motion overlay always uses nap cell 86 (`NAP.x + 2`). It uses the
animated overlay's `coat_sample`, including breed shape and chonk. The CPU
`frame()` mirrors that sampling; the ordinary preview sheet's nap column uses
cell 84 instead. The old-host shader sentinel (slot 15.z = 0) corresponds to
CPU amount = 0 and size = 0.

The sheets and crops have rows calico, default, Persian, Scottish Fold, tabby,
and tuxedo. Columns are chonk 0, 0.6, and 1. Both crops were visually reviewed.
Before: five coats had lean whisker fragments (including 10, 9, and 4 pixel
pieces) and a 216 pixel detached rear paw at chonk 1. Persian had one lean
pixel. After: `warp_pieces()` finds no new pieces in any of the 18 renders,
relative to each coat's unwarped 0.3 render.

Only mask data and its generation changed: curled rear paws follow the tail,
forepaws stay with the chin, and head strokes crossing the tail retain their
head owner. The mask ownership test ratchets the exact 246 head-over-tail
outline exceptions across curled nap cells 86–92. No existing image golden
was refreshed. The full build completed with all six coat goldens matching
exactly. Shader source and its CPU arithmetic are unchanged.

After the final test adjustment, the two mask tests and the still-frame test
passed directly at nice 19 (3 tests, 6 coat subtests). The full pytest command
could not run on the workers because pytest was absent; the PR's CI must run
it. Earlier native test discovery passed the other tests, including existing
warp ratchets, with the existing Persian expected failure. Its tail ownership
failure was resolved by the exact exception ratchet and verified above.
