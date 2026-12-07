#!/usr/bin/env python3
"""Labelled contact sheet from stills (e.g. the PNGs qc_stills.lua exports).

  python3 contact_sheet.py --out check.jpg --cols 10 "v7_14300.png=Open: drive + title" "v7_14470.png=Guest + logo" ...
  python3 contact_sheet.py --out check.jpg --glob "~/mnt/Downloads/qc/v7_*.png"
"""
import argparse, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import sheet

ap = argparse.ArgumentParser(); ap.add_argument('pairs', nargs='*'); ap.add_argument('--glob')
ap.add_argument('--out', required=True); ap.add_argument('--cols', type=int, default=10); ap.add_argument('--title')
a = ap.parse_args()
tiles = []
if a.glob:
    for f in sorted(glob.glob(os.path.expanduser(a.glob)), key=lambda f: (len(f), f)): tiles.append((f, os.path.basename(f)[:-4]))
for p in a.pairs:
    f, _, lab = p.partition('='); tiles.append((os.path.expanduser(f), lab or os.path.basename(f)))
print(sheet(tiles, a.out, cols=a.cols, title=a.title))
