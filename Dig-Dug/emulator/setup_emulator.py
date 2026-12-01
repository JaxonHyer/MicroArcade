#!/usr/bin/env python3
"""Verify or fetch the official Thumby Color IDE simulator runtime from GitHub.

Upstream repositories:
- https://github.com/TinyCircuits/TinyCircuits-MicroPython-Editor (app/src/js/micropython.{mjs,wasm})
- https://github.com/TinyCircuits/TinyCircuits-Tiny-Game-Engine (filesystem/system)
"""

import os
import shutil
import subprocess
import tempfile

EDITOR_REPO = "https://github.com/TinyCircuits/TinyCircuits-MicroPython-Editor.git"
ENGINE_REPO = "https://github.com/TinyCircuits/TinyCircuits-Tiny-Game-Engine.git"

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR_DIR = os.path.join(HERE, "vendor")


def is_vendor_ready():
    required = [
        os.path.join(VENDOR_DIR, "micropython.mjs"),
        os.path.join(VENDOR_DIR, "micropython.wasm"),
        os.path.join(VENDOR_DIR, "system", "assets", "font5x7.bmp"),
        os.path.join(VENDOR_DIR, "system", "assets", "font3x5.bmp"),
    ]
    return all(os.path.isfile(p) for p in required)


def ensure_official_emulator(force=False):
    if is_vendor_ready() and not force:
        return VENDOR_DIR

    os.makedirs(VENDOR_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="thumby_color_ide_") as tmp:
        editor_dir = os.path.join(tmp, "editor")
        engine_dir = os.path.join(tmp, "engine")
        subprocess.check_call(["git", "clone", "--depth", "1", EDITOR_REPO, editor_dir])
        subprocess.check_call(["git", "clone", "--depth", "1", ENGINE_REPO, engine_dir])

        shutil.copy2(
            os.path.join(editor_dir, "app", "src", "js", "micropython.mjs"),
            os.path.join(VENDOR_DIR, "micropython.mjs"),
        )
        shutil.copy2(
            os.path.join(editor_dir, "app", "src", "js", "micropython.wasm"),
            os.path.join(VENDOR_DIR, "micropython.wasm"),
        )
        dst_sys = os.path.join(VENDOR_DIR, "system")
        if os.path.exists(dst_sys):
            shutil.rmtree(dst_sys)
        shutil.copytree(
            os.path.join(engine_dir, "filesystem", "system"),
            dst_sys,
        )
        lic = os.path.join(engine_dir, "LICENSE.txt")
        if os.path.isfile(lic):
            shutil.copy2(lic, os.path.join(VENDOR_DIR, "LICENSE.txt"))

    return VENDOR_DIR


if __name__ == "__main__":
    path = ensure_official_emulator()
    print("Official Thumby Color IDE simulator ready at:", path)
