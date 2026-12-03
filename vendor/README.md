# Bundled Thumby Color runtime

`micropython.mjs` and `micropython.wasm` are the official TinyCircuits Thumby Color
MicroPython runtime, pinned from
[`TinyCircuits/TinyCircuits-MicroPython-Editor`](https://github.com/TinyCircuits/TinyCircuits-MicroPython-Editor)
at revision `5d7ea7b6` (`app/src/js/`). The web emulator (`index.html`) loads these
same-origin files so the page works without third-party fetch/CORS access.

This runtime provides the `engine_*` modules (`engine`, `engine_io`, `engine_draw`,
`engine_audio`, `engine_save`, `engine_resources`, `engine_main`) the games import,
and exposes three JS globals the page supplies:

- `get_pressed_buttons()` — returns the current button bitmask.
- `update_display(ptr)` — called with a pointer to the 128×128 RGB565 framebuffer
  after each frame; the page reads it and paints the canvas.
- `main_call()` — the per-frame yield hook (a no-op is fine when ticking is driven
  from `requestAnimationFrame`).

SHA-256:

- `micropython.mjs`: `bb299547961046c929261e4dd294a7900ed2cb021a82a467f74e5eb906620f29`
- `micropython.wasm`: `e04d11dfa3171bead3ec6996db719c81e67a883a358a8ac3b62b8e4dbaa04648`
