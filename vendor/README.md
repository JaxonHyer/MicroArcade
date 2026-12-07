# Vendored Thumby Color MicroPython / WASM Runtime

`micropython.mjs` and `micropython.wasm` are the official TinyCircuits Thumby
Color MicroPython WebAssembly runtime (from the
[TinyCircuits-MicroPython-Editor](https://github.com/TinyCircuits/TinyCircuits-MicroPython-Editor),
rev `5d7ea7b6`). They are byte-identical to the copy under
`Dig-Dug/emulator/vendor/` and are vendored here so the root [`index.html`](../index.html)
web emulator can load them without depending on a specific game's subdirectory.

## Checksums

| File | sha256 |
| --- | --- |
| `micropython.mjs`  | `bb299547961046c929261e4dd294a7900ed2cb021a82a467f74e5eb906620f29` |
| `micropython.wasm` | `e04d11dfa3171bead3ec6996db719c81e67a883a358a8ac3b62b8e4dbaa04648` |

Verify with:

```bash
sha256sum vendor/micropython.mjs vendor/micropython.wasm
```

## JS-global contract

The runtime calls back into JavaScript through three globals that the host page
must define before (or right after) `loadMicroPython()` resolves:

- **`self.main_call()`** — invoked when the C engine needs to run Python main code.
- **`self.get_pressed_buttons()`** — returns an integer bitmask of currently
  pressed buttons (`A=1, B=2, UP=4, DOWN=8, LEFT=16, RIGHT=32, LB=64, RB=128, MENU=256`).
- **`self.update_display(ptr)`** — receives a pointer to a 128×128 RGB565
  framebuffer (128 × 128 × 2 bytes) that the host renders to a canvas.

## API

```js
const { loadMicroPython } = await import("./vendor/micropython.mjs");
const mp = await loadMicroPython({
  stdout: (line) => console.log(line),
  stderr: (line) => console.error(line),
  heapsize: (520 * 1000) + (2 * 1024 * 1024),
  linebuffer: true,
});
// mp._module  — Emscripten Module (HEAPU8, ccall, …)
// mp.FS       — Emscripten filesystem (mkdirTree, writeFile, readFile, …)
// mp.globals  — read/write __main__.__dict__
```

Python code runs via `mp._module.ccall("mp_js_do_exec_async", …)`.
