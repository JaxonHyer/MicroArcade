"""Static sanity checks for the root browser emulator (index.html) and its mounts.

These verify the web emulator's wiring without a browser: the manifest lists real
files, the page references the pinned WASM runtime, and each game's main.py
exposes the emulator hooks the page drives.
"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_SHA = {
    "vendor/micropython.mjs": "bb299547961046c929261e4dd294a7900ed2cb021a82a467f74e5eb906620f29",
    "vendor/micropython.wasm": "e04d11dfa3171bead3ec6996db719c81e67a883a358a8ac3b62b8e4dbaa04648",
}

# Games the emulator must support and their runtime directories.
GAMES = {
    "ThumbPong": "MicroArcade/ThumbPong",
    "Micro-Moto": "MicroArcade/Micro-Moto",
    "SpriteBound": "MicroArcade/SpriteBound",
    "Dig-Dug": "MicroArcade/Dig-Dug",
    "Pacman": "MicroArcade/Pacman",
    "Umby&Glow": "MicroArcade/Umby&Glow",
}


class WebEmulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.manifest = json.loads((ROOT / "games-manifest.json").read_text(encoding="utf-8"))

    def test_picker_has_one_card_per_game(self):
        # The picker builds cards dynamically from the manifest; each game name
        # must appear in the genre map and the boot code must mount it at /games/.
        for game in GAMES:
            self.assertIn('"%s"' % game, self.html)
            self.assertIn("/games/", self.html)
        self.assertIn("card.dataset.game", self.html)

    def test_manifest_lists_only_existing_game_files(self):
        self.assertEqual(set(self.manifest), set(GAMES))
        for game, entry in self.manifest.items():
            with self.subTest(game=game):
                self.assertEqual(entry["dir"], GAMES[game])
                self.assertIsInstance(entry["files"], list)
                self.assertGreater(len(entry["files"]), 1)
                for rel in entry["files"]:
                    self.assertTrue((ROOT / entry["dir"] / rel).is_file(), rel)
                self.assertIn("main.py", entry["files"])

    def test_page_uses_local_pinned_runtime_and_relative_urls(self):
        # The page resolves assets relative to import.meta.url so it works from
        # any subpath, and loads the vendored runtime + manifest by relative path.
        self.assertIn("vendor/micropython.mjs", self.html)
        self.assertIn("games-manifest.json", self.html)
        self.assertIn("import.meta.url", self.html)
        # Must not hardcode an absolute root path that breaks subpath deployment.
        self.assertNotIn("fetch('/games-manifest.json'", self.html)

    def test_vendor_files_present_and_pinned(self):
        for rel, sha in EXPECTED_SHA.items():
            with self.subTest(rel=rel):
                self.assertTrue((ROOT / rel).is_file(), rel)
                digest = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
                self.assertEqual(digest, sha)

    def test_each_game_main_exposes_emulator_hooks(self):
        for game, rel in GAMES.items():
            with self.subTest(game=game):
                src = (ROOT / rel / "main.py").read_text(encoding="utf-8")
                self.assertIn("def emu_setup(", src)
                self.assertIn("def emu_tick(", src)
                self.assertIn('if __name__ == "__main__":', src)
                # On-device loop must still be present.
                self.assertIn("def run(", src)

    def test_display_callback_reads_u8_view_not_arraybuffer(self):
        # drawRgb565 indexes its heap argument numerically. Passing the raw
        # ArrayBuffer (HEAPU8.buffer) yields undefined per byte in a browser,
        # rendering a black screen even though the game boots. It must pass the
        # Uint8Array view (HEAPU8) so pixel reads return real values.
        self.assertIn("drawRgb565(mp._module.HEAPU8, ptr)", self.html)
        # The buggy form that produced a black screen must not be present.
        self.assertNotIn("drawRgb565(mp._module.HEAPU8.buffer, ptr)", self.html)

    def test_drawrgb565_unpacks_little_endian_rgb(self):
        # RGB565 is stored little-endian: the 16-bit pixel is formed as
        # low | (high << 8), with R in bits 11-15, G in bits 5-10, B in bits
        # 0-4. Reading channels from the wrong byte swaps red/blue and garbles
        # green. The page must combine the two bytes before unpacking.
        self.assertIn("const px = heap[p] | (heap[p + 1] << 8);", self.html)
        self.assertIn("const r5 = (px >> 11) & 0x1f;", self.html)
        self.assertIn("const g6 = (px >> 5) & 0x3f;", self.html)
        self.assertIn("const b5 = px & 0x1f;", self.html)


if __name__ == "__main__":
    unittest.main()
