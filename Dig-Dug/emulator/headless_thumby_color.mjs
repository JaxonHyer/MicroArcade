#!/usr/bin/env node
/**
 * Headless Official Thumby Color Emulator
 *
 * Adapts the official browser WebWorker simulator from:
 *   - TinyCircuits/TinyCircuits-MicroPython-Editor
 *     (app/src/js/worker/simulator-worker.js, SimulatorPanel.jsx, SimulatorCanvas.jsx,
 *      micropython.mjs, micropython.wasm)
 *   - TinyCircuits/TinyCircuits-Tiny-Game-Engine
 *     (filesystem/system)
 *
 * Runs unmodified Thumby Color MicroPython + C Tiny Game Engine games headlessly
 * under Node.js, feeding hardware button bitmasks via `self.get_pressed_buttons()`,
 * capturing 128x128 RGB565 frames directly from WASM memory via `self.update_display()`,
 * optionally exporting PNG screenshots, and reporting structured JSON results.
 */

import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Official C Tiny Game Engine button bitmasks from SimulatorPanel.jsx
export const BUTTON_CODES = {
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

const SCREEN_W = 128;
const SCREEN_H = 128;
const FRAME_BYTES = SCREEN_W * SCREEN_H * 2;

// CRC32 table for zero-dependency PNG writer
const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    }
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(typeStr, dataBuf) {
  const typeBuf = Buffer.from(typeStr, "ascii");
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(dataBuf.length, 0);
  const crcInput = Buffer.concat([typeBuf, dataBuf]);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(crcInput), 0);
  return Buffer.concat([lenBuf, typeBuf, dataBuf, crcBuf]);
}

/**
 * Encode a 128x128 little-endian RGB565 buffer into an RGB888 PNG (matching SimulatorCanvas.jsx).
 */
export function encodeRGB565ToPNG(rgb565Bytes, scale = 1) {
  const outW = SCREEN_W * scale;
  const outH = SCREEN_H * scale;
  const stride = 1 + outW * 3;
  const raw = Buffer.alloc(stride * outH);

  for (let y = 0; y < SCREEN_H; y++) {
    for (let sy = 0; sy < scale; sy++) {
      const outY = y * scale + sy;
      const rowOff = outY * stride;
      raw[rowOff] = 0; // filter type 0 (None)
      for (let x = 0; x < SCREEN_W; x++) {
        const ipx = y * SCREEN_W + x;
        const c16 = (rgb565Bytes[ipx * 2 + 1] << 8) | rgb565Bytes[ipx * 2];
        const r = ((c16 >> 11) & 0x1f) << 3;
        const g = ((c16 >> 5) & 0x3f) << 2;
        const b = (c16 & 0x1f) << 3;
        for (let sx = 0; sx < scale; sx++) {
          const pxOff = rowOff + 1 + (x * scale + sx) * 3;
          raw[pxOff] = r;
          raw[pxOff + 1] = g;
          raw[pxOff + 2] = b;
        }
      }
    }
  }

  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(outW, 0);
  ihdr.writeUInt32BE(outH, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB truecolor
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const idat = zlib.deflateSync(raw);
  return Buffer.concat([
    sig,
    pngChunk("IHDR", ihdr),
    pngChunk("IDAT", idat),
    pngChunk("IEND", Buffer.alloc(0)),
  ]);
}

/**
 * Compute compact statistics & FNV-1a hash of a 128x128 RGB565 frame.
 */
export function summarizeFrame(rgb565Bytes, sampleRegions = []) {
  let hash = 0x811c9dc5;
  let nonBlack = 0;
  const uniqueColors = new Set();

  for (let ipx = 0; ipx < SCREEN_W * SCREEN_H; ipx++) {
    const lo = rgb565Bytes[ipx * 2];
    const hi = rgb565Bytes[ipx * 2 + 1];
    const c16 = (hi << 8) | lo;
    if (c16 !== 0) nonBlack++;
    uniqueColors.add(c16);
    hash ^= lo;
    hash = Math.imul(hash, 0x01000193) >>> 0;
    hash ^= hi;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }

  const regions = {};
  for (const reg of sampleRegions) {
    const { name, x, y, w, h } = reg;
    let regNonBlack = 0;
    const regColors = new Set();
    for (let py = Math.max(0, y); py < Math.min(SCREEN_H, y + h); py++) {
      for (let px = Math.max(0, x); px < Math.min(SCREEN_W, x + w); px++) {
        const idx = (py * SCREEN_W + px) * 2;
        const c16 = (rgb565Bytes[idx + 1] << 8) | rgb565Bytes[idx];
        if (c16 !== 0) regNonBlack++;
        regColors.add(c16);
      }
    }
    regions[name] = {
      nonBlack: regNonBlack,
      totalPixels: w * h,
      uniqueColors: regColors.size,
    };
  }

  return {
    hash: hash.toString(16).padStart(8, "0"),
    nonBlackPixels: nonBlack,
    uniqueColors: uniqueColors.size,
    regions,
  };
}

function copyHostDirToSimulatorFS(mp, hostDir, simDir) {
  mp.FS.mkdirTree(simDir);
  for (const entry of fs.readdirSync(hostDir, { withFileTypes: true })) {
    if (entry.name === "__pycache__" || entry.name.startsWith(".")) continue;
    const srcPath = path.join(hostDir, entry.name);
    const dstPath = simDir === "/" ? `/${entry.name}` : `${simDir}/${entry.name}`;
    if (entry.isDirectory()) {
      copyHostDirToSimulatorFS(mp, srcPath, dstPath);
    } else if (entry.isFile()) {
      mp.FS.writeFile(dstPath, fs.readFileSync(srcPath));
    }
  }
}

function readSimulatorDirFlat(mp, simDir, out = {}) {
  let entries;
  try {
    entries = mp.FS.readdir(simDir);
  } catch {
    return out;
  }
  for (const name of entries) {
    if (name === "." || name === "..") continue;
    const full = simDir === "/" ? `/${name}` : `${simDir}/${name}`;
    const stat = mp.FS.lstat(full);
    const isDir = (stat.mode & 0o170000) === 0o040000;
    if (isDir) {
      readSimulatorDirFlat(mp, full, out);
    } else {
      const bytes = mp.FS.readFile(full, { encoding: "binary" });
      out[full] = {
        size: bytes.length,
        textPreview: Buffer.from(bytes).toString("utf8").slice(0, 512),
        hexPreview: Buffer.from(bytes.slice(0, 64)).toString("hex"),
      };
    }
  }
  return out;
}

function computeButtonsMask(frameIndex, inputEvents) {
  let mask = 0;
  for (const ev of inputEvents) {
    const start = ev.startFrame ?? ev.frame ?? 0;
    const end = ev.endFrame ?? ev.frame ?? start;
    if (frameIndex >= start && frameIndex <= end) {
      for (const btn of ev.buttons || []) {
        const code = BUTTON_CODES[String(btn).toUpperCase()];
        if (code) mask |= code;
      }
    }
  }
  return mask;
}

export async function runHeadlessSession(config) {
  const vendorDir = config.vendorDir || path.join(__dirname, "vendor");
  const mpModulePath = path.join(vendorDir, "micropython.mjs");
  const systemDir = path.join(vendorDir, "system");

  if (!fs.existsSync(mpModulePath)) {
    throw new Error(
      `Missing official simulator runtime at ${mpModulePath}. Run python3 Dig-Dug/emulator/setup_emulator.py first.`
    );
  }

  const gameDir = path.resolve(config.gameDir || path.join(__dirname, "..", "..", "MicroArcade", "Dig-Dug"));
  const gameName = config.gameName || "Dig-Dug";
  const simGameDir = `/Games/${gameName}`;
  const runPath = config.runPath || `${simGameDir}/main.py`;
  const maxFrames = config.maxFrames ?? 120;
  const uncapFps = config.uncapFps ?? true;
  const inputEvents = config.inputs || [];
  const captureFrames = new Set(config.captureFrames || [maxFrames]);
  const screenshotDir = config.screenshotDir ? path.resolve(config.screenshotDir) : null;
  const pngScale = config.pngScale ?? 3;
  const sampleRegions = config.sampleRegions || [
    { name: "hud", x: 0, y: 0, w: 128, h: 7 },
    { name: "sky", x: 0, y: 7, w: 128, h: 9 },
    { name: "dirt", x: 0, y: 16, w: 128, h: 112 },
  ];

  if (screenshotDir) {
    fs.mkdirSync(screenshotDir, { recursive: true });
  }

  const stdoutLines = [];
  const stderrLines = [];
  const captured = {};
  let frameCount = 0;
  let lastFrameBuf = null;
  let mp = null;

  const realDateNow = Date.now.bind(Date);
  let virtualNowMs = realDateNow();
  if (uncapFps) {
    // Advance deterministic virtual clock so C millis(), engine.fps_limit(60),
    // engine.dt(), and engine_io button autorepeat run at exact 60Hz with zero sleep.
    Date.now = () => {
      virtualNowMs += 1;
      return virtualNowMs;
    };
  }

  globalThis.self = globalThis;
  globalThis.main_call = () => {};
  globalThis.get_pressed_buttons = () => computeButtonsMask(frameCount, inputEvents);
  globalThis.update_display = (screenBufferPtr) => {
    if (uncapFps) {
      virtualNowMs += 16; // ~17ms per frame = 60 FPS deterministic step
    }
    frameCount++;
    const slice = new Uint8Array(
      mp._module.HEAPU8.buffer,
      screenBufferPtr,
      FRAME_BYTES
    ).slice();
    lastFrameBuf = slice;

    if (captureFrames.has(frameCount)) {
      const info = summarizeFrame(slice, sampleRegions);
      if (screenshotDir) {
        const pngName = `frame_${String(frameCount).padStart(4, "0")}.png`;
        const pngPath = path.join(screenshotDir, pngName);
        fs.writeFileSync(pngPath, encodeRGB565ToPNG(slice, pngScale));
        info.pngPath = pngPath;
      }
      captured[frameCount] = info;
    }

    if (maxFrames > 0 && frameCount >= maxFrames) {
      throw { __headlessMaxFramesReached: true };
    }
  };

  const { loadMicroPython } = await import(pathToFileURL(mpModulePath).href);

  mp = await loadMicroPython({
    stdout: (line) => stdoutLines.push(String(line)),
    stderr: (line) => stderrLines.push(String(line)),
    stdin: () => {},
    heapsize: config.heapSize ?? (520 * 1000 + 2 * 1024 * 1024),
    linebuffer: true,
  });

  // Populate default simulator filesystem (/system + /Games/<gameName>)
  copyHostDirToSimulatorFS(mp, systemDir, "/system");
  mp.FS.mkdirTree("/Games");
  mp.FS.mkdirTree(`/Saves${simGameDir}`);
  copyHostDirToSimulatorFS(mp, gameDir, simGameDir);

  if (config.seedSaves) {
    for (const [relPath, bytesOrStr] of Object.entries(config.seedSaves)) {
      const full = `/Saves${simGameDir}/${relPath}`;
      mp.FS.mkdirTree(path.posix.dirname(full));
      const data = typeof bytesOrStr === "string"
        ? Buffer.from(bytesOrStr, "utf8")
        : Buffer.from(bytesOrStr);
      mp.FS.writeFile(full, data);
    }
  }

  let stoppedByMaxFrames = false;
  let pythonError = null;
  const startWallMs = realDateNow();

  try {
    if (config.pythonScript) {
      await mp.runPythonAsync(config.pythonScript);
    } else {
      // Exact simulator-worker.js boot flow from TinyCircuits-MicroPython-Editor
      const bootCode = `
import sys
import os
import engine_save
engine_save._init_saves_dir("/Saves/${simGameDir}")
sys.path.append("${simGameDir}")
os.chdir("${simGameDir}")
execfile("${runPath}")
`;
      await mp.runPythonAsync(bootCode);
    }
  } catch (err) {
    if (err && err.__headlessMaxFramesReached) {
      stoppedByMaxFrames = true;
    } else {
      pythonError = {
        name: err?.name || "Error",
        type: err?.type || null,
        message: err?.message || String(err),
      };
    }
  } finally {
    Date.now = realDateNow;
  }

  const elapsedMs = realDateNow() - startWallMs;

  if (lastFrameBuf && !captured[frameCount]) {
    const info = summarizeFrame(lastFrameBuf, sampleRegions);
    if (screenshotDir && captureFrames.has(-1)) {
      const pngPath = path.join(screenshotDir, `frame_final_${String(frameCount).padStart(4, "0")}.png`);
      fs.writeFileSync(pngPath, encodeRGB565ToPNG(lastFrameBuf, pngScale));
      info.pngPath = pngPath;
    }
    captured.final = info;
  }

  const savedFiles = readSimulatorDirFlat(mp, `/Saves${simGameDir}`);

  return {
    ok: pythonError === null,
    framesRendered: frameCount,
    stoppedByMaxFrames,
    elapsedMs,
    stdout: stdoutLines,
    stderr: stderrLines,
    pythonError,
    capturedFrames: captured,
    savedFiles,
  };
}

// CLI entry point
if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  const args = process.argv.slice(2);
  let config = {};

  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (arg === "--config" && args[i + 1]) {
      config = JSON.parse(fs.readFileSync(args[++i], "utf8"));
    } else if (arg === "--config-json" && args[i + 1]) {
      config = JSON.parse(args[++i]);
    } else if (arg === "--frames" && args[i + 1]) {
      config.maxFrames = parseInt(args[++i], 10);
    } else if (arg === "--game-dir" && args[i + 1]) {
      config.gameDir = args[++i];
    } else if (arg === "--screenshots" && args[i + 1]) {
      config.screenshotDir = args[++i];
    } else if (arg === "--realtime") {
      config.uncapFps = false;
    }
  }

  runHeadlessSession(config)
    .then((result) => {
      process.stdout.write(JSON.stringify(result, null, 2) + "\n");
      process.exit(result.ok ? 0 : 1);
    })
    .catch((err) => {
      console.error(err);
      process.exit(2);
    });
}
