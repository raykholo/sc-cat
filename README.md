# SolidCat, PURRveyor of SolidCAD

A ginger cat that lives along the bottom of the SolidCraft view while you work.

![SolidCat sees the pointer resting nearby, crouches, wiggles, and pounces](media/pounce.gif)

## What it does

- **Visits now and then.** It walks in, finds a free spot along the bottom of the view (never on top
  of a panel or toolbar, sometimes right beside one), and sits down.
- **Passes the time like a cat.** It grooms (licks a paw, wipes its face), loafs with its paws tucked
  in, stretches front and back, and gives the occasional slow blink. After a long while it curls up
  to sleep with its tail over its nose, then gets up, stretches, and wanders off.
- **Notices the pointer.** Its ears turn toward the pointer and its tail flicks when it's close.
- **Plays, once a visit.** When the pointer rests low in an empty part of the view, the cat watches it
  for a moment, then either walks over and sits beside it, or crouches, wiggles, and pounces.
- **Now and then, a stalk.** Rarely, it stalks something only it can see, wiggles, and pounces on it.
- **Gets out of your way.** While you're working (dragging, using a tool, or hovering the model or a
  panel) it doesn't play; it settles down and watches, or naps. Click it and it trots off until its
  next visit.
- **Respects reduced motion.** When the operating system asks for reduced motion, it shows a single
  sleeping pose and doesn't move.

It comes with a still version (one sleeping pose) and matching day and night themes. A size
setting (0.25 to 1.5, default 0.66) scales the cat; its walking speed scales with it.

| Walk over | Rare stalk |
|---|---|
| ![SolidCat watches the pointer, walks over, and sits beside it](media/walk-over.gif) | ![SolidCat stalks, wiggles, and pounces on nothing in particular](media/stalk-hunt.gif) |

The motion is still being tuned.

## Requirements

SolidCat is an overlay: it draws over the model and grid, under all of SolidCraft's own controls,
and reads the pointer. That needs the plugin overlay API (`shaders@0.3`) proposed in
[tangency-labs/solidcraft#27798](https://github.com/tangency-labs/solidcraft/pull/27798). Until a
SolidCraft release includes it, SolidCraft will not load this plugin.

## Install

1. Build the package: `bash build.sh` (needs Python 3 and `zip`). It writes `dist/solidcat.zip`.
2. In SolidCraft, open Preferences › Plugins and install `dist/solidcat.zip`.
3. On SolidCat's card, choose the animated or still overlay, and the day or night theme if you like.

Overlays never appear in renders or exports.

## How it's made

All art is original and drawn by script: `art/make_cat.py` builds every frame from a simple vector
rig and packs them into `src/cat-atlas.png` (run `python3 art/make_cat.py OUT_DIR`; it needs
ImageMagick). The walk, trot, and stalk are computed from limb movement rather than posed by hand, so
a paw on the ground never slides. `art/GAIT.md` describes the gaits and cites the public-domain
reference photographs we checked them against. The shader (`src/pointer-cat.wgsl`) runs the cat's
behavior and picks each frame.

## License

MIT. See [LICENSE](LICENSE) and [ATTRIBUTION.md](ATTRIBUTION.md).

## The SolidCat app

SolidCat is also a whole build of SolidCraft: our cat navigator (a cat tree for turning the view, with the
cube beside it), our cat theme in a day and a night version, and the cat itself. Try it in your browser,
nothing to install: **https://raykholo.github.io/solidcat/**

The page is rebuilt on each new SolidCraft release. Desktop builds for Linux, Windows, and macOS come with the
tagged releases of this repository.

It is built on [SolidCraft](https://github.com/tangency-labs/solidcraft), free and open source; we add the cat
and change nothing else.

Day backgrounds are chosen in Preferences > Appearance's existing theme browser:
SolidCat (cream), SolidCat, soft peach, SolidCat, apricot, or SolidCat, bold orange.
When following the system appearance, select the Day slot first. The choice is saved
with the appearance preferences; the Night slot keeps its existing theme.
The plugin package also offers these palettes under their SolidCat names.

`FORK.patch` adds the three palettes to the app's embedded themes, enabled only for
SolidCat builds. Apply it to the SolidCraft fork's `cat` branch before building the
site: browser builds use embedded themes rather than reading plugin theme files
from disk. Cream remains the default day theme. The site browser proof records
`solidcat-day-{cream,peach,apricot,orange}.png` in the existing evidence upload.
Run `python3 scripts/day-contrast.py` to check the four palettes' text and accent
contrast against their panels.

Preferences > Appearance also offers Cat energy: Calm (the default), Playful,
Zoomies, Chaos, or Match the background. Fixed levels work with any theme.
Reduced motion always uses Calm. Matching uses cream, soft peach, apricot,
and bold orange in increasing energy order; night stays Calm.
The browser proof records `solidcat-energy-{calm,playful,zoomies,chaos}.gif`
and compares exported design bytes before and after each clip.
