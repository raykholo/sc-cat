Tree and prop outline review

Measured default and Persian at chonk 0, 0.6, and 1 in yarn (194–205),
thread (206), toy (188–189), side (94–109), corner (110–113), nook (181–183),
and tbat (184–187). `tests/tree-warp-before.json` records the starting list;
`tests/tree-warp-after.json` is the smaller enforced ratchet. Counts are
coat/frame/weight combinations with new pieces, relative to chonk 0.3.

The wall gait's sideways legs now travel with the torso. All 16 side frames
are rendered in each sheet, before on the left and after on the right.
Default shrinks from 51 to 22 combinations, Persian from 38 to 14. The
remaining list covers corner, tbat, and (default only) nook. Yarn, thread,
and toy have no new pieces at any measured weight. No shader changes or
golden refreshes are intended.

Reproduce measurements and individual crops with
`python3 scripts/tree-outline-review.py --regenerate-baseline` through buildq.
It regenerates the old ownership and proposed ownership for comparison,
restoring the generator after producing the baseline.
