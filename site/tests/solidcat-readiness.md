SolidCat startup check

`solidcat.mjs` starts a single 30 s deadline before navigation in each fresh
light/dark profile and each language session. It requires the API, removal of
`#solidcraft_loading`, and two nonempty `ui.handles` replies. The second reply
must arrive within 2 s. Failures report the last completed stage and the last
console message. The deadline runs in Node so a blocked browser thread cannot
block the timeout.

Reference inspection: `apps/solidcraft-web/src/main.rs` removes the loading
overlay after `runner.start` returns (around line 1927). This is earlier than
settled startup. `apps/solidcraft-web/src/api.rs` queues requests and polls replies
from shell logic; `crates/ui-egui/src/control.rs` publishes handles from the
previous UI frame. No completed-frame counter or settled-startup signal is
exposed by that web host. The two replies prove live UI logic with previously
published UI. They do not prove two GPU frames or completed shader compilation.

FORK.patch follow-up (app-side text)

In `apps/solidcraft-web/src/main.rs`, add a per-Shell completed-frame counter
and a latched readiness state, initially false. Publish a read-only
`window.__solidcraft.startup` snapshot containing `frames`, `ready`, and
`lastStep`. Advance the counter only after a completed UI/render cycle. Set
`ready` only after at least two completed frames and settlement of the web
startup tasks. These include viewport pipeline preparation and pending initial
file restoration. Use the same pipeline settlement criterion as the desktop
`self.setup.settled()` gate; expose the pending task as `lastStep`. Request a
second repaint during startup. Do not set readiness when the API is installed
or when `runner.start` returns. Then replace this test's overlay fallback with
that snapshot's readiness gate and retain the bounded second handle query.
