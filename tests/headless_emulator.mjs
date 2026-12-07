/**
 * Headless Node.js host for the official TinyCircuits Thumby Color WebAssembly
 * MicroPython emulator. Mirrors the JS globals that index.html provides to the
 * runtime so games can be booted and driven frame-by-frame without a browser.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");

export const BUTTONS = {
    A: 0b0000000000000001,
    B: 0b0000000000000010,
    UP: 0b0000000000000100,
    DOWN: 0b0000000000001000,
    LEFT: 0b0000000000010000,
    RIGHT: 0b0000000000100000,
    LB: 0b0000000001000000,
    RB: 0b0000000010000000,
    MENU: 0b0000000100000000,
};

export class ThumbyColorHeadlessEmulator {
    constructor() {
        this.mp = null;
        this.pressedMask = 0;
        this.frameCount = 0;
        this.lastFrame = null;
        this.stdoutLines = [];
        this.stderrLines = [];
        this.onFrame = null;
    }

    async init() {
        const { loadMicroPython } = await import(
            pathToFileURL(path.join(ROOT, "vendor/micropython.mjs")).href
        );
        globalThis.self = globalThis;
        globalThis.main_call = () => {};
        globalThis.get_pressed_buttons = () => this.pressedMask;
        globalThis.update_display = (ptr) => {
            this.frameCount++;
            this.lastFrame = Buffer.from(
                this.mp._module.HEAPU8.subarray(ptr, ptr + 128 * 128 * 2)
            );
            if (this.onFrame) this.onFrame(this.frameCount, this.lastFrame);
        };
        this.mp = await loadMicroPython({
            stdout: (line) => this.stdoutLines.push(line),
            stderr: (line) => this.stderrLines.push(line),
            heapsize: (520 * 1000) + (2 * 1024 * 1024),
            linebuffer: true,
        });
        this.mp.FS.mkdirTree("/system");
        this.mp.FS.mkdirTree("/games");
        this.mp.FS.mkdirTree("/Saves");
    }

    mountDirectory(hostDir, virtualDir) {
        this.mp.FS.mkdirTree(virtualDir);
        for (const entry of fs.readdirSync(hostDir, { withFileTypes: true })) {
            if (entry.name === "__pycache__" || entry.name.startsWith(".")) continue;
            const src = path.join(hostDir, entry.name);
            const dst = `${virtualDir}/${entry.name}`;
            if (entry.isDirectory()) this.mountDirectory(src, dst);
            else if (entry.isFile()) this.mp.FS.writeFile(dst, fs.readFileSync(src));
        }
    }

    setButtons(mask) { this.pressedMask = mask; }

    async runPython(code) {
        const M = this.mp._module;
        const len = M.lengthBytesUTF8(code);
        const buf = M._malloc(len + 1);
        M.stringToUTF8(code, buf, len + 1);
        const value = M._malloc(12);
        M.setValue(value, 0, "i32");
        try {
            await M.ccall(
                "mp_js_do_exec_async", "number", ["pointer", "number", "pointer"],
                [buf, len, value], { async: true },
            );
            if (M.getValue(value, "i32") === -1) {
                const strLen = M.getValue(value + 4, "i32");
                const strPtr = M.getValue(value + 8, "i32");
                const raw = M.UTF8ToString(strPtr, strLen);
                M._free(strPtr);
                const [errType, errMsg] = raw.split("\x04");
                const err = new Error(errMsg || errType || "PythonError");
                err.name = errType || "PythonError";
                throw err;
            }
        } finally {
            M._free(buf);
            M._free(value);
        }
    }

    bootGame(name) {
        const target = `/games/${name}`;
        return this.runPython(`
import sys, os, engine_main, engine_save
for _m in ("main","themes","storage","save","audio_haptics","audio",
           "pong_engine","renderer","moto_engine","level_catalog",
           "game_core","gfx","levels","platform_engine",
           "digdug_engine","entities","sprites","constants",
           "pacman_engine","maze"):
    sys.modules.pop(_m, None)
engine_save._init_saves_dir("/Saves/Games/${name}")
sys.path.append("${target}"); os.chdir("${target}")
import main as _game_main
_game_main.emu_setup()
def __emu_tick(n=1):
    for _ in range(n): _game_main.emu_tick()
def __state():
    g = _game_main._game
    return getattr(g, "state", "?") if hasattr(g, "state") else "?"
print("__EMU_READY__")
`);
    }

    async tick(n = 1) { await this.runPython(`__emu_tick(${n})`); }

    async state() {
        const before = this.stdoutLines.length;
        await this.runPython('print("__S__" + __state())');
        for (let i = this.stdoutLines.length - 1; i >= before; i--) {
            if (this.stdoutLines[i].startsWith("__S__")) {
                return this.stdoutLines[i].slice(5);
            }
        }
        return null;
    }
}
