#!/usr/bin/env python3
"""Find the slow-motion / high-frame-rate phone clips in a folder and make a keyframe strip of each,
labelled in seconds, for choosing windows. iPhone slo-mo arrives either at 120/240 fps or, when
exported from Photos, as 30 fps .mov files with the slow motion baked in (the reference project).

  python3 find_slomo.py "~/mnt/Desktop/Projects/Example/Phone " [--timeline-fps 25] [--out strips/]
"""
import argparse, glob, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import probe
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser(); ap.add_argument('folder'); ap.add_argument('--timeline-fps', type=float, default=25)
ap.add_argument('--out', default='slomo_strips'); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
fs = sorted(glob.glob(os.path.join(os.path.expanduser(a.folder), '*.[mM][oO][vV]')) + glob.glob(os.path.join(os.path.expanduser(a.folder), '*.mp4')))
cands = []
for f in fs:
    p = probe(f)
    if p['fps'] and abs(p['fps'] - a.timeline_fps) > 0.5:
        cands.append((f, p)); print(f"{os.path.basename(f):<16} {p['fps']:.2f} fps  {p['duration']:.1f}s  {p['w']}x{p['h']}")
for f, p in cands:
    tmp = os.path.join(a.out, '_k'); os.makedirs(tmp, exist_ok=True)
    for old in glob.glob(tmp + '/*.png'): os.remove(old)
    subprocess.run(['timeout', '170', 'ffmpeg', '-v', 'error', '-skip_frame', 'nokey', '-i', f, '-vf', 'scale=120:213',
                    '-vsync', 'vfr', '-frame_pts', '1', '-y', tmp + '/%08d.png'])
    ks = sorted(glob.glob(tmp + '/*.png'))[::2]
    s = Image.new('RGB', (max(1, len(ks)) * 120, 227), 'white'); d = ImageDraw.Draw(s)
    for k, im in enumerate(ks):
        t = int(os.path.basename(im)[:-4]) / (p['fps'] or 30)
        s.paste(Image.open(im), (k * 120, 14)); d.text((k * 120 + 2, 1), '%.1f' % t, fill='black')
    out = os.path.join(a.out, os.path.basename(f) + '.jpg'); s.save(out, quality=80); print('strip ->', out)
