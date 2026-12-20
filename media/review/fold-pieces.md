# Fold warp pieces

Measured every pose at chonk 0, 0.6, and 1 against the unwarped 0.3 frame.
The exact ratchet shrinks from 228 to 225 entries. Nook frames 181–183 at
chonk 0 lose detached upper paw fringes when their horizontal forelegs share
body ownership. The generated body bounds are updated with the mask.

The ear lane measured 183 endpoint entries: 113 at 0 and 70 at 1. This lane
has 110 at 0 and 70 at 1, plus 45 at the newly measured 0.6. The increase in
total is entirely additional coverage; neither endpoint grows.

Reviewed fold-nook-before.png and fold-nook-after.png visually. The final
after render uses the regenerated bounds. The isolated upper paw fringe
joins the torso. No golden is refreshed. All coat goldens match exactly;
house goldens and the colour atlas are unchanged.

The full test run also exposed stale checks from earlier mask changes.
The tree ratchet drops the three repaired default nook entries. The Persian
ratchet drops seven already repaired lean nap entries. Tabby walk retains
its measured 32 endpoint entries in a separate exact ratchet. Mask byte
checks now distinguish the documented reserved data cells from paint.
The repacking hash records the updated mask. Literal allowances record
reviewed existing packed fur lookup and Persian byte-indexing differences;
shader and CPU rendering logic are unchanged.

Validation through the build queue completed with no pending jobs:

- bash build.sh: exit 0; all goldens match with maximum error 0.
- All-cell identity: 8,877,825 pixels with zero differences.
- python -m pytest -q -n 4 tests: 55 passed; 466 subtests passed; exit 0.
- The Fold all-pose measurement matches the exact 225-entry ratchet.
- python3 scripts/oxford-check.py origin/main: 0 unreviewed matches.
- git diff --check: clean.
