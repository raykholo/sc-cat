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

The overlay checks now use a separate English browser with WebGPU enabled;
colour checks and the English/German navigator sessions retain their original
Chromium flags. `solidcat-scenes.mjs` records the app before the existing menu,
colour-difference, pet/feed, and energy checks. It asserts an actual WebGPU
adapter, then running, loaded, and nonzero drawing console lines for each scene.
Cat/overlay console lines and launch flags print even on failure; console text
and a scene manifest are also uploaded by the existing always-run evidence step.

New evidence (800×320, 12 fps; comparison GIFs 1600×320, README left):

- `solidcat-app-pounce.gif` and `solidcat-app-vs-readme-pounce.gif`
- `solidcat-app-walk-over.gif` and `solidcat-app-vs-readme-walk-over.gif`
- `solidcat-app-stalk-hunt.gif` and `solidcat-app-vs-readme-stalk-hunt.gif`
- `solidcat-app-scenes.json`, `solidcat-webgpu-console.txt`, and raw cropped PNGs

Each scene reloads the actual app, preserving the startup bowl. The near pointer
rests 230 points from the view's left edge for 14 seconds; the far pointer rests
650 points from it for 20 seconds. Both sit 63 points above the bottom (the
110-point default sprite sits eight points above it). The idle scene parks the
pointer high in the view for 90 seconds. Capture aims for 12 fps; the manifest
records actual capture cadence, and encoding preserves wall-clock duration if
software rendering is slower. The full-width bottom strip includes entry and
movement plus margin. A small DOM marker shows the actual stationary pointer,
which browser screenshots otherwise omit.

Timings were checked against the app checkout's vendor/solidcat/src/pointer-cat.wgsl
and art/GAIT.md: quiet >1 second, watch >1.2 seconds, pounce 1.98 seconds,
play eligibility before visit age 14 seconds, and default walk speed 42 pt/s.
Sitting chooses another behavior after (6–10)/energy seconds. Rare stalk has a
10% selection threshold before visit age 30 seconds. The shader's time-derived
random function has no public seed override: pointer distance does not select
pounce versus walk-over. These filenames identify requested scenes, not verified
behavior classifications. Review the comparisons to establish which behavior
actually occurred; the 90-second idle capture may contain no stalk. No shader
state is patched to manufacture evidence.

This lane has no built app, installed Playwright dependency, or Chromium, and
network use is prohibited. Thus the proposed SwiftShader WebGPU flags and live
recordings still require the Pages CI browser run; syntax checks alone do not
establish GPU support or visual equivalence with the README.

The morphology scenes add eight-second GIFs named
`solidcat-app-chonk-{lean,default,max}.gif`,
`solidcat-app-breed-{persian,scottish-fold}.gif`, and
`solidcat-app-bigcat-{lion,tiger}.gif`. They use the coat scenes' still
pointer so walking and sitting remain natural behaviors for visual review.
Missing morphology preferences or bundled coats produce a logged skip and a
manifest entry. Each scene restores its preferences, including after a skip.

`chonk-strip.png` stacks lean, default, and maximum chonk from left to right,
using the first frame captured at or after four seconds in each scene.
The manifest records `stripFrameMs` so capture latency is visible; these are
live app frames rather than synchronized shader snapshots.
The strip skips when any of its three frames is unavailable.
List the new captures without opening a browser with
`node site/tests/solidcat-scenes.mjs --list`.
