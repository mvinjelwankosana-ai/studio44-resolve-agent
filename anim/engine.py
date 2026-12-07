"""Studio44 — motion graphics engine.
Clean white + champagne-gold line work, Cormorant Garamond display, Montserrat labels.
Every animation renders to a 1080x1920 ProRes 4444 clip with alpha."""
import math, os, subprocess, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, S = 1080, 1920, 25, 2          # S = supersample factor
HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "font")
SERIF = os.path.join(FD, "cg-600-normal.ttf"); SERIF_M = os.path.join(FD, "cg-500-normal.ttf")
ITAL = os.path.join(FD, "cg-400-italic.ttf")
SANS = os.path.join(FD, "ms-500.ttf"); SANS_B = os.path.join(FD, "ms-600.ttf")
WHITE = (255, 255, 255); GOLD = (236, 203, 139); ROSE = (232, 140, 160)

_fc = {}
def font(path, size):
    k = (path, int(size * S))
    if k not in _fc: _fc[k] = ImageFont.truetype(path, int(size * S))
    return _fc[k]

def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def ease_out(p): p = clamp(p); return 1 - (1 - p) ** 3
def ease_io(p): p = clamp(p); return 3 * p * p - 2 * p * p * p
def prog(t, t0, d=0.6): return ease_out((t - t0) / d)

class Ctx:
    """Drawing context in 1x box coordinates; draws at S x internally on RGBA layer."""
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
    def _c(self, col, a): return (col[0], col[1], col[2], int(255 * clamp(a)))
    def text(self, x, y, s, path, size, col=WHITE, a=1.0, track=0.0, anchor="m", rise=0.0):
        """anchor: 'l','m','r' horizontal; y is the vertical centre of the cap height."""
        if a <= 0.003: return 0
        f = font(path, size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * S * (len(s) - 1)
        X = x * S - (total / 2 if anchor == "m" else total if anchor == "r" else 0)
        asc, desc = f.getmetrics()
        Y = (y + rise) * S - asc * 0.62
        lw, lh = int(total) + 8, int((asc + desc) * 1.3) + 8
        layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        lx = 4
        for ch, w_ in zip(s, ws):
            ld.text((lx, 4), ch, font=f, fill=self._c(col, 1)); lx += w_ + track * S
        if a < 1:
            al = layer.getchannel("A").point(lambda v: int(v * a)); layer.putalpha(al)
        self.img.alpha_composite(layer, (int(X) - 4, int(Y) - 4)) if X - 4 >= 0 and Y - 4 >= 0 else self._paste(layer, int(X) - 4, int(Y) - 4)
        return total / S
    def _paste(self, layer, x, y):
        tmp = Image.new("RGBA", self.img.size, (0, 0, 0, 0)); tmp.paste(layer, (x, y)); self.img.alpha_composite(tmp)
    def text_width(self, s, path, size, track=0.0):
        f = font(path, size)
        return (sum(self.d.textlength(ch, font=f) for ch in s) + track * S * (len(s) - 1)) / S
    def line(self, x0, y0, x1, y1, p=1.0, col=GOLD, a=1.0, w=3):
        if p <= 0 or a <= 0: return
        xe, ye = x0 + (x1 - x0) * p, y0 + (y1 - y0) * p
        self.d.line([(x0 * S, y0 * S), (xe * S, ye * S)], fill=self._c(col, a), width=int(w * S))
        r = w * S / 2
        for (px, py) in ((x0, y0), (xe, ye)):
            self.d.ellipse([px * S - r, py * S - r, px * S + r, py * S + r], fill=self._c(col, a))
    def polyline(self, pts, p=1.0, col=GOLD, a=1.0, w=3, dash=None):
        """draw-on along a polyline; dash=(on,off) in px."""
        if p <= 0 or a <= 0 or len(pts) < 2: return
        seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        L = sum(seg) * clamp(p); acc = 0
        out = [pts[0]]
        for i, s_ in enumerate(seg):
            if acc + s_ >= L:
                f = (L - acc) / s_ if s_ else 0
                out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f)); break
            out.append(pts[i + 1]); acc += s_
        if dash:
            on, off = dash; walked = 0
            for i in range(len(out) - 1):
                a0, a1 = out[i], out[i + 1]; sl = math.dist(a0, a1); u = 0
                while u < sl:
                    ph = (walked + u) % (on + off); seglen = (on - ph) if ph < on else (on + off - ph)
                    v = min(sl, u + seglen)
                    if ph < on:
                        q0 = (a0[0] + (a1[0] - a0[0]) * u / sl, a0[1] + (a1[1] - a0[1]) * u / sl)
                        q1 = (a0[0] + (a1[0] - a0[0]) * v / sl, a0[1] + (a1[1] - a0[1]) * v / sl)
                        self.d.line([(q0[0] * S, q0[1] * S), (q1[0] * S, q1[1] * S)], fill=self._c(col, a), width=int(w * S))
                    u = v
                walked += sl
        else:
            self.d.line([(x * S, y * S) for x, y in out], fill=self._c(col, a), width=int(w * S), joint="curve")
        return out[-1]
    def dot(self, x, y, r, col=GOLD, a=1.0, ring=False, w=3):
        if a <= 0 or r <= 0: return
        box = [(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S]
        if ring: self.d.ellipse(box, outline=self._c(col, a), width=int(w * S))
        else: self.d.ellipse(box, fill=self._c(col, a))
    def rect(self, x0, y0, x1, y1, col, a=1.0, r=0):
        if a <= 0: return
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=self._c(col, a))
    def poly(self, pts, col, a=1.0):
        if a <= 0: return
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=self._c(col, a))
    def check(self, x, y, s, p, col=GOLD, a=1.0, w=4):
        pts = [(x - s * 0.5, y), (x - s * 0.15, y + s * 0.38), (x + s * 0.55, y - s * 0.42)]
        self.polyline(pts, p, col, a, w)
    def cross(self, x, y, s, p, col=ROSE, a=1.0, w=4):
        self.line(x - s / 2, y - s / 2, x + s / 2, y + s / 2, clamp(p * 2), col, a, w)
        self.line(x + s / 2, y - s / 2, x - s / 2, y + s / 2, clamp(p * 2 - 1), col, a, w)
    def done(self):
        return self.img.resize((self.w, self.h), Image.LANCZOS)

def backing(rgba, strength=0.6, blob=0.62):
    """Soft legibility shadow behind content, like the titles: drop shadow + diffuse dark blob."""
    a = np.asarray(rgba.getchannel("A"), np.float32) / 255
    if a.max() < 0.01: return rgba
    im = Image.fromarray((a * 255).astype(np.uint8))
    sh = np.asarray(im.filter(ImageFilter.GaussianBlur(6)), np.float32) / 255 * strength
    small = im.resize((max(1, im.width // 8), max(1, im.height // 8)), Image.BILINEAR).filter(ImageFilter.MaxFilter(11))
    bl = small.filter(ImageFilter.GaussianBlur(17)).resize(im.size, Image.BILINEAR)
    bl = np.asarray(bl, np.float32) / 255 * blob
    sa = np.maximum(sh, bl)
    out = np.zeros((rgba.height, rgba.width, 4), np.float32)
    out[..., 3] = sa
    c = np.asarray(rgba, np.float32) / 255
    ca = c[..., 3:4]
    rgb = c[..., :3] * ca                      # premultiplied over black shadow
    alpha = ca + out[..., 3:4] * (1 - ca)
    res = np.concatenate([np.where(alpha > 0, rgb / np.maximum(alpha, 1e-6), 0), alpha], -1)
    return Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8), "RGBA")

class Anim:
    def __init__(self, name, dur, box, fn, out_fade=0.45):
        self.name, self.dur, self.box, self.fn, self.out_fade = name, dur, box, fn, out_fade
    def frame(self, i):
        t = i / FPS
        x, y, w, h = self.box
        c = Ctx(w, h)
        self.fn(c, t)
        im = backing(c.done())
        fo = clamp((self.dur - t) / self.out_fade)
        fo = ease_io(fo)
        if fo < 1:
            im.putalpha(im.getchannel("A").point(lambda v: int(v * fo)))
        return im
    def full(self, i):
        x, y, w, h = self.box
        f = Image.new("RGBA", (W, H), (0, 0, 0, 0)); f.alpha_composite(self.frame(i), (x, y)); return f
    def render_frames(self, d, budget=160):
        import time; t0 = time.time(); os.makedirs(d, exist_ok=True)
        n = int(round(self.dur * FPS))
        for i in range(n):
            p = os.path.join(d, f"{i:04d}.png")
            if os.path.exists(p): continue
            if time.time() - t0 > budget: return False
            self.frame(i).save(p + ".tmp.png", compress_level=1); os.replace(p + ".tmp.png", p)
        return True
    def encode(self, d, out):
        x, y, w, h = self.box
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(d, "%04d.png"),
                        "-vf", f"format=rgba,pad={W}:{H}:{x}:{y}:color=0x00000000",
                        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", "-vendor", "apl0", out], check=True)
    def render(self, outdir):
        n = int(round(self.dur * FPS))
        out = os.path.join(outdir, self.name + ".mov")
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
                              "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16",
                              "-vendor", "apl0", out], stdin=subprocess.PIPE)
        for i in range(n): p.stdin.write(self.full(i).tobytes())
        p.stdin.close(); p.wait()
        return out
