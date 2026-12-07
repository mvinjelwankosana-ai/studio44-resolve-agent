#!/usr/bin/env python3
"""Solve a node-1 CDL for a shot from a few frames, and print it ready for a job file.

  python3 cdl_solve.py --preset phone  "/path/IMG_9700.mov@1.5,3,4.5"  [--preview out.jpg]
  python3 cdl_solve.py --preset fuji   "/path/DSCF0093.MOV@6.5,8,9.3"
  python3 cdl_solve.py --tm 0.42 --tb 0.03 --tw 0.93 --sat 1.15 "/path/clip.mov@2,3"

Solver: white balance toward a warm neutral (from near-grey pixels), 1st percentile -> black target,
99.3rd percentile -> white target, power so the median lands on the mid target, then saturation.
Presets (from a reference grade): phone mid = source median clamped to 0.36-0.50, sat 1.06;
fuji mid 0.42, sat 1.15. Always confirm in Resolve with qc_stills.lua.
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import grab
from PIL import Image

W = np.array([0.2126, 0.7152, 0.0722]); PN = np.array([1.02, 1.0, 0.96])

def solve(xs, tm, tb=0.03, tw=0.93, sat=1.06, wb=0.8):
    P = np.concatenate([x.reshape(-1, 3) for x in xs]); y = P @ W
    ch = P.max(1) - P.min(1); neu = (y > 0.2) & (y < 0.9) & (ch < 0.16 * np.maximum(y, 0.2)) & (P.max(1) < 0.98)
    g = np.ones(3)
    if neu.sum() > 500:
        m = P[neu].mean(0); g = (PN / (m / m[1])) ** wb; g = np.clip(g / g[1], 0.9, 1.1)
    p1, p50, p99 = np.percentile(y, [1, 50, 99.3])
    sl = float(np.clip((tw - tb) / max(p99 - p1, 0.15), 0.7, 1.8)); of = tb - p1 * sl
    m = np.clip(p50 * sl + of, 0.02, 0.98); pw = float(np.clip(np.log(tm) / np.log(m), 0.55, 1.45))
    return dict(slope=(g * sl).round(4).tolist(), offset=[round(float(of), 4)] * 3, power=[round(pw, 4)] * 3, sat=sat)

def apply(x, c):
    y = np.clip(x * np.array(c['slope']) + np.array(c['offset']), 0, 1) ** np.array(c['power'])
    l = (y @ W)[..., None]; return np.clip(l + c['sat'] * (y - l), 0, 1)

def lua(c):
    f = lambda v: ' '.join('%.4f' % u for u in v)
    return '{ "%s", "%s", "%s", "%.3f" }' % (f(c['slope']), f(c['offset']), f(c['power']), c['sat'])

ap = argparse.ArgumentParser()
ap.add_argument('shots', nargs='+', help='path@t1,t2,...')
ap.add_argument('--preset', choices=['phone', 'fuji'], default='phone')
ap.add_argument('--tm', type=float); ap.add_argument('--tb', type=float, default=0.03)
ap.add_argument('--tw', type=float, default=0.93); ap.add_argument('--sat', type=float)
ap.add_argument('--preview')
a = ap.parse_args()
tiles = []
for s in a.shots:
    path, ts = s.rsplit('@', 1)
    xs = [grab(os.path.expanduser(path), float(t), 360, 640) for t in ts.split(',')]
    xs = [x.astype(np.float32) / 255 for x in xs if x is not None]
    y = np.concatenate([x.reshape(-1, 3) for x in xs]) @ W; p50 = float(np.median(y))
    if a.tm: tm = a.tm
    elif a.preset == 'phone': tm = float(np.clip(p50, 0.36, 0.50))
    else: tm = 0.42
    sat = a.sat if a.sat else (1.06 if a.preset == 'phone' else 1.15)
    c = solve(xs, tm, a.tb, a.tw, sat)
    print(os.path.basename(path), ts, '->', lua(c))
    tiles.append((xs[len(xs) // 2], apply(xs[len(xs) // 2], c), os.path.basename(path)))
if a.preview:
    sh = Image.new('RGB', (len(tiles) * 370, 330), 'black')
    for i, (x, g, n) in enumerate(tiles):
        sh.paste(Image.fromarray((x * 255).astype('uint8')).resize((180, 320)), (i * 370, 5))
        sh.paste(Image.fromarray((g * 255).astype('uint8')).resize((180, 320)), (i * 370 + 185, 5))
    sh.save(a.preview, quality=85); print('preview ->', a.preview)
