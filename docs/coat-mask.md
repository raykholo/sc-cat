# Coat mask

The mask uses the atlas dimensions and unchanged cell positions. It is data, not a visible image. Read it with `sc_mask_load`, using nearest texels with no colour conversion or premultiplication.

RGBA bytes mean:

- R: 0 untouched; 1 fur; 2 stripes; 3 belly or muzzle; 4 paws; 5 blaze area; 6 iris; 7 tail tip; 8 ear inner.
- G: low two bits: 0 head; 1 body; 2 legs; 3 tail. Upper six bits: stripe-free relative form lightness, 0–63.
- B: local u, 0–255, front to back.
- A: local v, 0–255, top to bottom. This is data even when zero.

The second render uses the same drawing calls, transforms, and clipping. It disables antialiasing and renders outlines as untouched. Each visible region's bounding box supplies its local coordinates; the cat faces right, so u increases leftward. The curved blaze is drawn in the head geometry before the muzzle and facial details, following every head transform. Tail tips are selected within their region. Props and highlights stay untouched. `python3 art/make_cat.py .lane --mask-only` generates only the mask; the ordinary art generation also writes it. Never regenerate the shipped colour atlas merely to update a mask.

The default coat bypasses all arithmetic. Coats with stripes retain the original colour scaling. Coats without stripes multiply the coat colour by the stripe-free form lightness stored in G. A second colour render with stripe ink removed supplies this lightness, including the underlying gradients, and shadows. White highlights therefore reach the coat colour, while shadows retain relative form shading. For coats with stripes, highlights are bounded below pure white, with a small lift for black fur. Markings use a smooth edge in local coordinates; band width is measured along u. The CPU mirror is `coat()` in `scripts/coat-preview.py`.

Chonk is applied before both atlas and coat-mask sampling. Palette slot 15.x
controls horizontal body girth and downward belly sag; 0.3 bypasses the warp.
The CPU mirror is `chonk_source()` in `scripts/coat-preview.py`; pass a third
argument (0–1) to select chonk. `scripts/chonk-media.py` checks every default
atlas cell at 0.3 and with old-host settings, then produces CPU preview GIFs
for walk, sit, and loaf. These previews do not replace host GPU harness checks.
