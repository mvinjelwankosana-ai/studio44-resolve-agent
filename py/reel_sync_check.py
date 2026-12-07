#!/usr/bin/env python3
"""Frame-exact check that each segment of an ad reel shows the right frames of the source export
(decodes by frame index, no seeking). Prints the best offset per segment: 0 = exact.
  python3 reel_sync_check.py --spec ../projects/example/ad_reels.json --reel 2"""
import argparse, json, os, subprocess, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('--spec', required=True); ap.add_argument('--reel', type=int, required=True); a = ap.parse_args()
S = json.load(open(os.path.expanduser(a.spec))); X = os.path.expanduser
R = [r for r in S['reels'] if r['n'] == a.reel][0]; T0 = S['t0_frame']
out = X(S['out_dir']) + '/' + R['name'] + '.mp4'
def frames(p, a0, b0):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-vf', "select='between(n\\,%d\\,%d)',scale=36:64,format=gray" % (a0, b0), '-vsync', '0', '-f', 'rawvideo', '-'], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, 64, 36).astype(float)
segs = []
for f0, f1, d in R['segs']:            # contiguous pieces (e.g. a dialogue on/off split) are one picture run
    if segs and segs[-1][1] == f0: segs[-1][1] = f1
    else: segs.append([f0, f1, d])
rng = [(max(0, f0 - T0 - 3), f1 - T0 + 2) for f0, f1, _ in segs]
sel = '+'.join('between(n\\,%d\\,%d)' % ab for ab in rng)
lim = (max(b for _, b in rng) + 5) / S['fps']
r = subprocess.run(['ffmpeg', '-v', 'error', '-threads', '4', '-t', '%.3f' % lim, '-i', X(S['export']), '-vf', "select='%s',scale=36:64,format=gray" % sel, '-vsync', '0', '-f', 'rawvideo', '-'], capture_output=True).stdout
EA = np.frombuffer(r, np.uint8).reshape(-1, 64, 36).astype(float)
pos = 0; ok = True; ei = 0
for (f0, f1, _), (lo, hi) in zip(segs, rng):
    n = f1 - f0; pad = (f0 - T0) - lo; Rr = frames(out, pos, pos + n - 1); E = EA[ei:ei + hi - lo + 1]; ei += hi - lo + 1
    res = [(round(float(np.abs(E[pad + o:pad + o + len(Rr)] - Rr).mean()), 2), o) for o in range(-pad, 3) if len(E[pad + o:pad + o + len(Rr)]) == len(Rr)]
    best = min(res); ok &= best[1] == 0 and best[0] < 1.0
    print('segment %d-%d -> reel frames %d-%d: best offset %+d (diff %.2f)' % (f0, f1, pos, pos + n, best[1], best[0])); pos += n
print('SYNC', 'OK' if ok else 'PROBLEM')
