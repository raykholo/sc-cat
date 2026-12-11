# Yarn input

Behaviour mask bit 256 means the yarn is out; masks are clamped to 0..511.
The host toggles this bit from its card and menu, and clears it after two minutes
without interaction. `sc.buttons: u32`, beside `clicks` in the frame uniforms,
uses bit 0 for primary held. Sprite 3 takes clicks while yarn is visible.
The host must count these clicks as touches for its timeout.

State row 17 is reserved for yarn: columns 0 position/velocity, 1 previous pointer
and filtered velocity, 2 grabbed/opacity/unwind/bat cooldown, 3 clock/buttons.
Rows 1..16 retain the hole scan. The grid height is 18. Sprite 3 replaces the
second paw-print pair while visible. The cat and tree toy retain their own sprites.
The thread is drawn in the same rectangle. Existing pounce, bat, and watch atlas
poses remain available without duplicating cells.
