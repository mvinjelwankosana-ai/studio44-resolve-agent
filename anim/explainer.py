"""Studio44 explainer graphics: bold type on a soft dark panel, placed at eye level, rendered to
1080x1920 ProRes 4444 with alpha (drops straight onto a track above the picture).

Write a spots file for the project (see spots_example.py): SPOTS = {name: (seconds, draw_fn)}, optional
CENTRE = {name: y} to move one panel (default centre 1150 px = ~60% down, under faces, above social UI).
Draw functions get (c, t): c is an engine.Ctx 1080x820 box, t = seconds from the clip start.

  python3 explainer.py --spots spots.py --out "/path/Animations v8" NAME [NAME ...]     (resumable, budgeted)
  python3 explainer.py --spots spots.py --preview NAME --at 3.5 --bg frame.png --out preview.jpg
"""
import argparse, importlib.util, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import engine as E
from engine import *

TARGET_CY = 1150
PANEL = (16, 12, 10); PANEL_A = 0.60


def _bold_text(self, x, y, s, path, size, col=WHITE, a=1.0, track=0.0, anchor="m", rise=0.0):
    """engine text with a same-colour stroke = bolder weight (Cormorant/Montserrat are thin on phones)."""
    if a <= 0.003: return 0
    f = E.font(path, size)
    k = 0.018 if path in (SANS, SANS_B) else 0.03
    sw = max(1, int(round(size * S * k)))
    ws = [self.d.textlength(ch, font=f) for ch in s]
    total = sum(ws) + track * S * (len(s) - 1)
    X = x * S - (total / 2 if anchor == "m" else total if anchor == "r" else 0)
    asc, desc = f.getmetrics()
    Y = (y + rise) * S - asc * 0.62
    m = 4 + sw
    layer = Image.new("RGBA", (int(total) + 2 * m, int((asc + desc) * 1.3) + 2 * m), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    lx = m
    for ch, w_ in zip(s, ws):
        ld.text((lx, m), ch, font=f, fill=self._c(col, 1), stroke_width=sw, stroke_fill=self._c(col, 1)); lx += w_ + track * S
    if a < 1: layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
    self._paste(layer, int(X) - m, int(Y) - m)
    return total / S
E.Ctx.text = _bold_text


def fade(t, t0, d=0.5): return prog(t, t0, d)
def rise(a, px=18): return (1 - a) * px


def logo_fn(png, width=560, y=250):
    """Draw function that fades a logo PNG in (transparent background, light-on-dark version)."""
    LOGO = Image.open(os.path.expanduser(png)).convert("RGBA"); LOGO = LOGO.crop(LOGO.getbbox())
    def fn(c, t):
        a = fade(t, 0.25, 0.8)
        if a <= 0: return
        w = int(width * S); h = int(LOGO.height * w / LOGO.width)
        im = LOGO.resize((w, h), Image.LANCZOS)
        if a < 1: im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
        c._paste(im, int(540 * S - w / 2), int((y + rise(a, 16)) * S - h / 2))
    return fn


class Panel:
    def __init__(self, name, dur, fn, centre=TARGET_CY):
        self.name, self.dur, self.fn = name, dur, fn
        self.out_fade, self.bw, self.bh, self.top = 0.45, 1080, 940, 60
        boxes = []
        for t in np.arange(0.4, max(0.5, dur - 0.45), 0.4):
            bb = self.content(t).getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
            if bb: boxes.append((bb[0], bb[1] + self.top, bb[2], bb[3] + self.top))
        x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes); x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
        self.panel = (max(36, x0 - 50), max(4, y0 - 38), min(1044, x1 + 50), min(self.bh - 4, y1 + 38))
        pc = (self.panel[1] + self.panel[3]) / 2
        self.oy = int(round(min(1920 - self.bh, max(0, centre - pc))))

    def content(self, t):
        c = E.Ctx(1080, 820); self.fn(c, t); return c.done()

    def frame(self, i):
        t = i / FPS
        cont0 = E.backing(self.content(t), 0.45, 0.0)
        cont = Image.new("RGBA", (self.bw, self.bh), (0, 0, 0, 0)); cont.alpha_composite(cont0, (0, self.top))
        fo = ease_io(clamp((self.dur - t) / self.out_fade)); pin = ease_out(t / 0.35)
        base = Image.new("RGBA", (self.bw * S, self.bh * S), (0, 0, 0, 0)); d = ImageDraw.Draw(base)
        x0, y0, x1, y1 = self.panel
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=34 * S, fill=PANEL + (int(255 * PANEL_A * pin),))
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=34 * S, outline=GOLD + (int(255 * 0.35 * pin),), width=2 * S)
        base = base.resize((self.bw, self.bh), Image.LANCZOS); base.alpha_composite(cont)
        if fo < 1: base.putalpha(base.getchannel("A").point(lambda v: int(v * fo)))
        return base

    def full(self, i):
        f = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); f.alpha_composite(self.frame(i), (0, self.oy)); return f

    def render(self, frames_dir, out, budget):
        t0 = time.time(); os.makedirs(frames_dir, exist_ok=True)
        for i in range(int(round(self.dur * FPS))):
            p = os.path.join(frames_dir, f"{i:04d}.png")
            if os.path.exists(p): continue
            if time.time() - t0 > budget: return False
            self.frame(i).save(p + ".tmp.png", compress_level=1); os.replace(p + ".tmp.png", p)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(frames_dir, "%04d.png"),
                        "-vf", f"format=rgba,pad=1080:1920:0:{self.oy}:color=0x00000000",
                        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "16",
                        "-vendor", "apl0", out], check=True)
        return True


def load_spots(path):
    spec = importlib.util.spec_from_file_location("spots", os.path.expanduser(path)); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m.SPOTS, getattr(m, "CENTRE", {})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("names", nargs="*"); ap.add_argument("--spots", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--budget", type=float, default=140)
    ap.add_argument("--suffix", default=""); ap.add_argument("--preview"); ap.add_argument("--at", type=float, default=3.0)
    ap.add_argument("--bg")
    a = ap.parse_args()
    SP, CEN = load_spots(a.spots)
    if a.preview:
        d, fn = SP[a.preview]; pn = Panel(a.preview, d, fn, CEN.get(a.preview, TARGET_CY))
        bg = Image.open(a.bg).convert("RGBA").resize((1080, 1920)) if a.bg else Image.new("RGBA", (1080, 1920), (90, 110, 90, 255))
        bg.alpha_composite(pn.full(int(a.at * FPS))); bg.convert("RGB").save(a.out, quality=88); print("preview ->", a.out); sys.exit()
    os.makedirs(a.out, exist_ok=True); t0 = time.time()
    for n in a.names or list(SP):
        out = os.path.join(a.out, n + a.suffix + ".mov"); ok = os.path.join(HERE, "frames", n + a.suffix + ".ok")
        if os.path.exists(ok) and os.path.exists(out): print("ok", n); continue
        left = a.budget - (time.time() - t0)
        if left < 8: print("pending", n); continue
        d, fn = SP[n]; pn = Panel(n, d, fn, CEN.get(n, TARGET_CY))
        if pn.render(os.path.join(HERE, "frames", n + a.suffix), out, left):
            open(ok, "w").write("1"); print("encoded", n, flush=True)
        else: print("partial", n, flush=True)
