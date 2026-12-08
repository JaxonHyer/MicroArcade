#!/usr/bin/env python3
"""Generate Thumby Color 38x38 RGB565 icon.bmp and 8-bit 22050Hz PCM WAV SFX for PAC-MAN.

Zero third-party dependencies (Python 3 standard library only).
Run from repo root:
    python3 Pacman/tools/generate_assets.py
"""

import math
import os
import struct
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "MicroArcade", "Pacman")
ICON_PATH = os.path.join(GAME_DIR, "icon.bmp")
SFX_DIR = os.path.join(GAME_DIR, "sfx")

SAMPLE_RATE = 22050


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xFF) >> 3)


def write_rgb565_bmp(path, width, height, pixels_top_to_bottom):
    """Write a 16-bit RGB565 BMP with BITMAPV2INFOHEADER (52 bytes) + BI_BITFIELDS."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row_unpadded = width * 2
    row_padded = (row_unpadded + 3) & ~3
    pad_bytes = b"\x00" * (row_padded - row_unpadded)
    image_size = row_padded * height
    header_size = 14
    info_size = 52
    off_bits = header_size + info_size
    file_size = off_bits + image_size

    bfh = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, off_bits)
    bmih = struct.pack(
        "<IiiHHIIiiIIIII",
        info_size,
        width,
        height,
        1,
        16,
        3,  # BI_BITFIELDS
        image_size,
        2835,
        2835,
        0,
        0,
        0xF800,
        0x07E0,
        0x001F,
    )

    with open(path, "wb") as f:
        f.write(bfh)
        f.write(bmih)
        for y in range(height - 1, -1, -1):
            row = pixels_top_to_bottom[y]
            for px in row:
                f.write(struct.pack("<H", px))
            if pad_bytes:
                f.write(pad_bytes)


def generate_icon(path):
    """Draw a vibrant 38x38 classic arcade PAC-MAN launcher icon."""
    w, h = 38, 38
    bg = rgb565(0, 0, 12)
    wall = rgb565(33, 33, 255)
    wall_hi = rgb565(88, 128, 255)
    wall_in = rgb565(12, 16, 92)
    gold = rgb565(255, 224, 0)
    yellow_hi = rgb565(255, 248, 120)
    amber = rgb565(240, 168, 0)
    peach = rgb565(255, 192, 156)
    red = rgb565(255, 24, 24)
    red_hi = rgb565(255, 104, 96)
    white = rgb565(255, 255, 255)
    pupil = rgb565(24, 48, 255)
    cherry = rgb565(240, 20, 40)
    stem = rgb565(80, 220, 72)

    img = [[bg for _ in range(w)] for _ in range(h)]

    # Double-line classic blue arcade frame with rounded corners
    for y in range(h):
        for x in range(w):
            dx = min(x, w - 1 - x)
            dy = min(y, h - 1 - y)
            if (dx == 0 and dy <= 1) or (dy == 0 and dx <= 1):
                continue
            if dx == 0 or dy == 0 or (dx == 1 and dy == 1):
                img[y][x] = wall_hi
            elif dx == 1 or dy == 1:
                img[y][x] = wall_in
            elif dx == 2 or dy == 2:
                img[y][x] = wall

    # Top & bottom neon corridor rails
    for x in range(5, w - 5):
        img[8][x] = wall
        img[9][x] = wall_in
        img[10][x] = wall
        img[27][x] = wall
        img[28][x] = wall_in
        img[29][x] = wall
    img[9][5] = wall
    img[9][w - 6] = wall
    img[28][5] = wall
    img[28][w - 6] = wall

    # Tiny cherry badge in bottom center below rail
    cherry_pixels = [
        (19, 31, stem), (18, 32, stem), (20, 32, stem),
        (17, 33, cherry), (18, 33, cherry), (17, 34, cherry), (18, 34, cherry),
        (20, 33, cherry), (21, 33, cherry), (20, 34, cherry), (21, 34, cherry),
        (17, 33, white), (20, 33, white),
    ]
    for cx, cy, col in cherry_pixels:
        img[cy][cx] = col

    # Mini yellow marquee dots along top strip
    for dx in (9, 14, 19, 24, 29):
        img[5][dx] = peach
        img[5][dx - 1] = peach

    # Iconic Pac-Man chomping right (center 13.0, 18.5, radius 6.4)
    pcx, pcy = 12.5, 18.5
    pr = 6.3
    for y in range(11, 27):
        for x in range(5, 21):
            dx = x - pcx
            dy = y - pcy
            dist = math.sqrt(dx * dx + dy * dy)
            if dist <= pr:
                ang = abs(math.atan2(dy, dx))
                if dx > -0.5 and ang < 0.62:
                    continue
                if dy < -2.2 and dist < pr - 1.0:
                    img[y][x] = yellow_hi
                elif dist > pr - 1.1 and dy > 0.5:
                    img[y][x] = amber
                else:
                    img[y][x] = gold

    # Two juicy peach dots ahead of Pac-Man's mouth
    for dot_x in (18, 22):
        img[18][dot_x] = peach
        img[19][dot_x] = peach
        img[18][dot_x + 1] = peach
        img[19][dot_x + 1] = peach

    # Classic Blinky (red ghost) on the right looking left at Pac-Man!
    blinky_art = [
        "...RRRR...",
        ".RRRRRRRR.",
        ".RhhRRRRR.",
        "RRWWWRWWWR",
        "RPWWWRPWWW",
        "RPWWWRPWWW",
        "RRWWWRWWWR",
        "RRRRRRRRRR",
        "RRRRRRRRRR",
        "RRRRRRRRRR",
        "RR.RRRR.RR",
        "R...RR...R",
    ]
    gmap = {"R": red, "h": red_hi, "W": white, "P": pupil}
    gx0, gy0 = 24, 13
    for ry, row in enumerate(blinky_art):
        for rx, ch in enumerate(row):
            col = gmap.get(ch)
            if col is not None and 0 <= gx0 + rx < w and 0 <= gy0 + ry < h:
                img[gy0 + ry][gx0 + rx] = col

    write_rgb565_bmp(path, w, h, img)


def write_wav_u8(path, samples, sample_rate=SAMPLE_RATE):
    """Write standard 44-byte header 8-bit unsigned PCM mono WAV."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = bytearray(len(samples))
    for i, s in enumerate(samples):
        if s > 1.0:
            s = 1.0
        elif s < -1.0:
            s = -1.0
        raw[i] = int(s * 127.0 + 128.0) & 0xFF
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(raw))


def wsg_wave(phase, shape="wsg"):
    """Namco WSG-inspired crisp 4-bit-ish harmonic waveforms."""
    p = phase % 1.0
    if shape == "tri":
        return 4.0 * abs(p - 0.5) - 1.0
    if shape == "pulse25":
        return 1.0 if p < 0.25 else -1.0
    if shape == "pulse40":
        return 1.0 if p < 0.40 else -1.0
    if shape == "square":
        return 1.0 if p < 0.50 else -1.0
    if shape == "saw":
        return 2.0 * p - 1.0
    # Warm Namco WSG-like organ/sine+harmonic blend quantized slightly
    v = (
        0.62 * math.sin(2.0 * math.pi * p)
        + 0.26 * math.sin(4.0 * math.pi * p)
        + 0.12 * math.sin(6.0 * math.pi * p)
    )
    return round(v * 7.0) / 7.0


def synth_sweep(f0, f1, dur, shape="wsg", amp=0.58, sr=SAMPLE_RATE, exp=False, attack=0.05, decay=1.0):
    n = max(1, int(dur * sr))
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        if exp and f0 > 0 and f1 > 0:
            freq = f0 * ((f1 / f0) ** t)
        else:
            freq = f0 + (f1 - f0) * t
        phase += freq / sr
        env = (t / attack) if (attack > 0 and t < attack) else ((1.0 - t) / max(1e-6, 1.0 - attack)) ** decay
        out[i] = wsg_wave(phase, shape) * amp * env
    return out


def synth_siren(f_lo, f_hi, dur, shape="tri", amp=0.34, sr=SAMPLE_RATE):
    """Smooth up-down cycle siren suitable for timer-retriggered continuous loop."""
    n = max(1, int(dur * sr))
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / float(n)
        lfo = 0.5 - 0.5 * math.cos(2.0 * math.pi * t)
        freq = f_lo + (f_hi - f_lo) * lfo
        phase += freq / sr
        fade = 1.0
        edge = min(80, n // 10)
        if i < edge:
            fade = i / float(edge)
        elif i >= n - edge:
            fade = (n - 1 - i) / float(edge)
        out[i] = wsg_wave(phase, shape) * amp * fade
    return out


def mix_tracks(track_a, track_b):
    n = max(len(track_a), len(track_b))
    out = [0.0] * n
    for i in range(n):
        a = track_a[i] if i < len(track_a) else 0.0
        b = track_b[i] if i < len(track_b) else 0.0
        out[i] = max(-0.98, min(0.98, a + b))
    return out


def synth_notes(notes, shape="wsg", amp=0.45, sr=SAMPLE_RATE, gate=0.88):
    out = []
    for freq, dur in notes:
        n = max(1, int(dur * sr))
        if freq <= 0:
            out.extend([0.0] * n)
            continue
        play_n = max(1, int(n * gate))
        phase = 0.0
        for i in range(n):
            if i >= play_n:
                out.append(0.0)
                continue
            t = i / float(play_n)
            env = min(1.0, t / 0.04) * ((1.0 - t * 0.45) ** 0.8)
            phase += freq / sr
            out.append(wsg_wave(phase, shape) * amp * env)
    return out


def generate_sfx(sfx_dir):
    # Alternating classic two-tone "waka-waka" dot chomp!
    waka1 = synth_sweep(190.0, 440.0, 0.068, shape="wsg", amp=0.52, exp=True, attack=0.08, decay=0.7)
    waka2 = synth_sweep(460.0, 210.0, 0.068, shape="wsg", amp=0.52, exp=True, attack=0.08, decay=0.7)
    write_wav_u8(os.path.join(sfx_dir, "waka1.wav"), waka1)
    write_wav_u8(os.path.join(sfx_dir, "waka2.wav"), waka2)

    # Power pellet energizer gulp
    pellet = mix_tracks(
        synth_sweep(260.0, 780.0, 0.14, shape="pulse40", amp=0.42, exp=True, attack=0.04, decay=0.9),
        synth_sweep(520.0, 240.0, 0.14, shape="tri", amp=0.30, exp=True, attack=0.04, decay=0.9),
    )
    write_wav_u8(os.path.join(sfx_dir, "pellet.wav"), pellet)

    # Four escalating ambient maze sirens (more urgent as dots drop!)
    write_wav_u8(os.path.join(sfx_dir, "siren1.wav"), synth_siren(300.0, 445.0, 0.48, shape="tri", amp=0.25))
    write_wav_u8(os.path.join(sfx_dir, "siren2.wav"), synth_siren(355.0, 520.0, 0.39, shape="tri", amp=0.27))
    write_wav_u8(os.path.join(sfx_dir, "siren3.wav"), synth_siren(420.0, 615.0, 0.31, shape="wsg", amp=0.28))
    write_wav_u8(os.path.join(sfx_dir, "siren4.wav"), synth_siren(490.0, 730.0, 0.24, shape="wsg", amp=0.30))

    # Frightened blue ghost rising warble
    fright = []
    for _ in range(2):
        fright.extend(synth_sweep(210.0, 640.0, 0.11, shape="tri", amp=0.34, exp=True, attack=0.10, decay=0.35))
    write_wav_u8(os.path.join(sfx_dir, "fright.wav"), fright)

    # Eaten ghost eyes rapid retreating buzz
    eyes = []
    for _ in range(2):
        eyes.extend(synth_sweep(980.0, 460.0, 0.085, shape="wsg", amp=0.30, exp=True, attack=0.05, decay=0.45))
    write_wav_u8(os.path.join(sfx_dir, "eyes.wav"), eyes)

    # Eat ghost iconic rapid upward sweep
    eat_ghost = synth_sweep(180.0, 1480.0, 0.38, shape="wsg", amp=0.62, exp=True, attack=0.03, decay=0.65)
    write_wav_u8(os.path.join(sfx_dir, "eat_ghost.wav"), eat_ghost)

    # Eat bonus fruit classic bouncy double chirp
    fruit = (
        synth_sweep(660.0, 390.0, 0.075, shape="wsg", amp=0.52, exp=True, attack=0.05, decay=0.5)
        + synth_sweep(440.0, 1180.0, 0.16, shape="wsg", amp=0.56, exp=True, attack=0.05, decay=0.9)
    )
    write_wav_u8(os.path.join(sfx_dir, "fruit.wav"), fruit)

    # Classic PAC-MAN startup fanfare in B major (~3.6 s)
    B4, CS5, D5, DS5, E5, F5, FS5, G5, GS5, A5, AS5, B5 = (
        493.88, 554.37, 587.33, 622.25, 659.25, 698.46, 739.99, 783.99, 830.61, 880.0, 932.33, 987.77
    )
    C5, C6 = 523.25, 1046.50
    B2, C3, FS3, G3, GS3, A3, AS3, B3 = (
        123.47, 130.81, 185.00, 196.00, 207.65, 220.00, 233.08, 246.94
    )
    s16 = 0.112  # ~134 BPM classic arcade tempo
    lead = [
        # Bar 1 (B)
        (B4, s16), (B5, s16), (FS5, s16), (DS5, s16),
        (B5, s16 * 0.5), (FS5, s16 * 1.5), (DS5, s16 * 2),
        # Bar 2 (C)
        (C5, s16), (C6, s16), (G5, s16), (E5, s16),
        (C6, s16 * 0.5), (G5, s16 * 1.5), (E5, s16 * 2),
        # Bar 3 (B)
        (B4, s16), (B5, s16), (FS5, s16), (DS5, s16),
        (B5, s16 * 0.5), (FS5, s16 * 1.5), (DS5, s16 * 2),
        # Bar 4 (climb to B5!)
        (DS5, s16 * 0.5), (E5, s16 * 0.5), (F5, s16),
        (F5, s16 * 0.5), (FS5, s16 * 0.5), (G5, s16),
        (G5, s16 * 0.5), (GS5, s16 * 0.5), (A5, s16),
        (B5, s16 * 2.0),
    ]
    bass = [
        (B2, s16 * 3), (FS3, s16), (B2, s16 * 3), (FS3, s16),
        (C3, s16 * 3), (G3, s16), (C3, s16 * 3), (G3, s16),
        (B2, s16 * 3), (FS3, s16), (B2, s16 * 3), (FS3, s16),
        (FS3, s16 * 2), (GS3, s16 * 2), (AS3, s16 * 2), (B3, s16 * 2),
    ]
    intro = mix_tracks(
        synth_notes(lead, shape="wsg", amp=0.46, gate=0.86),
        synth_notes(bass, shape="tri", amp=0.34, gate=0.80),
    )
    write_wav_u8(os.path.join(sfx_dir, "intro.wav"), intro)

    # Iconic descending Pac-Man death whistle + double pop!
    death = []
    start_freqs = [640.0, 565.0, 495.0, 430.0, 370.0, 315.0]
    for f in start_freqs:
        death.extend(synth_sweep(f, f * 1.18, 0.068, shape="wsg", amp=0.52, attack=0.08, decay=0.3))
        death.extend(synth_sweep(f * 1.18, f * 0.72, 0.085, shape="wsg", amp=0.52, attack=0.04, decay=0.5))
    death.extend([0.0] * int(0.05 * SAMPLE_RATE))
    death.extend(synth_sweep(190.0, 420.0, 0.085, shape="pulse40", amp=0.54, exp=True, attack=0.05, decay=0.9))
    death.extend([0.0] * int(0.03 * SAMPLE_RATE))
    death.extend(synth_sweep(180.0, 460.0, 0.11, shape="pulse40", amp=0.56, exp=True, attack=0.05, decay=1.1))
    write_wav_u8(os.path.join(sfx_dir, "death.wav"), death)

    # Extra life 1UP iconic rapid celebratory chime!
    up_notes = [(E5, 0.06), (G5, 0.06), (E5, 0.06), (C6, 0.06), (G5, 0.06), (C6, 0.14)] * 2
    write_wav_u8(os.path.join(sfx_dir, "extra_life.wav"), synth_notes(up_notes, shape="pulse25", amp=0.48, gate=0.82))

    # Stage clear chime
    clear_notes = [
        (523.25, 0.09), (659.25, 0.09), (783.99, 0.09),
        (1046.50, 0.14), (783.99, 0.09), (1046.50, 0.24),
    ]
    write_wav_u8(os.path.join(sfx_dir, "clear.wav"), synth_notes(clear_notes, shape="wsg", amp=0.50, gate=0.88))

    # Bouncy arcade coffee-break intermission tune (~1.9 s)
    t = 0.095
    inter_lead = [
        (698.46, t), (698.46, t), (698.46, t), (587.33, t * 0.5), (523.25, t * 0.5), (698.46, t),
        (783.99, t), (880.00, t * 1.5), (0, t * 0.5),
        (698.46, t), (698.46, t), (698.46, t), (587.33, t * 0.5), (523.25, t * 0.5), (698.46, t),
        (659.25, t), (523.25, t * 1.5), (0, t * 0.5),
    ]
    inter_bass = [
        (174.61, t * 2), (261.63, t * 2), (220.00, t * 2), (261.63, t * 2),
        (174.61, t * 2), (261.63, t * 2), (196.00, t * 2), (261.63, t * 2),
    ]
    inter = mix_tracks(
        synth_notes(inter_lead, shape="pulse40", amp=0.38, gate=0.80),
        synth_notes(inter_bass, shape="tri", amp=0.30, gate=0.75),
    )
    write_wav_u8(os.path.join(sfx_dir, "intermission.wav"), inter)

    # Crisp menu ticks
    write_wav_u8(os.path.join(sfx_dir, "menu_move.wav"), synth_sweep(580.0, 740.0, 0.032, shape="pulse25", amp=0.40))
    menu_ok = synth_notes([(587.33, 0.055), (880.0, 0.095)], shape="wsg", amp=0.46, gate=0.85)
    write_wav_u8(os.path.join(sfx_dir, "menu_ok.wav"), menu_ok)


def main():
    generate_icon(ICON_PATH)
    generate_sfx(SFX_DIR)
    total_wav = 0
    wav_count = 0
    for fn in sorted(os.listdir(SFX_DIR)):
        if fn.endswith(".wav"):
            wav_count += 1
            total_wav += os.path.getsize(os.path.join(SFX_DIR, fn))
    print("Generated %s (%d bytes)" % (ICON_PATH, os.path.getsize(ICON_PATH)))
    print("Generated %d WAV files in %s (%d bytes total, %.1f KB)" % (wav_count, SFX_DIR, total_wav, total_wav / 1024.0))


if __name__ == "__main__":
    main()
