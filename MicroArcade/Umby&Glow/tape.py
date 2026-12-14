from umby_compat import const, ptr8, ptr32, uint
from array import array
import framebuf
from utils import ihash
from display import (get_fb, OFF_X, OFF_Y, SCALE_W, SCALE_H, _SX, _SY,
    SKY, BACK_TERR, MID_TERR, FORE_TERR, SPRITE_BACK, SPRITE_MID,
    SPRITE_FORE, HUD)

# Source->output pixel index maps for nearest-neighbour scaling of the
# 72x40 game world to the 128x71 display buffer (keeps the Thumby's native
# 72:40 aspect ratio, filling the full screen width).
_OX = [[] for _ in range(72)]
_OY = [[] for _ in range(40)]
for _ox in range(SCALE_W):
    _OX[_SX[_ox]].append(_ox)
for _oy in range(SCALE_H):
    _OY[_SY[_oy]].append(_oy)

# Font by Auri (@Auri#8401)
_font = (
    bytearray([0,0,0]) # Space needs to be at the start.
    + # Alphabet # BITMAP: width: 78, height: 8
    bytearray([240,72,248,240,168,88,240,136,152,248,136,112,240,168,136,248,40,8,112,136,200,248,64,248,136,248,136,64,136,248,248,96,152,120,136,128,248,56,248,248,8,240,240,136,248,240,72,56,112,200,248,240,72,184,176,168,200,8,248,8,120,128,248,248,192,56,248,224,248,216,96,216,152,160,120,200,168,152])
    + # Numbers # BITMAP: width: 30, height: 8
    bytearray([120,136,240,144,248,192,208,136,176,136,168,88,32,48,248,88,136,104,112,168,200,8,200,56,88,168,208,56,40,240])
    + # Symbols # BITMAP: width: 57, height: 8
    bytearray([184,0,184,16,136,48,216,216,0,152,216,0,0,24,0,24,0,24,128,96,24,136,80,32,32,80,136,240,136,0,0,136,120,112,136,0,0,136,112,192,192,0,128,192,0,32,112,32,80,32,80,32,32,32])
    )
_font_index = " ABCDEFGHIJKLMNOPQRSTUVWXYZ"+"0123456789"+"!?:;'\"/><[]().,+*-"

def _gen_bang(blast_x, blast_y, blast_size, invert):
    def p(x: int, oY: int) -> int:
        s = int(blast_size)
        f = int(invert)
        _by = int(blast_y)
        tx = x-int(blast_x)
        v = 0
        for y in range(oY, oY+32):
            ty = y-_by
            a = 0 if tx*tx+ty*ty < s*s else 1
            v |= (
                a if f == 0 else (0 if a else 1)
            ) << (y-oY)
        return v
    return p

class Tape:
    def __init__(self):
        self._tape = array('l', (0 for i in range(72*3*2*5+72*2*2)))
        # Camera scroll positions (plain indexable lists; the original used
        # memoryview slices of a scroll array). x = [cam_x, y_offset].
        self.bx = [0]    # back-layer tape position
        self.midx = [0]  # mid-layer tape position
        self.x = [0, 0]  # [fore/camera tape position, vertical offset]
        # Alphabet for writing text - 3x5 text size (4x6 with spacing)
        # Custom emojis: @ = Umby and ^ = Glow
        self._abc = _font + bytearray([128,240,48,0,248,192])
        self._abc_i = dict((v, i) for i, v in enumerate(_font_index+"@^"))
        # The patterns to feed into each tape section
        self.feed = [None, None, None, None, None]
        self.cam_shake = 0
        self._stage = array('l', (0 for i in range(72*2*3+132*2)))
        self.spawner = (bytearray([]), bytearray([]))
        def _pass(*arg):
            pass
        self.mons_clear = _pass
        self.mons_add = _pass
        # How far along the tape spawning has completed
        self._x = array('l', [0])
        self.player = None # Player at this device
        self.players = [] # Player register for interactions
        self.clear_overlay()
        self.clear_stage()
        # Packed RGB565 render buffer (format 1) at the scaled display size
        # (128x71) - the 72x40 game world is nearest-neighbour scaled to fill
        # the screen width while keeping the Thumby's native aspect ratio.
        self._fb_buf = bytearray(SCALE_W * SCALE_H * 2)
        self._fb_fbuf = framebuf.FrameBuffer(self._fb_buf, SCALE_W, SCALE_H, 1)

    def reset(self, p: int):
        self.mons_clear()
        # Scroll each layer
        self.bx[0] = p//4
        self.midx[0] = p//2
        self.x[0] = p
        # Reset the tape buffers for all layers and fill with the current feed.
        scroll = [self.bx[0], self.midx[0], 0, self.x[0]]
        for i in range(3):
            layer = 3 if i == 2 else i
            tapePos = scroll[layer]
            for x in range(tapePos-72, tapePos+144):
                self.redraw_tape(i, x, self.feed[layer], self.feed[layer+1])

    def check(self, x: int, y: int, b: int) -> bool:
        if x < -30 or x >= 102:
            return False # Out of buffer range is always False
        stage = ptr32(self._stage)
        p = (x+30)%132*2+432
        h = y - 8 # y position is from bottom of text
        img1 = b >> 0-h if h < 0 else b << h
        img2 = b >> 32-h if h-32 < 0 else b << h-32
        return bool((stage[p] & img1) | stage[p+1] & img2)

    def draw(self, layer: int, x: int, y: int, img: ptr8, w: int, f: int):
        o = x-f*w
        p = (layer+2)*144 + (60 if layer == 1 else 0)
        r1 = -30 if layer == 1 else 0
        r2 = 101 if layer == 1 else 71
        draw = ptr32(self._stage)
        n = len(img) # art array bound (frames * w bytes)
        for i in range(x if x >= r1 else r1, x+w if x+w <= r2 else r2):
            ii = i-o
            # Guard against out-of-bounds image index (monsters drawn
            # far offscreen behind the camera) - out-of-bounds = no pixel.
            b = uint(img[ii]) if 0 <= ii < n else 0
            draw[p+i*2] |= (b << y) if y >= 0 else (b >> 0-y)
            draw[p+i*2+1] |= (b << y-32) if y >= 32 else (b >> 32-y)

    def mask(self, layer: int, x: int, y: int, img: ptr8, w: int, f: int):
        o = x-f*w
        p = layer*144
        draw = ptr32(self._stage)
        n = len(img) # art array bound (frames * w bytes)
        for i in range(x if x >= 0 else 0, x+w if x+w < 72 else 71):
            ii = i-o
            # Guard against out-of-bounds image index (monsters drawn
            # far offscreen behind the camera) - out-of-bounds = no pixel.
            b = uint(img[ii]) if 0 <= ii < n else 0
            draw[p+i*2] &= -1 ^ ((b<<y) if y >= 0 else (b>>0-y))
            draw[p+i*2+1] &= -1 ^ ((b<<y-32) if y >= 32 else (b>>32-y))

    def comp(self):
        ## Composite the 1-bit stage/tape buffers onto the color framebuffer.
        ## Terrain (tape) and sprites (stage) live in world space and are
        ## shifted vertically by the camera offset; the overlay (HUD) is drawn
        ## at fixed screen rows. Depth-coded colors replace the 1-bit dither.
        ## Pixels are packed directly into a 72x40 RGB565 byte buffer (little
        ## endian) and blitted to the 128x128 screen - far faster than calling
        ## fb.pixel once per pixel.
        fb = get_fb()
        fb.fill(SKY)
        buf = self._fb_buf
        tape = ptr32(self._tape)
        stg = ptr32(self._stage)
        back_s = int(self.bx[0])
        mid_s = int(self.midx[0])
        fore_s = int(self.x[0])
        y_pos = int(self.x[1])
        for x in range(72):
            # Terrain column words (216-wide ring buffer per layer).
            tb = (x + back_s) % 216
            tm = (x + mid_s) % 216
            tf = (x + fore_s) % 216
            back0 = tape[0*432 + tb*2];   back1 = tape[0*432 + tb*2 + 1]
            mid0 = tape[1*432 + tm*2];    mid1 = tape[1*432 + tm*2 + 1]
            fore0 = tape[3*432 + tf*2];   fore1 = tape[3*432 + tf*2 + 1]
            # Sprite column words: draw0(288)/mask0(0), draw1(492)/mask1(144).
            d0 = stg[288 + x*2];   d0h = stg[288 + x*2 + 1]
            m0 = stg[0 + x*2];     m0h = stg[0 + x*2 + 1]
            d1 = stg[492 + x*2];   d1h = stg[492 + x*2 + 1]
            m1 = stg[144 + x*2];   m1h = stg[144 + x*2 + 1]
            # Overlay (HUD) column words - fixed screen rows.
            om0 = tape[2160 + x*2]; om1 = tape[2160 + x*2 + 1]
            od0 = tape[2304 + x*2]; od1 = tape[2304 + x*2 + 1]
            base = x * 2  # byte offset of this column in the packed buffer
            for y in range(40):
                src = y + y_pos  # world-space row for terrain/sprites
                if src < 32:
                    bb = (back0 >> src) & 1
                    mb = (mid0 >> src) & 1
                    fb_ = (fore0 >> src) & 1
                    d0b = (d0 >> src) & 1
                    m0b = (m0 >> src) & 1
                    d1b = (d1 >> src) & 1
                    m1b = (m1 >> src) & 1
                else:
                    s = src - 32
                    bb = (back1 >> s) & 1
                    mb = (mid1 >> s) & 1
                    fb_ = (fore1 >> s) & 1
                    d0b = (d0h >> s) & 1
                    m0b = (m0h >> s) & 1
                    d1b = (d1h >> s) & 1
                    m1b = (m1h >> s) & 1
                # Sprites are gated by their erase masks (1 = keep).
                back_spr = d0b & m0b
                mid_spr = d1b & m1b
                # HUD text (overlay draw) on top, fixed row.
                if (od0 >> y) & 1 or (od1 >> (y - 32) & 1 if y >= 32 else 0):
                    color = HUD
                elif mid_spr:
                    color = SPRITE_FORE
                elif fb_:
                    color = FORE_TERR
                elif mb:
                    color = MID_TERR
                elif back_spr:
                    color = SPRITE_BACK
                elif bb:
                    color = BACK_TERR
                else:
                    color = SKY
                # Nearest-neighbour scale: write the source pixel (x, y) to
                # every output pixel it maps to in the 128x71 display buffer.
                lo = color & 0xFF
                hi = (color >> 8) & 0xFF
                for ox in _OX[x]:
                    ox2 = ox * 2
                    for oy in _OY[y]:
                        idx = (oy * SCALE_W + ox) * 2
                        buf[idx] = lo
                        buf[idx + 1] = hi
        fb.blit(self._fb_fbuf, OFF_X, OFF_Y)

    def clear_stage(self):
        stg = ptr32(self._stage)
        for i in range(288, 696):
            stg[i] = 0
        for i in range(288):
            stg[i] = -1

    def check_tape(self, x: int, y: int) -> bool:
        if y < 0 or y >= 64:
            # No tape pixel exists at a negative row or beyond the two
            # 32-row bands. Guard against 1 << negative (ValueError).
            return False
        tape = ptr32(self._tape)
        p = x%216*2+1296
        return bool(tape[p] & (1 << y) if y < 32 else tape[p+1] & (1 << y-32))
    
    def scroll_tape(self, back_move: int, mid_move: int, fore_move: int):
        tape = ptr32(self._tape)
        feed = self.feed
        scroll = [self.bx[0], self.midx[0], 0, self.x[0]]
        for i in range(3):
            layer = 3 if i == 2 else i
            move = fore_move if i == 2 else mid_move if i == 1 else back_move
            if not move:
                continue
            # Advance the tape_scroll position for the layer
            tapePos = scroll[layer] + move
            scroll[layer] = tapePos
            if layer == 0:
                self.bx[0] = tapePos
            elif layer == 1:
                self.midx[0] = tapePos
            else:
                self.x[0] = tapePos
            # Find the tape position for the column that needs to be filled
            x = tapePos + 143 if move == 1 else tapePos - 72
            offX = layer*432 + x%216*2
            # Update 2 words of vertical pattern for the tape
            # (the top 32 bits, then the bottom 32 bits)
            pattern = feed[layer]
            tape[offX] = int(pattern(x, 0))
            tape[offX+1] = int(pattern(x, 32))
            if layer != 0:
                fill_pattern = feed[layer + 1]
                tape[offX+432] = int(fill_pattern(x, 0))
                tape[offX+433] = int(fill_pattern(x, 32))
        # Spawn new monsters
        xp = ptr32(self._x)
        p = scroll[3]
        # Only spawn when scrolling into unseen tape
        if xp[0] >= p:
            return
        spawner = self.spawner
        rates = ptr8(spawner[1])
        types = ptr8(spawner[0])
        r = int(uint(ihash(p))>>3)
        # Loop through each monster type, randomly spawning at configured rate
        for i in range(0, int(len(spawner[0]))):
            if r%2057 < rates[i]:
                self.mons_add(types[i], p+72+36, r%64)
            r = r >> 1
        xp[0] = p 

    def redraw_tape(self, layer: int, x: int, pattern, fill_pattern):
        tape = ptr32(self._tape)
        l = 3 if layer == 2 else layer
        offX = l*432 + x%216*2
        tape[offX] = int(pattern(x, 0))
        tape[offX+1] = int(pattern(x, 32))
        if l != 0 and fill_pattern:
            tape[offX+432] = int(fill_pattern(x, 0))
            tape[offX+433] = int(fill_pattern(x, 32))

    def scratch_tape(self, layer: int, x: int, pattern, fill_pattern):
        tape = ptr32(self._tape)
        l = 3 if layer == 2 else layer
        if l == 0:
            p = self.bx[0]
        elif l == 1:
            p = self.midx[0]
        else:
            p = self.x[0]
        if -72 <= x - p < 144:
            offX = l*432 + x%216*2
            tape[offX] &= int(pattern(x, 0))
            tape[offX+1] &= int(pattern(x, 32))
            if l != 0 and fill_pattern:
                tape[offX+432] |= int(fill_pattern(x, 0))
                tape[offX+433] |= int(fill_pattern(x, 32))

    def draw_tape(self, layer: int, x: int, pattern, fill_pattern):
        tape = ptr32(self._tape)
        l = 3 if layer == 2 else layer
        offX = l*432 + x%216*2
        tape[offX] |= int(pattern(x, 0))
        tape[offX+1] |= int(pattern(x, 32))
        if l != 0 and fill_pattern:
            tape[offX+432] &= int(fill_pattern(x, 0))
            tape[offX+433] &= int(fill_pattern(x, 32))
        
    def offset_vertically(self, offset: int):
        self.x[1] = (offset if offset >= 0 else 0) if offset <= 24 else 24

    def auto_camera(self, x: int, y: int, d: int, t: int):
        c = self.x[0] # Current camera position
        # Tape scroll
        n = (-1 if x<c+10 or (d == -1 and x<c+40 and t%8==0) else
            1 if x>c+62 or (d == 1 and x>=c+12 and (1 if x>c+40 else
                t%2 if x>c+30 else t%4==3 if x>c+20 else t%8==7)) else 0)
        if n != 0:
            self.scroll_tape(n if c % 4 == 0 else 0, n*(c % 2), n)
        # Vertical offset
        y -= 20
        self.x[1] = ((y if y >= 0 else 0) if y <= 24
            else 24) + t//2%(int(self.cam_shake)+1)*(1 if y<12 else -1)

    def write(self, layer: int, text, x: int, y: int):
        text = text.upper()
        tape = ptr32(self._tape)
        abc_b = ptr8(self._abc)
        abc_i = self._abc_i
        h = y - 8 # y position is from bottom of text
        mask = 864 if layer == 1 else 1728 if layer == 2 else 2160
        draw = 432 if layer == 1 else 1296 if layer == 2 else 2304
        w = 216 if layer == 1 or layer == 2 else 72
        b = 0xFE
        for i in range(int(len(text))*4+1): # Clear space on mask layer
            xi = x-1+i
            if layer != 1 and layer != 2 and (xi < 0 or xi >= 72): continue
            p = xi%w*2+mask
            tape[p] ^= tape[p] & (b >> -1-h if h+1 < 0 else b << h+1)
            tape[p+1] ^= tape[p+1] & (b >> 31-h if h-31 < 0 else b << h-31)
        for i in range(int(len(text))):
            for o in range(3):
                p = (x+o+i*4)%w*2
                b = abc_b[int(abc_i.get(text[i], 0))*3+o]
                img1 = b >> 0-h if h < 0 else b << h
                img2 = b >> 32-h if h-32 < 0 else b << h-32
                # Draw to the draw layer
                tape[p+draw] |= img1
                tape[p+draw+1] |= img2
                # Stencil text out of the clear background mask layer
                tape[p+mask] |= img1
                tape[p+mask+1] |= img2

    def message(self, position: int, text, layer: int):
        lines = [""] # Split into lines
        for word in text.split(' '):
            lenn = int(len(lines[-1]))
            if (lenn + int(len(word)) + 1)*4 > 72 or word=="\n":
                if lenn and lenn*4 < 72 and position:
                    lines[-1] += " "
                lines.append("")
            if word == "\n":
                continue
            lines[-1] += (" " if lines[-1] else "") + word
        lenn = int(len(lines[-1]))
        if lenn and lenn*4 < 72 and position:
            lines[-1] += " "
        leng = int(len(lines))
        if position == 0: # Centered
            x = 36
            y = 25-leng*3
            if layer == 1:
                x += self.midx[0] + 36
                y += 10
            for i in range(leng):
                line = lines[i]
                if line:
                    self.write(layer, line, x-(int(len(line))*2), y)
                y += 6
        else:
            if position == 1: # Top
                y = 5
            if position == 2: # Bottom
                y = 46 - 6*leng
            for i in range(leng):
                self.write(layer, lines[i], 0, y)
                y += 6

    def tag(self, text, x: int, y: int):
        p = x-self.x[0]+self.midx[0] # Translate position to mid background
        self.write(1, text, p-int(len(text))*2, y+3)

    def blast(self, t: int, x: int, y: int):
        scratch = self.scratch_tape
        # Tag the wall with an explostion mark
        tag = t%4
        self.tag("<BANG!>" if tag==0 else "<POW!>" if tag==1 else
            "<WHAM!>" if tag==3 else "<BOOM!>", x, y)
        # Carve blast hole out of foreground
        pattern = _gen_bang(x, y, 8, 0)
        fill = _gen_bang(x, y, 10, 1)
        for i in range(x-10, x+10):
            scratch(2, i, pattern, fill)

    def clear_overlay(self):
        tape = ptr32(self._tape)
        for i in range(2160, 2304): # Overlay mask
            tape[i] = -1
        for i in range(2304, 2448):
            tape[i] = 0
