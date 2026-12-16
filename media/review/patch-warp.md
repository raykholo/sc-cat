# Coat patches under chonk

The calico and tuxedo contact sheets show sit, walk, loaf, and groom at
chonk 0, 0.3, and 1. Each row uses the animation's first frame. Before and
after are identical: this change adds regression coverage without changing
mask data, the shader, or goldens.

The silhouette check compares recoloured texels against the default coat at
the same frame and chonk, including antialiased coverage. It also requires
identical alpha for the entire frame. The regression test covers every frame
of these four animations; the local measurement uses the contact sheet frames.

Visual review: the body patches follow the lean and expanded torso, and the
blaze and chest remain within the head and chest. The walk legs and groom paw
retain existing silhouette defects; no outline ratchet is changed here.

Local measurement passed for all 24 coat/pose/chonk combinations: zero
recoloured texels outside the warped silhouette, with identical alpha coverage.
No mask fix or golden refresh was needed. Full animation coverage remains for CI.
