/**
 * Headless emulator test runner: boots every game listed in games-manifest.json
 * on the official Thumby Color WASM runtime and verifies that each one renders
 * frames and responds to button input.
 *
 * Run with: node tests/run_emulator_tests.mjs
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { ThumbyColorHeadlessEmulator, BUTTONS } from "./headless_emulator.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, "games-manifest.json"), "utf8"));

const emu = new ThumbyColorHeadlessEmulator();
await emu.init();

// State each game enters when A is pressed on the title screen. Most go straight
// to "playing"; Micro-Moto's title has LEVELS/SETTINGS, so A opens level_select.
const A_START_STATE = {
    "ThumbPong": "playing",
    "Micro-Moto": "level_select",
    "SpriteBound": "playing",
    "Dig-Dug": "playing",
    "Pacman": "playing",
};

let failures = 0;
for (const [name, entry] of Object.entries(manifest)) {
    try {
        emu.stdoutLines.length = 0;
        emu.stderrLines.length = 0;
        emu.frameCount = 0;
        emu.pressedMask = 0;
        const hostDir = path.join(ROOT, entry.dir);
        emu.mountDirectory(hostDir, `/games/${name}`);
        await emu.bootGame(name);

        assert.ok(
            emu.stdoutLines.includes("__EMU_READY__"),
            `${name}: did not print __EMU_READY__`,
        );
        assert.equal(emu.stderrLines.length, 0, `${name}: unexpected stderr: ${emu.stderrLines.join("\n")}`);

        // Render ~20 title/attract frames.
        await emu.tick(20);
        assert.ok(emu.frameCount >= 20, `${name}: expected >=20 rendered frames, got ${emu.frameCount}`);

        // Button input: press A from the title screen -> should leave "title".
        emu.setButtons(0);
        await emu.tick(1);
        emu.setButtons(BUTTONS.A);
        await emu.tick(3);
        const state = await emu.state();
        const expected = A_START_STATE[name] || "playing";
        assert.equal(state, expected, `${name}: A-start did not reach "${expected}" (got ${state})`);

        console.log(`[PASS] ${name}: booted, rendered ${emu.frameCount} frames, A-start -> ${state}`);
    } catch (err) {
        failures++;
        console.log(`[FAIL] ${name}: ${err.message}`);
        if (emu.stderrLines.length) console.log("  stderr:", emu.stderrLines.slice(-4).join("\n  "));
    }
}

if (failures === 0) {
    console.log("\nAll games boot, render, and respond to input in the headless emulator.");
    process.exit(0);
} else {
    console.log(`\n${failures} game(s) failed.`);
    process.exit(1);
}
