#!/usr/bin/env python3
"""Rank footage clips in a cut by softness and make a review sheet of the worst ones
(whole frame + 100% crop at 1080x1920). The metric flags candidates; judge the sheet by eye.

  python3 qc_soft.py --project project.json --items cut.xml.items.json [--piece LONG] [--top 15] [--out soft.jpg]
"""
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_project, local_path, pieces, is_footage, grab, blur
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('--project', required=True); ap.add_argument('--items', required=True)
ap.add_argument('--piece'); ap.add_argument('--top', type=int, default=15); ap.add_argument('--out', default='soft_review.jpg')
ap.add_argument('--workers', type=int, default=4)
a = ap.parse_args()
P = load_project(a.project); fps = P.get('fps', 25)
items = json.load(open(os.path.expanduser(a.items)))
foot = [x for x in items if is_footage(x, P)]
if a.piece:
    pc = [p for p in pieces(items, P) if p['name'] == a.piece][0]
    foot = [x for x in foot if x['start'] < pc['end'] and x['end'] > pc['start']]
seen, todo = set(), []
for x in foot:
    k = (x['path'], x['i'] // 25)
    if k not in seen: seen.add(k); todo.append(x)

def score(x):
    p = local_path(P, x['path']); n = x['o'] - x['i']; r = []
    for f in (0.2, 0.5, 0.8):
        g = grab(p, (x['i'] + n * f) / fps, gray=True)
        if g is not None: r.append(blur(g[96:864, 54:486]))
    return x, (sum(r) / len(r) if r else None)

with ThreadPoolExecutor(a.workers) as ex: res = [r for r in ex.map(score, todo) if r[1] is not None]
res.sort(key=lambda r: -r[1])
for x, s in res[:a.top]: print(f"{s:.3f}  V{x['track']} {x['name']:<16} @{x['start']}-{x['end']}  src {x['i'] / fps:.1f}s")
W, H = 270, 480; tiles = res[:a.top]
sh = Image.new('RGB', (len(tiles) * (W + 486), H + 24), 'white'); d = ImageDraw.Draw(sh)
for k, (x, s) in enumerate(tiles):
    im = grab(local_path(P, x['path']), (x['i'] + (x['o'] - x['i']) * 0.5) / fps, 1080, 1920)
    if im is None: continue
    im = Image.fromarray(im); X = k * (W + 486)
    sh.paste(im.resize((W, H)), (X, 24)); sh.paste(im.crop((290, 700, 770, 1180)), (X + W + 2, 24))
    d.text((X + 2, 5), f"{x['name']} V{x['track']}@{x['start']} blur {s:.2f}", fill='black')
sh.save(a.out, quality=85); print('sheet ->', a.out)
