# Coat mask

The mask uses the atlas dimensions and unchanged cell positions. It is data, not a visible image. Read it with `sc_mask_load`, using nearest texels with no colour conversion or premultiplication.

RGBA bytes mean:

- R: 0 untouched; 1 fur; 2 stripes; 3 belly or muzzle; 4 paws; 5 blaze area; 6 iris; 7 tail tip; 8 ear inner.
- G: 0 head; 1 body; 2 legs; 3 tail.
- B: local u, 0–255, front to back.
- A: local v, 0–255, top to bottom. This is data even when zero.

The second render uses the same drawing calls, transforms, and clipping. It disables antialiasing and renders outlines as untouched. Each visible region's bounding box supplies its local coordinates; the cat faces right, so u increases leftward. Blaze and tail tip are selected procedurally within their regions. Props and highlights stay untouched. `python3 art/make_cat.py .lane --mask-only` generates only the mask; the ordinary art generation also writes it. Never regenerate the shipped colour atlas merely to update a mask.

The default coat bypasses all arithmetic. Other coats scale the new colour by the texel's lightness relative to its original part colour. Highlights are bounded below pure white, with a small lift for black fur. Markings use a smooth edge in local coordinates; band width is measured along u. The CPU mirror is `coat()` in `scripts/coat-preview.py`.
