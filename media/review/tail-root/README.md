# Tail root review

No mask or shader repair was needed. The tail root remains closed, with no
visible doubled line or outline step in the reviewed crops. The shipped art,
mask, shader, and goldens are unchanged, so these are both the before and after
images for this test-only change.

The 29 sheets cover 174 frames with a visible tail/body contact, in every
animation containing one. Rows identify atlas frames. Columns are default,
tuxedo, and Persian at chonk 0, then the same coats at 0.6. Grey is the
background. Each crop includes eight atlas texels around the contact bounds;
nearest-neighbour enlargement preserves individual texels. Sitting poses also
show the forward tail/belly overlap, to give context for the root at the rear.
Non-cat cells and poses without a visible mask contact have no crop.

Regenerate with `python3 scripts/tail-root-media.py` through the build queue.
Contacts are found by tracing from tail paint to body paint across up to eight
opaque outline texels, stopping at background or any other painted region.
The closure test checks the rear twelve-texel band of this contact, excluding
the forward tail crossing over the belly and paws. It inverts the lean warp
and checks every destination texel between the painted endpoints, including
the endpoints, for alpha at least 128. All three coats pass at chonk 0.
The existing warp-piece ratchet remains unchanged.

Validation: `bash build.sh` completed successfully, including every golden;
no golden was refreshed. Unittest discovery passed 14 tests with one existing
expected failure. `python3 -m pytest -q tests` could not run: the build workers
lack the pytest module. That exact command remains for CI. The Oxford check
against origin/main reported zero unreviewed matches.
