The mask renderer mistook prop gradients for body paint. Treats and bowls then
changed width with chonk, and Persian coats added fur and recoloured them.
Their six cells now contain only zero mask bytes. Bounds are regenerated;
the shader and colour atlas are unchanged.

Measured every frame of eat, happy, lookup, treat, bowl, bat, watch, flick, peer,
duck, tail_up, and peek for default and Persian at chonk 0, 0.6, and 1, using
warp_pieces against each coat's unwarped 0.3 render. The JSON files record every
failing frame and its component sizes and coordinates. Default rows fell from
40 to 38; Persian rows fell from 18 to 16. Both lean treat failures disappeared
for each coat. Bowl, tail_up, and peek have no new components at any amount.
The remaining 54 rows are exact ratchets in tests/test_outline.py.

Reviewed both coats' before/after sheets. Columns are chonk 0, 0.6, and 1;
rows show one representative frame per pose. The treat's broken lean tail is
restored; the bowl rim and width stay fixed. Persian props retain their biscuit
and bowl colours without fur. Remaining paw and outline defects are visible
and recorded by the ratchet. An exact pixel test checks all six prop frames
for both coats at all three amounts against their unwarped renders.

Validation: build.sh completed with all six coat goldens matching exactly.
No goldens were refreshed. The animated package is 61,383 bytes (limit 61,440).
Unittest discovery passed 15 tests with one existing expected failure; both
mask region function tests also passed. The requested pytest command could
not start because neither available worker has pytest installed. Oxford check
against origin/main reported zero unreviewed matches.

Reproduce the measurements and sheets with:
`python3 scripts/food-outline-review.py before` (before applying the mask fix)
and `python3 scripts/food-outline-review.py after` (after rebuilding).
