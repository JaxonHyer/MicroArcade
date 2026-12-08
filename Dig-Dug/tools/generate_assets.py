#!/usr/bin/env python3
"""Generate Thumby Color 38x38 RGB565 icon.bmp and 8-bit 22050Hz PCM WAV SFX for Dig-Dug."""

import math
import os
import random
import struct
import wave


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
    w, h = 38, 38
    sky = rgb565(0, 68, 215)
    dirt1 = rgb565(240, 196, 40)
    dirt2 = rgb565(232, 132, 28)
    dirt3 = rgb565(190, 78, 20)
    dirt4 = rgb565(138, 36, 16)
    speck1 = rgb565(255, 230, 110)
    speck2 = rgb565(160, 52, 12)
    black = rgb565(0, 0, 0)
    white = rgb565(255, 255, 255)
    blue = rgb565(28, 124, 255)
    red = rgb565(245, 36, 28)
    yellow = rgb565(255, 224, 32)
    green = rgb565(40, 210, 60)
    border_out = rgb565(255, 196, 36)
    border_in = rgb565(132, 54, 14)

    img = [[black for _ in range(w)] for _ in range(h)]

    # Sky + 4 classic Namco dirt strata
    for y in range(h):
        for x in range(w):
            if y < 9:
                c = sky
            elif y < 16:
                c = dirt1
            elif y < 23:
                c = dirt2
            elif y < 30:
                c = dirt3
            else:
                c = dirt4
            if y >= 9 and ((x * 7 + y * 13) % 19 == 0):
                c = speck1 if y < 23 else speck2
            img[y][x] = c

    # Tiny stage flower on top-right sky
    for fx, fy, fc in [
        (31, 7, green), (31, 8, green), (30, 7, green), (32, 7, green),
        (31, 5, yellow), (30, 5, white), (32, 5, white), (31, 4, red), (31, 6, red),
    ]:
        img[fy][fx] = fc

    # Vertical shaft + wide center tunnel where Dig Dug pumps Pooka
    for y in range(9, 25):
        for x in range(8, 14):
            img[y][x] = black
    for y in range(15, 28):
        for x in range(5, 34):
            if (x in (5, 33)) and (y in (15, 27)):
                continue
            img[y][x] = black

    # Dig Dug sprite (left side, x=6..15, y=16..26) in white suit + blue helmet stripe & suit
    dd_art = [
        "..WWWWWW..",
        ".WWBBBBWW.",
        ".WWWWWWWW.",
        "..WWSSWW..",
        "..BBBBBB..",
        ".WWBBBBWW.",
        ".WWBBBBWW.",
        "..BBBBBB..",
        "..WW..WW..",
        ".RR....RR.",
    ]
    skin = rgb565(255, 200, 150)
    pal_dd = {"W": white, "B": blue, "S": skin, "R": red}
    for ry, row in enumerate(dd_art):
        for rx, ch in enumerate(row):
            if ch in pal_dd:
                img[17 + ry][6 + rx] = pal_dd[ch]

    # Harpoon hose + barbed tip (x=16..22, y=21..22)
    for x in range(15, 23):
        img[21][x] = red if (x % 2 == 0) else white
    img[20][21] = yellow
    img[22][21] = yellow
    img[21][22] = yellow

    # Inflated Pooka (right side, x=22..32, y=16..26) - round red balloon with yellow goggles!
    pooka_art = [
        "...RRRRR...",
        ".RRRRRRRRR.",
        ".RYYYYYYYR.",
        "RYWWKRYWWKR",
        "RYYYYYYYYYR",
        "RRRRRRRRRRR",
        "RRRRWRWRRRR",
        ".RRRRRRRRR.",
        "..RRRRRRR..",
        "..YY...YY..",
    ]
    pal_pk = {"R": red, "Y": yellow, "W": white, "K": black}
    for ry, row in enumerate(pooka_art):
        for rx, ch in enumerate(row):
            if ch in pal_pk:
                img[16 + ry][22 + rx] = pal_pk[ch]

    # Crisp 2px launcher frame
    for x in range(w):
        img[0][x] = border_out
        img[h - 1][x] = border_out
        if 1 <= x <= w - 2:
            img[1][x] = border_in
            img[h - 2][x] = border_in
    for y in range(h):
        img[y][0] = border_out
        img[y][w - 1] = border_out
        if 1 <= y <= h - 2:
            img[y][1] = border_in
            img[y][w - 2] = border_in

    write_rgb565_bmp(path, w, h, img)


def write_wav_u8(path, samples, sample_rate=22050):
    """Write standard 44-byte header 8-bit unsigned PCM mono WAV."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s))
        raw.append(int((v * 127.0) + 128.0) & 0xFF)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(raw))


def synth_pulse(freq_start, freq_end, duration_s, duty=0.5, amp=0.6, sr=22050, noise_mix=0.0, seed=7):
    rng = random.Random(seed)
    n = max(1, int(duration_s * sr))
    out = []
    phase = 0.0
    noise_val = 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        freq = freq_start + (freq_end - freq_start) * t
        phase = (phase + freq / sr) % 1.0
        val = 1.0 if phase < duty else -1.0
        if noise_mix > 0.0:
            if i % 6 == 0:
                noise_val = rng.uniform(-1.0, 1.0)
            val = val * (1.0 - noise_mix) + noise_val * noise_mix
        if t < 0.06:
            env = t / 0.06
        else:
            env = (1.0 - t) ** 1.15
        out.append(val * amp * env)
    return out


def synth_sequence(notes, duty=0.35, amp=0.55, sr=22050):
    """notes: list of (freq_hz, duration_s); freq_hz <= 0 means silence rest."""
    out = []
    for freq, dur in notes:
        if freq <= 0:
            out.extend([0.0] * max(1, int(dur * sr)))
        else:
            out.extend(synth_pulse(freq, freq, dur, duty=duty, amp=amp, sr=sr))
    return out


def generate_sfx(sfx_dir):
    # Step-synced walking melody staccato pulse notes (classic Namco WSG 25%/35% pulse)
    note_freqs = {
        "walk_c5": 523.25,
        "walk_d5": 587.33,
        "walk_ds5": 622.25,
        "walk_e5": 659.25,
        "walk_f5": 698.46,
        "walk_g5": 783.99,
        "walk_a5": 880.00,
        "walk_c6": 1046.50,
    }
    for name, freq in note_freqs.items():
        write_wav_u8(
            os.path.join(sfx_dir, name + ".wav"),
            synth_pulse(freq, freq * 0.995, 0.065, duty=0.32, amp=0.46),
        )

    # Harpoon shoot & air pump inflation stages
    write_wav_u8(
        os.path.join(sfx_dir, "harpoon.wav"),
        synth_pulse(920, 1680, 0.055, duty=0.25, amp=0.55)
        + synth_pulse(1350, 740, 0.030, duty=0.5, amp=0.40),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "pump1.wav"),
        synth_pulse(310, 520, 0.080, duty=0.4, amp=0.58, noise_mix=0.18),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "pump2.wav"),
        synth_pulse(450, 720, 0.080, duty=0.4, amp=0.60, noise_mix=0.18),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "pump3.wav"),
        synth_pulse(630, 980, 0.088, duty=0.35, amp=0.64, noise_mix=0.15),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "pop.wav"),
        synth_pulse(1320, 190, 0.17, duty=0.5, amp=0.72, noise_mix=0.42, seed=19),
    )

    # Rock wobble, fall & crush
    write_wav_u8(
        os.path.join(sfx_dir, "rock_wobble.wav"),
        synth_pulse(210, 135, 0.055, duty=0.5, amp=0.48, noise_mix=0.25),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "rock_crush.wav"),
        synth_pulse(260, 68, 0.21, duty=0.5, amp=0.72, noise_mix=0.55, seed=31),
    )

    # Fygar fire breath
    write_wav_u8(
        os.path.join(sfx_dir, "fire.wav"),
        synth_pulse(420, 210, 0.23, duty=0.35, amp=0.65, noise_mix=0.65, seed=42),
    )

    # Menu UI
    write_wav_u8(
        os.path.join(sfx_dir, "menu_move.wav"),
        synth_pulse(780, 960, 0.028, duty=0.35, amp=0.38),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "menu_ok.wav"),
        synth_sequence([(659.25, 0.048), (987.77, 0.065)], duty=0.35, amp=0.50),
    )

    # Jingles & arcade state transitions
    write_wav_u8(
        os.path.join(sfx_dir, "round_start.wav"),
        synth_sequence(
            [
                (523.25, 0.06), (659.25, 0.06), (783.99, 0.06),
                (659.25, 0.06), (783.99, 0.06), (1046.50, 0.13),
            ],
            duty=0.35,
            amp=0.55,
        ),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "round_clear.wav"),
        synth_sequence(
            [
                (523.25, 0.065), (659.25, 0.065), (783.99, 0.065), (1046.50, 0.09),
                (783.99, 0.055), (1046.50, 0.07), (1174.66, 0.07), (1318.51, 0.15),
            ],
            duty=0.35,
            amp=0.58,
        ),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "bonus.wav"),
        synth_sequence(
            [(587.33, 0.045), (783.99, 0.045), (987.77, 0.045), (1174.66, 0.09)],
            duty=0.35,
            amp=0.56,
        ),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "hurry.wav"),
        synth_sequence(
            [(783.99, 0.06), (1046.50, 0.06), (783.99, 0.06), (1174.66, 0.11)],
            duty=0.28,
            amp=0.62,
        ),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "death.wav"),
        synth_sequence(
            [
                (659.25, 0.07), (587.33, 0.07), (523.25, 0.07),
                (440.00, 0.07), (349.23, 0.08), (261.63, 0.14),
            ],
            duty=0.45,
            amp=0.60,
        ),
    )
    write_wav_u8(
        os.path.join(sfx_dir, "extra_life.wav"),
        synth_sequence(
            [(659.25, 0.06), (783.99, 0.06), (1318.51, 0.06), (1046.50, 0.06), (1174.66, 0.06), (1567.98, 0.12)],
            duty=0.35,
            amp=0.58,
        ),
    )


if __name__ == "__main__":
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    game_dir = os.path.join(repo_root, "MicroArcade", "Dig-Dug")
    generate_icon(os.path.join(game_dir, "icon.bmp"))
    generate_sfx(os.path.join(game_dir, "sfx"))
    print("Generated MicroArcade/Dig-Dug/icon.bmp and MicroArcade/Dig-Dug/sfx/*.wav successfully.")
