# Tabby warp review

The before and after sheets show the first frame of sit (44), walk (0), loaf
(56), and groom (67), each at chonk 0, 0.3, and 1. They match: this change adds
coverage without changing the mask, the colour atlas, or the shader. No goldens
were refreshed.

The measurement checks body stripe texels selected by the region compositor
against silhouette coverage sampled with the independent body warp. It includes
coverage beneath legs and the head at the neck overlap. Paint ownership alone
is not silhouette coverage: treating head-owned paint as empty incorrectly
reports 63 outside texels for lean loaf frame 56.

| Pose | Chonk 0 stripes | Chonk 0.3 stripes | Chonk 1 stripes | Outside |
| --- | ---: | ---: | ---: | ---: |
| Sit | 300 | 366 | 467 | 0 |
| Walk | 292 | 363 | 573 | 0 |
| Loaf | 491 | 517 | 593 | 0 |
| Groom | 304 | 368 | 468 | 0 |

These 12 representative renders contain 5,102 measured body stripe texels.
Visual review found no stranded stripe ink outside the body or doubled stripes
at the warp edge. The head overlap keeps its existing stripe transition.
No mask correction was needed for these frames. The test covers every frame
of the four animations in CI and also limits disconnected tabby pieces to the
existing outline ratchet. The colour test checks that tabby ignores stripe-free
form lightness while retaining the atlas's relative stripe shading.

Regenerate the representative review with `python3 scripts/tabby-warp-review.py`.
The full test suite and the all-frame piece check remain for PR CI.

Validation: the one local `nice -n 19 bash build.sh` attempt passed every coat
golden with max error 0, including house/default, and every stripe property
check. Tabby's mean stripe/fur lightness difference was 0.13603 across 1,974
pairs (limit 0.35). Packaging then stopped because the required `wt-rm` cleanup
guard refused deletion without an owner identity. The build was not repeated;
completion and the remaining build checks are left to PR CI. The targeted
colour-scaling test passed. The first all-frame containment run exposed the
neck-ownership measurement error described above; the corrected measurement
was rerun on the 12 representative renders, all with zero outside texels.
The full pytest suite was not run locally.
