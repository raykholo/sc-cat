SolidCat startup check

`solidcat.mjs` starts a single 30 s deadline before navigation in each fresh
light/dark profile and each language session. After the API is installed, it
checks `window.__solidcraft.startup`. When present, only `startup.ready === true`
passes the readiness gate. The app latches readiness after two completed frames
and startup settlement; `lastStep` identifies pending work (`frames`, `viewport`,
`initialFile`, `files`, `restoration`, or `ready`). Once observed, the snapshot
remains required even if it subsequently disappears.

On older builds without the snapshot, the check falls back to removal of
`#solidcraft_loading`. Both paths then require two nonempty `ui.handles` replies;
the second reply must arrive within 2 s and the entire check must finish within
the original 30 s deadline. The deadline runs in Node so a blocked browser thread
cannot block the timeout.

Each profile logs `readiness path: startup snapshot` or
`readiness path: overlay + two-handles fallback (startup snapshot absent)` when
the gate passes, followed by `startup check passed via ...` after both replies.
Failures include the selected path, the latest observed `startup.lastStep` and
`frames` (or that no snapshot was observed), the last stage, and console message.

The fallback proves live UI logic with previously published handles. The overlay
is removed after `runner.start`, before startup settles, so that path does not
prove two completed GPU frames or completed shader compilation.
