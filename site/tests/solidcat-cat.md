The existing Pages browser step now runs the overlay check in English only,
before replacing the startup bowl. German keeps the existing checks. FFmpeg
encodes 32 frames for the four second design loop and 24 frames for each three
second energy loop. Raw frames and a JSON observation log accompany the GIFs in
the existing `solidcat-evidence` artifact, including on failure. The check asserts
that its added English time stays below two minutes.

Evidence: `solidcat-cat-design.gif`, `solidcat-menu.png`,
`solidcat-energy-calm.gif`, and `solidcat-energy-chaos.gif`.

The reference `/home/ray/Documents/GitHub/solidcraft3000/site/tests/cat.mjs`
is unavailable in this checkout (also absent under `/var/home/ray`). Its exact
cat assertion and reaction signals could not be reused. This check instead
compares painted pixels before and after disabling/re-enabling the cat, excluding
the switch. It checks visible changes after Pet and Feed against an off-state
motion baseline. Ordinary cat animation can satisfy the reaction comparison;
it does not independently prove that the action changed the cat's behavior.
A browser run against the built app and comparison with the reference remain
necessary before treating the reaction proof as equivalent to that reference.

Only explicitly supplied handles are used: `titlebar:solidcat`,
`menu:solidcat:pet`, `menu:solidcat:feed`, `menu:solidcat:cat`,
`menu:solidcat:energy:calm`, `menu:solidcat:energy:chaos`, and
`cat_overlay:switch`. Missing handles fail with their exact names; there is no
coordinate or label fallback. Availability has not been verified against a live
app here. No app build is present in this site repository.
