#!/usr/bin/env python3
"""Studio44 lower third (elegant serif style): Cormorant 500 name, thin gold-white
underline, Cormorant italic role line, soft black blurred box behind; 100 frames @25, eased fade+8px rise in,
fade out. Usage: python3 lower_third.py --name "Jane Doe" --role "Founder, Example Co." --out X.mov
"""
import argparse, os, subprocess, tempfile, json
import numpy as np
from PIL import Image, ImageFont, ImageDraw, ImageFilter
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "font/")
# measured from L02_owner.mov (frame-by-frame), see README
CURVE = [(0.0197,7),(0.0719,8),(0.154,8),(0.2596,7),(0.379,6),(0.5046,5),(0.6293,4),(0.7433,3),(0.8492,2),(0.9344,2),(0.9844,1)]
OUTC = [0.9805,0.9344,0.8527,0.7433,0.6293,0.5046,0.379,0.2596,0.154,0.0719,0.0198]
NAME = ("cg-500-normal.ttf", 79, 541, 1424); ROLE = ("cg-400-italic.ttf", 47.5, 540, 1518)
UL = (494, 1457, 586, 1459, 0.92); PAD = (85, 60); BLUR = 55; K = 0.473

def layers(name, role):
    t = Image.new("L", (1080, 1920), 0); d = ImageDraw.Draw(t)
    for txt, (fn, sz, x, y) in ((name, NAME), (role, ROLE)):
        d.text((x, y), txt, font=ImageFont.truetype(FD + fn, sz), fill=255, anchor="ms")
    T = np.array(t) / 255.0
    ys, xs = np.nonzero(T > 0.5)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max()
    u = np.zeros_like(T); u[UL[1]:UL[3] + 1, UL[0]:UL[2] + 1] = UL[4]; T = np.maximum(T, u)
    s = Image.new("L", (1080, 1920), 0); ImageDraw.Draw(s).rectangle((x0 - PAD[0], y0 - PAD[1], x1 + PAD[0], y1 + PAD[1]), fill=255)
    S = np.clip(np.array(s.filter(ImageFilter.GaussianBlur(BLUR))) / 255.0 * K, 0, 1)
    return T, S, (x0, y0, x1, y1)

def frame(T, S, op, dy):
    if dy: T = np.roll(T, dy, 0); S = np.roll(S, dy, 0)
    t = T * op; s = S * op; A = t + s * (1 - t)
    rgb = np.where(A > 0, t / np.maximum(A, 1e-6), 0) * 255
    out = np.zeros((1920, 1080, 4), np.uint8); out[..., :3] = rgb[..., None].round(); out[..., 3] = (A * 255).round()
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--name", required=True); ap.add_argument("--role", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--frames", type=int, default=100); ap.add_argument("--preview")
    a = ap.parse_args()
    T, S, bb = layers(a.name, a.role); print("text box", bb)
    if bb[0] < 60 or bb[2] > 1020: print("WARNING: text runs close to the frame edge")
    n = a.frames; tmp = tempfile.mkdtemp()
    for i in range(n):
        if i < len(CURVE): op, dy = CURVE[i]
        elif i >= n - len(OUTC): op, dy = OUTC[i - (n - len(OUTC))], 0
        else: op, dy = 1.0, 0
        Image.fromarray(frame(T, S, op, dy), "RGBA").save(f"{tmp}/f{i:04d}.png")
    if a.preview:
        bg = Image.new("RGBA", (1080, 1920), (90, 110, 90, 255)); bg.alpha_composite(Image.open(f"{tmp}/f0050.png")); bg.convert("RGB").save(a.preview)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "25", "-i", f"{tmp}/f%04d.png", "-c:v", "prores_ks", "-profile:v", "4",
                    "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", "-timecode", "00:00:00:00", a.out], check=True)
    print("wrote", a.out)
