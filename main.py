#!/usr/bin/env python3
"""Night Shift Operator — a retro-futuristic mission patch card.

Pure standard library: hand-rasterised scanline shapes, 2x supersampling,
written as a square 1024x1024 PNG. Bold silhouette, stitched border,
crisp bitmap lettering: readable at sleeve-patch size.
"""
import math, os, struct, sys, zlib

S = 2
W = H = 1024 * S

def C(h):
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)
    def span(self, y, x0, x1, col, a=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(round(x0))); x1 = min(W - 1, int(round(x1)))
        if x1 < x0:
            return
        row = y * W * 3
        if a >= 1.0:
            self.px[row+x0*3:row+(x1+1)*3] = bytes(col) * (x1 - x0 + 1)
        else:
            ia = 1.0 - a
            for x in range(x0, x1 + 1):
                i = row + x * 3
                self.px[i] = int(self.px[i]*ia + col[0]*a)
                self.px[i+1] = int(self.px[i+1]*ia + col[1]*a)
                self.px[i+2] = int(self.px[i+2]*ia + col[2]*a)
    def rect(self, x, y, w, h, col, a=1.0):
        for yy in range(int(y*S), int((y+h)*S)):
            self.span(yy, x*S, (x+w)*S - 1, col, a)
    def vgrad(self, x, y, w, h, top, bot):
        for i in range(int(h*S)):
            t = i / max(1, h*S - 1)
            col = tuple(int(top[k] + (bot[k]-top[k])*t) for k in range(3))
            self.span(int(y*S)+i, x*S, (x+w)*S - 1, col)
    def ellipse(self, cx, cy, rx, ry, col, a=1.0):
        for yy in range(int((cy-ry)*S), int((cy+ry)*S)+1):
            t = (yy/S - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t*t)
            self.span(yy, (cx-dx)*S, (cx+dx)*S, col, a)
    def rrect(self, x, y, w, h, r, col, a=1.0):
        r = min(r, w/2, h/2)
        for yy in range(int(y*S), int((y+h)*S)):
            py = yy / S
            if py < y + r:
                dy = (y + r) - py; inset = r - math.sqrt(max(0.0, r*r - dy*dy))
            elif py > y + h - r:
                dy = py - (y + h - r); inset = r - math.sqrt(max(0.0, r*r - dy*dy))
            else:
                inset = 0
            self.span(yy, (x+inset)*S, (x+w-inset)*S, col, a)
    def poly(self, pts, col, a=1.0):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)*S), int(max(ys)*S)+1):
            py = yy / S; xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]; x2, y2 = pts[(i+1) % len(pts)]
                if (y1 <= py < y2) or (y2 <= py < y1):
                    xs.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs)-1, 2):
                self.span(yy, xs[i]*S, xs[i+1]*S, col, a)
    def line(self, x1, y1, x2, y2, w, col, a=1.0):
        n = max(2, int(math.hypot(x2-x1, y2-y1) * 2))
        for i in range(n + 1):
            t = i / n
            self.ellipse(x1+(x2-x1)*t, y1+(y2-y1)*t, w/2, w/2, col, a)
    def curve(self, pts, w, col, a=1.0):
        for i in range(len(pts)-1):
            self.line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], w, col, a)
    def ring(self, cx, cy, r, w, col, a=1.0, a0=0.0, a1=6.2832):
        n = max(8, int(abs(a1-a0) * r))
        for i in range(n + 1):
            t = a0 + (a1-a0) * i / n
            self.ellipse(cx+r*math.cos(t), cy+r*math.sin(t), w/2, w/2, col, a)

# 5x7 bitmap font, only the glyphs the patch needs
FONT = {
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","10000"],
    "G": ["01110","10001","10000","10111","10001","10001","01111"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "0": ["01110","10001","10011","10101","11001","10001","01110"],
    "3": ["11110","00001","00001","01110","00001","00001","11110"],
    ":": ["00000","00100","00100","00000","00100","00100","00000"],
    "-": ["00000","00000","00000","01110","00000","00000","00000"],
    " ": ["00000"]*7,
}

def text(cv, s, cx, cy, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2; y = cy - 3.5 * scale
    for ch in s:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + c*scale, y + r*scale, scale, scale, col)
        x += 6 * scale
    return w

def star(cv, cx, cy, s, col):
    cv.poly([(cx, cy-s), (cx+s*0.22, cy-s*0.22), (cx+s, cy), (cx+s*0.22, cy+s*0.22),
             (cx, cy+s), (cx-s*0.22, cy+s*0.22), (cx-s, cy), (cx-s*0.22, cy-s*0.22)], col)

def draw():
    cv = Canvas()
    # deep-space card
    cv.vgrad(0, 0, 1024, 1024, C("101d42"), C("0a1128"))
    seed = 7
    for i in range(90):  # deterministic starfield
        seed = (seed * 1103515245 + 12345) % (2**31)
        sx = seed % 1024; seed = (seed * 1103515245 + 12345) % (2**31)
        sy = seed % 1024; sr = 2 + (seed % 3)
        cv.ellipse(sx, sy, sr, sr, C("f7ead2"), 0.55 + (seed % 40) / 100)
    for sx, sy, ss in [(96, 120, 20), (928, 96, 16), (880, 920, 22), (120, 906, 15)]:
        star(cv, sx, sy, ss, C("ffd94d"))

    # ---- the patch ----
    cv.ellipse(512, 512, 452, 452, C("060b1e"), 0.6)       # drop shadow base
    cv.ellipse(512, 500, 452, 452, C("e2725b"))            # merrowed edge
    cv.ellipse(512, 500, 428, 428, C("f7ead2"))            # cream ring
    # stitch dashes on the cream ring
    for i in range(72):
        t = i * 6.2832 / 72
        if i % 2 == 0:
            cv.line(512+408*math.cos(t), 500+408*math.sin(t),
                    512+408*math.cos(t+0.045), 500+408*math.sin(t+0.045), 9, C("c94f4f"))
    cv.ellipse(512, 500, 384, 384, C("16265c"))            # inner field
    cv.ellipse(512, 500, 384, 384, C("1d3578"), 0.35)
    # inner stars
    for sx, sy, ss in [(268, 330, 17), (756, 300, 14), (700, 660, 13), (300, 640, 12), (512, 210, 12)]:
        star(cv, sx, sy, ss, C("f7ead2"))
    for sx, sy in [(340, 250), (660, 230), (780, 460), (244, 500), (620, 720), (400, 730)]:
        cv.ellipse(sx, sy, 5, 5, C("f7ead2"), 0.9)
    # big crescent moon behind the operator
    cv.ellipse(512, 478, 252, 252, C("ffd94d"))
    cv.ellipse(612, 430, 226, 226, C("1a2c66"))
    cv.ellipse(360, 360, 26, 26, C("f2c14e"), 0.8)
    cv.ellipse(330, 520, 18, 18, C("f2c14e"), 0.8)
    # orbit swoosh with a little satellite
    pts = []
    for i in range(41):
        t = 3.45 + i * (2.6 / 40)
        pts.append((512 + 356*math.cos(t), 500 + 150*math.sin(t)))
    cv.curve(pts, 13, C("e2725b"))
    cv.rrect(196, 596, 44, 30, 8, C("f7ead2"))
    cv.poly([(196, 596), (150, 576), (150, 646), (196, 626)], C("5da9a7"))
    cv.poly([(240, 596), (286, 576), (286, 646), (240, 626)], C("5da9a7"))
    cv.ellipse(218, 611, 8, 8, C("c94f4f"))

    # ---- operator bust silhouette ----
    # shoulders / flight jacket
    cv.poly([(512, 612), (664, 668), (712, 824), (312, 824), (360, 668)], C("0d1838"))
    cv.poly([(512, 612), (664, 668), (712, 824), (312, 824), (360, 668)], C("22377a"), 0.45)
    cv.poly([(462, 640), (562, 640), (512, 760)], C("f7ead2"))       # shirt V
    cv.poly([(462, 640), (512, 760), (452, 824), (386, 824), (410, 676)], C("c94f4f"))  # lapel
    cv.poly([(562, 640), (512, 760), (572, 824), (638, 824), (614, 676)], C("e2725b"))
    star(cv, 636, 742, 26, C("ffd94d"))                                # chest star
    cv.rrect(356, 756, 74, 44, 8, C("f7ead2"))                         # name tape
    text(cv, "AI", 393, 778, 5, C("16265c"))
    # neck + head: friendly robot operator
    cv.rrect(478, 566, 68, 72, 18, C("9aa5b1"))
    cv.rrect(392, 356, 240, 236, 92, C("f7ead2"))
    cv.rrect(392, 356, 240, 236, 92, C("e8dcc4"), 0.4)
    cv.ellipse(512, 388, 104, 34, C("ffffff"), 0.85)
    # cap with brim, tilted night-shift style
    cv.poly([(398, 402), (626, 402), (600, 322), (424, 322)], C("16265c"))
    cv.ellipse(512, 404, 138, 30, C("0d1838"))
    cv.ellipse(512, 396, 138, 26, C("22377a"))
    star(cv, 512, 362, 24, C("ffd94d"))
    # face screen + glowing eyes, one wink
    cv.rrect(428, 442, 168, 112, 50, C("0d1838"))
    cv.ellipse(478, 492, 17, 23, C("7fe7dc")); cv.ellipse(483, 484, 6, 8, C("ffffff"))
    cv.curve([(528, 494), (546, 484), (564, 494)], 10, C("7fe7dc"))    # wink
    cv.curve([(486, 528), (512, 542), (538, 528)], 9, C("ffd94d"))     # calm smile
    cv.ellipse(448, 522, 15, 10, C("f0a58a"), 0.9); cv.ellipse(576, 522, 15, 10, C("f0a58a"), 0.9)
    # headset + boom mic
    cv.ring(512, 470, 136, 20, C("e2725b"), 1.0, 3.35, 6.05)
    cv.rrect(356, 452, 44, 84, 20, C("c94f4f")); cv.rrect(624, 452, 44, 84, 20, C("c94f4f"))
    cv.ellipse(378, 494, 12, 24, C("f2a18f")); cv.ellipse(646, 494, 12, 24, C("f2a18f"))
    cv.curve([(646, 530), (630, 584), (576, 600)], 13, C("37474f"))
    cv.ellipse(566, 600, 17, 17, C("37474f")); cv.ellipse(566, 600, 8, 8, C("7fe7dc"))
    # antenna light
    cv.line(600, 330, 632, 282, 8, C("9aa5b1")); cv.ellipse(636, 274, 13, 13, C("e2725b"))
    cv.ellipse(636, 274, 22, 22, C("e2725b"), 0.35)

    # ---- lettering ----
    text(cv, "NIGHT SHIFT", 512, 196, 8, C("f7ead2"))
    # ribbon banner across the bottom of the patch
    cv.poly([(238, 820), (786, 820), (822, 884), (786, 948), (238, 948), (202, 884)], C("c94f4f"))
    cv.poly([(238, 820), (786, 820), (800, 852), (224, 852)], C("e2725b"))
    cv.poly([(202, 884), (238, 948), (238, 884)], C("8f3535"))
    cv.poly([(822, 884), (786, 948), (786, 884)], C("8f3535"))
    text(cv, "OPERATOR", 512, 884, 12, C("f7ead2"))
    text(cv, "EST 03:00", 512, 976, 6, C("f7ead2"))
    star(cv, 262, 884, 14, C("ffd94d")); star(cv, 762, 884, 14, C("ffd94d"))
    # coffee cup badge, bottom-left of the field: fuel of the shift
    cv.rrect(252, 700, 52, 40, 9, C("f7ead2"))
    cv.ring(312, 720, 15, 8, C("f7ead2"), 1.0, -1.2, 1.2)
    cv.curve([(268, 688), (262, 672), (272, 658)], 6, C("7fe7dc"))
    cv.curve([(290, 688), (284, 672), (294, 658)], 6, C("7fe7dc"))
    return cv

def downsample(cv):
    w = h = 1024
    out = bytearray(w * h * 3); src = cv.px
    for y in range(h):
        r0 = (2*y) * W * 3; r1 = (2*y+1) * W * 3; orow = y * w * 3
        for x in range(w):
            i0 = r0 + 6*x; i1 = r1 + 6*x; o = orow + 3*x
            out[o] = (src[i0]+src[i0+3]+src[i1]+src[i1+3]) >> 2
            out[o+1] = (src[i0+1]+src[i0+4]+src[i1+1]+src[i1+4]) >> 2
            out[o+2] = (src[i0+2]+src[i0+5]+src[i1+2]+src[i1+5]) >> 2
    return w, h, out

def write_png(path, w, h, rgb):
    raw = bytearray(); stride = w * 3
    for y in range(h):
        raw.append(0); raw += rgb[y*stride:(y+1)*stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    w, h, rgb = downsample(draw())
    assert (w, h) == (1024, 1024)
    n = write_png(os.path.join(out_dir, "entry.png"), w, h, rgb)
    print(f"wrote {os.path.join(out_dir, 'entry.png')} {w}x{h} {n} bytes")
    return 0

if __name__ == "__main__":
    sys.exit(main())
