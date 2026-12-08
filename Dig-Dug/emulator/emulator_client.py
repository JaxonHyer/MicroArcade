"""Python driver for the Headless Official Thumby Color IDE Emulator."""

import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER_MJS = os.path.join(HERE, "headless_thumby_color.mjs")
DEFAULT_GAME_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "MicroArcade", "Dig-Dug")


def run_emulator(
    max_frames=120,
    inputs=None,
    capture_frames=None,
    screenshot_dir=None,
    uncap_fps=True,
    python_script=None,
    game_dir=None,
    game_name="Dig-Dug",
    seed_saves=None,
    png_scale=3,
    sample_regions=None,
    heap_size=None,
    timeout=90,
):
    """Execute a headless Thumby Color emulator session and return the JSON report."""
    config = {
        "gameDir": game_dir or DEFAULT_GAME_DIR,
        "gameName": game_name,
        "maxFrames": max_frames,
        "uncapFps": uncap_fps,
        "inputs": inputs or [],
        "captureFrames": capture_frames if capture_frames is not None else [max_frames],
        "screenshotDir": screenshot_dir,
        "pngScale": png_scale,
    }
    if heap_size is not None:
        config["heapSize"] = int(heap_size)
    if python_script is not None:
        config["pythonScript"] = python_script
    if seed_saves is not None:
        config["seedSaves"] = seed_saves
    if sample_regions is not None:
        config["sampleRegions"] = sample_regions

    proc = subprocess.run(
        ["node", RUNNER_MJS, "--config-json", json.dumps(config)],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if not proc.stdout.strip():
        raise RuntimeError(
            f"Headless emulator exited with code {proc.returncode} and empty stdout.\nSTDERR:\n{proc.stderr}"
        )
    data = json.loads(proc.stdout)
    data["processExitCode"] = proc.returncode
    data["hostStderr"] = proc.stderr
    return data
