"""Generate Micro Moto Thumby Color assets: 38x38 RGB565 icon.bmp + sfx/*.wav."""
import math
import os
import struct
import wave


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xFF) >> 3)


def lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def write_rgb565_bmp(path, width, height, pixels_top_to_bottom):
    """16-bit RGB565 BMP, BITMAPV2INFOHEADER (52 bytes) + BI_BITFIELDS."""
    row_unpadded = width * 2
    row_padded = (row_unpadded + 3) & ~3
    pad_bytes = b"\x00" * (row_padded - row_unpadded)
    image_size = row_padded * height
    off_bits = 14 + 52
    file_size = off_bits + image_size
    bfh = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, off_bits)
    bmih = struct.pack(
        "<IiiHHIIiiIIIII",
        52, width, height, 1, 16, 3, image_size, 2835, 2835, 0, 0,
        0xF800, 0x07E0, 0x001F,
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
    w = h = 38
    img = [[0] * w for _ in range(h)]

    # Dusk sky gradient background.
    for y in range(h):
        t = y / (h - 1)
        c = rgb565(lerp(40, 236, t * t), lerp(24, 110, t), lerp(78, 70, t))
        for x in range(w):
            img[y][x] = c

    # Blocky sun.
    sun = rgb565(255, 214, 92)
    for y in range(6, 16):
        for x in range(24, 34):
            if (x - 29) ** 2 + (y - 11) ** 2 <= 22:
                img[y][x] = sun

    # Ground strip with grass cap.
    dirt = rgb565(122, 74, 48)
    grass = rgb565(96, 190, 92)
    for y in range(30, h):
        for x in range(w):
            img[y][x] = dirt if ((x >> 1) + (y >> 2)) & 1 else rgb565(94, 56, 38)
    for x in range(w):
        img[30][x] = grass
        img[31][x] = grass

    # Two chunky wheels.
    ink = rgb565(18, 14, 30)
    steel = rgb565(196, 200, 210)
    for cx in (11, 27):
        cy = 27
        for y in range(cy - 5, cy + 6):
            for x in range(cx - 5, cx + 6):
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                if d2 <= 24:
                    img[y][x] = ink
                if d2 <= 6:
                    img[y][x] = steel
        img[cy][cx] = rgb565(255, 255, 255)

    # Orange frame + rider.
    orange = rgb565(255, 140, 50)
    blue = rgb565(60, 110, 220)
    skin = rgb565(255, 214, 170)
    red = rgb565(240, 70, 60)

    def line(x0, y0, x1, y1, col):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(steps + 1):
            t = i / steps
            img[int(y0 + (y1 - y0) * t)][int(x0 + (x1 - x0) * t)] = col

    line(11, 27, 19, 21, orange)
    line(19, 21, 27, 27, orange)
    line(19, 21, 24, 27, orange)
    # rider
    line(18, 21, 20, 14, blue)
    line(20, 14, 24, 18, blue)
    for y in range(10, 15):
        for x in range(19, 24):
            if (x - 21) ** 2 + (y - 12) ** 2 <= 8:
                img[y][x] = skin
    for x in range(18, 25):
        img[9][x] = red
        img[10][x] = red
    img[13][22] = ink  # visor

    # Frame border.
    border = rgb565(255, 210, 70)
    for x in range(w):
        img[0][x] = border
        img[h - 1][x] = border
    for y in range(h):
        img[y][0] = border
        img[y][w - 1] = border

    write_rgb565_bmp(path, w, h, img)


def write_wav_u8(path, samples, sample_rate=22050):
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


def synth_tone(freq_start, freq_end, duration_s, wave_type="square",
               amp=0.6, sr=22050):
    n = int(duration_s * sr)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        freq = freq_start + (freq_end - freq_start) * t
        phase += 2.0 * math.pi * freq / sr
        if wave_type == "square":
            val = 1.0 if math.sin(phase) >= 0.0 else -1.0
        elif wave_type == "tri":
            val = (2.0 / math.pi) * math.asin(math.sin(phase))
        else:
            val = math.sin(phase)
        if t < 0.06:
            env = t / 0.06
        else:
            env = (1.0 - t) ** 1.3
        out.append(val * amp * env)
    return out


def synth_arpeggio(notes, note_dur_s, wave_type="square", amp=0.5, sr=22050):
    out = []
    for f in notes:
        out.extend(synth_tone(f, f, note_dur_s, wave_type=wave_type,
                              amp=amp, sr=sr))
    return out


def synth_noise(duration_s, amp=0.5, sr=22050, seed=12345):
    n = int(duration_s * sr)
    out = []
    state = seed
    for i in range(n):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        val = ((state >> 16) & 0xFFFF) / 32768.0 - 1.0
        t = i / max(1, n - 1)
        env = (1.0 - t) ** 1.6
        out.append(val * amp * env)
    return out


def generate_sfx(sfx_dir):
    write_wav_u8(os.path.join(sfx_dir, "menu_move.wav"),
                 synth_tone(780, 920, 0.025, "tri", 0.35))
    write_wav_u8(os.path.join(sfx_dir, "menu_ok.wav"),
                 synth_arpeggio([659.25, 987.77], 0.05, "square", 0.48))
    write_wav_u8(os.path.join(sfx_dir, "deny.wav"),
                 synth_tone(220, 160, 0.09, "square", 0.4))
    write_wav_u8(os.path.join(sfx_dir, "launch.wav"),
                 synth_tone(180, 720, 0.16, "square", 0.5))
    write_wav_u8(os.path.join(sfx_dir, "land.wav"),
                 synth_tone(300, 140, 0.05, "tri", 0.4))
    write_wav_u8(os.path.join(sfx_dir, "flip.wav"),
                 synth_arpeggio([523.25, 659.25, 783.99], 0.05, "square", 0.5))
    write_wav_u8(os.path.join(sfx_dir, "crash.wav"),
                 synth_noise(0.3, 0.55))
    write_wav_u8(os.path.join(sfx_dir, "finish.wav"),
                 synth_arpeggio([523.25, 659.25, 783.99, 1046.50, 783.99,
                                 1046.50], 0.085, "square", 0.55))


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    game = os.path.join(root, "MicroArcade", "Micro-Moto")
    generate_icon(os.path.join(game, "icon.bmp"))
    generate_sfx(os.path.join(game, "sfx"))
    print("Generated icon.bmp and sfx/*.wav in", game)
