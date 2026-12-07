#!/usr/bin/env python3
"""Integrated loudness and true peak of rendered pieces (exports or audio-only renders).

  python3 loudness.py exports/*.mp4 [--target -16] [--tp -1]
"""
import argparse, glob, os, re, subprocess

ap = argparse.ArgumentParser(); ap.add_argument('files', nargs='+')
ap.add_argument('--target', type=float, default=-16.0); ap.add_argument('--tp', type=float, default=-1.0)
a = ap.parse_args()
fs = []
for f in a.files: fs += sorted(glob.glob(os.path.expanduser(f))) or [f]
for f in fs:
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    I = re.findall(r'I:\s+(-?[\d.]+) LUFS', r); TP = re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)
    i = float(I[-1]) if I else float('nan'); tp = float(TP[-1]) if TP else float('nan')
    flag = ('OK' if abs(i - a.target) <= 1.0 and tp <= a.tp else 'CHECK')
    print(f'{os.path.basename(f):<50} {i:6.1f} LUFS  TP {tp:5.1f} dBTP  {flag}')
