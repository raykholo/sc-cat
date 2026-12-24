Walk warp review

The image has before/after pairs in columns, with chonk 0, 0.3, and 1 in rows.
The curled paw outlines now travel with the legs and torso. The middle pair
retains the original atlas pixels.

Default walk frames 0–15 at chonk 0 and 1: no warp pieces remain.
Tabby is compared against default at the same frame and amount, including
piece descriptions. The Fold ratchet loses its 32 walk entries. There were
no walk entries in KNOWN_WARP_PIECES to remove.

Relabelling walking legs as body paint was tried first. It removed the pieces
but changed local markings, Persian fur, and body bounds. The final change
keeps the mask data and uses a continuous walk sampling path for house and
Fold, leaving the Persian compositor intact. Shader and CPU paths agree.
The packaged animated shader is 59316 bytes against the 61440-byte gate.

Refreshed goldens, each for the connected walk geometry:

- default-chonk-0.png
- default-chonk-1.png
- tabby-chonk-0.png
- tabby-chonk-1.png
- calico-chonk-0.png
- calico-chonk-1.png
- tuxedo-chonk-0.png
- tuxedo-chonk-1.png
- scottish-fold-chonk-0.png
- scottish-fold-chonk-1.png

All chonk 0.3 references and all Persian references remain unchanged.
