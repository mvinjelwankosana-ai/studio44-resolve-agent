#!/usr/bin/env python3
"""Re-duck a rendered music bed after a dialogue clip moves (e.g. a talking head and its line moved
together to keep lip-sync). Only the part where the old and new ducking differ is changed; every
sample outside it stays bit-identical, so the bed can replace the old one at the same position.

  python3 bed_reduck.py --bed "Music Beds/Bed LONG (v5 sync).wav" --bed-start 14267 \
      --dialogue dialogue.json --move 17:+113:196 --out "Music Beds/Bed LONG (v7 sync).wav" --root "~/mnt/Desktop/Projects/Example/"

dialogue.json: list of {"k": 17, "start": 14267, "dur": 198, "pre": 0.52, "out": "Dialogue/K17.wav"} -
timeline start/length in frames, `pre` = handle in seconds at the head of the file (e.g. _work/mix/sync_dial.json).
--move k:shift_frames[:new_len_frames]  (repeatable)
Ducking rule (reference mix): open = speech -4 dB, duck = speech -14 dB, pauses < 1.5 s merged,
0.3 s lead / 0.45 s release, 0.3 s smoothing.
"""
import argparse, json, os, subprocess
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--bed', required=True); ap.add_argument('--bed-start', type=int, required=True)
ap.add_argument('--dialogue', required=True); ap.add_argument('--move', action='append', default=[])
ap.add_argument('--out', required=True); ap.add_argument('--root', default='')
ap.add_argument('--fps', type=float, default=25); ap.add_argument('--window', type=float, default=60.0)
ap.add_argument('--open-db', type=float, default=-20.0); ap.add_argument('--duck-db', type=float, default=-30.0)
a = ap.parse_args()
R = os.path.expanduser(a.root); SR = 48000; FPS = a.fps
T0 = a.bed_start / FPS; WIN = a.window
D = json.load(open(os.path.expanduser(a.dialogue)))
MV = {}
for m in a.move:
    p = m.split(':'); MV[int(p[0])] = (int(p[1]), int(p[2]) if len(p) > 2 else None)

def db(x): return 20 * np.log10(x + 1e-9)
def speech(d, shift=0, newlen=None):
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.6f' % d['pre'], '-t', '%.6f' % (d['dur'] / FPS),
                      '-i', R + d['out'], '-ac', '1', '-ar', '16000', '-af', 'highpass=f=200,lowpass=f=4000', '-f', 'f32le', '-'],
                      capture_output=True).stdout, np.float32)
    w = 800; n = len(x) // w; r = db(np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1)))
    on = np.convolve(r > np.median(r) - 7, np.ones(3), 'same') > 0
    st = (d['start'] + shift) / FPS; end = (d['start'] + shift + (newlen or d['dur'])) / FPS
    out, i = [], 0
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]: j += 1
            if st + i * 0.05 < end: out.append([st + i * 0.05, min(st + j * 0.05, end)])
            i = j
        else: i += 1
    return out

old, new = [], []
for d in D:
    if d['start'] / FPS > T0 + WIN + 10 or (d['start'] + d['dur']) / FPS < T0 - 10: continue
    s = speech(d); old += s
    if d['k'] in MV: new += speech(d, *MV[d['k']])
    else: new += s
def gain(sp):
    merged = []
    for x0, x1 in sorted(sp):
        if merged and x0 - merged[-1][1] < 1.5: merged[-1][1] = max(merged[-1][1], x1)
        else: merged.append([x0, x1])
    K = int(WIN * 100) + 2; g = np.zeros(K)
    for x0, x1 in merged: g[max(0, int((x0 - 0.3 - T0) * 100)):max(0, int((x1 + 0.45 - T0) * 100))] = a.duck_db - a.open_db
    k = np.ones(30) / 30; return np.convolve(np.pad(g, (15, 15), 'edge'), k, 'same')[15:-15][:K], merged
go, mo = gain(old); gn, mn = gain(new)
print('speech before', [[round(x - T0, 2), round(y - T0, 2)] for x, y in mo][:5])
print('speech after ', [[round(x - T0, 2), round(y - T0, 2)] for x, y in mn][:5])
diff = np.abs(go - gn) > 0.01
if not diff.any(): print('ducking unchanged - nothing to do'); raise SystemExit
last = np.where(diff)[0].max()
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', R + a.bed, '-f', 's32le', '-ac', '2', '-'], capture_output=True).stdout
x = np.frombuffer(raw, np.int32).reshape(-1, 2).astype(np.float64)
N = int((last / 100 + 0.5) * SR); tt = np.arange(N) / SR * 100
ratio = 10 ** ((np.interp(tt, np.arange(len(gn)), gn) - np.interp(tt, np.arange(len(go)), go)) / 20)
y = x.copy(); y[:N] *= ratio[:, None]
print('changed first %.2f s; peak %.2f dBFS' % (N / SR, 20 * np.log10(np.abs(y).max() / 2 ** 31)))
y = np.clip(np.round(y), -2 ** 31, 2 ** 31 - 1).astype(np.int32)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_s24le', R + a.out],
               input=y.tobytes(), check=True)
z = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', R + a.out, '-f', 's32le', '-ac', '2', '-'], capture_output=True).stdout, np.int32)
print('same length:', len(z) == len(raw) // 4, '| identical after the change:', bool((z[2 * (N + SR):] == np.frombuffer(raw, np.int32)[2 * (N + SR):]).all()))
