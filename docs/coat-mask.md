# Coat mask

The mask uses the atlas dimensions and unchanged cell positions. It is data, not a visible image. Read it with `sc_mask_load`, using nearest texels with no colour conversion or premultiplication.

RGBA bytes mean:

- R: 0 untouched; 1 fur; 2 stripes; 3 belly or muzzle; 4 paws; 5 blaze area; 6 iris; 7 tail tip; 8 ear inner.
- G: low two bits: 0 head; 1 body; 2 legs; 3 tail. Upper six bits: stripe-free relative form lightness, 0–63.
- B: local u, 0–255, front to back.
- A: local v, 0–255, top to bottom. This is data even when zero.

The second render uses the same drawing calls, transforms, and clipping. It disables antialiasing and renders outlines as untouched. Each visible region's bounding box supplies its local coordinates; the cat faces right, so u increases leftward. The curved blaze is drawn in the head geometry before the muzzle and facial details, following every head transform. Tail tips are selected within their region. Props and highlights stay untouched. `python3 art/make_cat.py .lane --mask-only` generates only the mask; the ordinary art generation also writes it. Never regenerate the shipped colour atlas merely to update a mask.

The default coat bypasses all arithmetic. Coats with stripes retain the original colour scaling. Coats without stripes multiply the coat colour by the stripe-free form lightness stored in G. A second colour render with stripe ink removed supplies this lightness, including the underlying gradients, and shadows. White highlights therefore reach the coat colour, while shadows retain relative form shading. For coats with stripes, highlights are bounded below pure white, with a small lift for black fur. Markings use a smooth edge in local coordinates; band width is measured along u. The CPU mirror is `coat()` in `scripts/coat-preview.py`.

`bash build.sh` runs `scripts/coat-golden.py` before packaging. Every coat JSON
(except the schema) is rendered and compared with `tests/golden/<coat>.png`.
The tolerance is two levels per RGBA channel; a failure names the pose and worst
pixel and writes an amplified red difference image under `.lane/coat-previews/`.
These are regression references, so review image changes before accepting them.
Refresh deliberately with `UPDATE_GOLDEN=1 bash build.sh`, then review the golden
and documentation image diffs together. The property checks still run on refresh.

Independent checks require exact default orange atlas pixels, blaze boundary
runs of at most 12 atlas pixels horizontally or vertically in each preview pose,
and unmarked calico fur within 12 channel levels of its configured colour.
Calico samples use near-full form lightness (60–63), excluding patches.
The stripe check covers every coat: the mean lightness limit is 0.025 without
stripes, and 0.35 with intentional stripes.

The preview records a SHA-256 of `src/coat.wgsl`. Any shader edit fails the gate
until a reviewer checks the CPU mirror and updates `COAT_WGSL_SHA256` in
`scripts/coat-preview.py`. Hashing the whole small shader is deliberately
conservative: it covers the bypass, sampling wrapper, and colour arithmetic
without maintaining a fragile WGSL parser. This is a review tripwire, rather
than a proof of numerical equivalence between GPU and CPU implementations.
