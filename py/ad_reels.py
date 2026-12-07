#!/usr/bin/env python3
"""Cut short ad reels out of an APPROVED long export (picture from the export, sound rebuilt from the
dialogue stems + a fresh, continuous music bed ducked with the reference ducking rules), end on the approved end card
plus a CTA line, normalise to -14 LUFS / -1 dBTP for social.

  python3 ad_reels.py --spec reels.json --reel 1          # builds one reel (fits the 180 s shell limit)

reels.json: {"export": path, "t0_frame": 14267, "fps": 25, "items": path to <xml>.items.json,
  "card": [first_frame, last_frame_excl, hold_at_s, hold_s], "cta": "Book your seat",
  "songs": {"LY": path, ...}, "out_dir": path,
  "reels": [{"n":1, "name": "...", "song": ["LY", offset_s], "segs": [[f0, f1, dial_on], ...]}]}
Frames are timeline frames of the source cut. Mix gains measured from the approved export: dialogue 1.414, bed 0.708.
"""
import argparse, json, os, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ap = argparse.ArgumentParser(); ap.add_argument('--spec', required=True); ap.add_argument('--reel', type=int, required=True)
ap.add_argument('--audio-only', action='store_true'); ap.add_argument('--bed-out'); a = ap.parse_args()
S = json.load(open(os.path.expanduser(a.spec))); X = lambda p: os.path.expanduser(p)
SR = 48000; FPS = S['fps']; T0 = S['t0_frame']; EXP = X(S['export'])
R = [r for r in S['reels'] if r['n'] == a.reel][0]
ROOT = X(S['root'])
SPEECH = -16.0; OPEN, DUCK, LOGO = SPEECH - 4.0, SPEECH - 14.0, SPEECH - 2.5
def db(x): return 20 * np.log10(x + 1e-9)
def dec(p, ss, dur, ch=2):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.6f' % ss, '-t', '%.6f' % dur, '-i', p, '-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(r, np.float32).reshape(-1, ch)
items = json.load(open(X(S['items'])))
K = sorted([x for x in items if x['kind'] == 'audio' and x['track'] == 1 and x['start'] >= T0], key=lambda x: x['start'])
c0, c1, hold_at, hold_s = S['card']
card_len = (c1 - c0) / FPS + hold_s
segs = R['segs']; body = sum(f1 - f0 for f0, f1, _ in segs) / FPS; total = body + card_len
N = int(round(total * SR))
# ---- dialogue
dial = np.zeros((N, 2), np.float32); speech = []; pos = 0.0
for f0, f1, on in segs:
    if on:
        for k in K:
            s, e = max(f0, k['start']), min(f1, k['end'])
            if s >= e: continue
            src = ROOT + k['path'].split(S['root_marker'])[1]
            x = dec(src, k['i'] / FPS + (s - k['start']) / FPS, (e - s) / FPS)
            fl = int(0.012 * SR); x = x.copy(); x[:fl] *= np.linspace(0, 1, fl)[:, None]; x[-fl:] *= np.linspace(1, 0, fl)[:, None]
            i0 = int(round((pos + (s - f0) / FPS) * SR)); m = min(len(x), N - i0); dial[i0:i0 + m] += x[:m]
            m1 = dec(src, k['i'] / FPS + (s - k['start']) / FPS, (e - s) / FPS, 1)[:, 0]
            y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', 'highpass=f=200,lowpass=f=4000', '-ar', '16000', '-f', 'f32le', '-'], input=m1.tobytes(), capture_output=True).stdout, np.float32)
            w = 800; n = len(y) // w
            if n < 3: continue
            r = db(np.sqrt((y[:n * w].reshape(n, w) ** 2).mean(1))); onw = np.convolve(r > np.median(r) - 7, np.ones(3), 'same') > 0
            base = pos + (s - f0) / FPS; i = 0
            while i < n:
                if onw[i]:
                    j = i
                    while j < n and onw[j]: j += 1
                    speech.append([base + i * 0.05, base + j * 0.05]); i = j
                else: i += 1
    pos += (f1 - f0) / FPS
# ---- music: one continuous song section, reference ducking rules
key, off = R['song']; m = dec(X(S['songs'][key]), off, total)
if len(m) < N: m = np.vstack([m, np.zeros((N - len(m), 2), np.float32)])
m = m[:N].copy(); w = int(0.4 * SR); n = len(m) // w
L = np.percentile(db(np.sqrt((m[:n * w].mean(1).reshape(n, w) ** 2).mean(1))), 70); m *= 10 ** ((OPEN - L) / 20)
speech.sort(); merged = []
for s, e in speech:
    if merged and s - merged[-1][1] < 1.5: merged[-1][1] = max(merged[-1][1], e)
    else: merged.append([s, e])
Kc = int(total * 100) + 2; g = np.zeros(Kc); g[int(body * 100):] = LOGO - OPEN
for s, e in merged: g[max(0, int((s - 0.3) * 100)):max(0, int((e + 0.45) * 100))] = DUCK - OPEN
k = np.ones(30) / 30; g = np.convolve(np.pad(g, (15, 15), 'edge'), k, 'same')[15:-15][:Kc]
env = 10 ** (np.interp(np.arange(N) / SR * 100, np.arange(Kc), g) / 20)
fi = int(0.25 * SR); env[:fi] *= np.linspace(0, 1, fi); fo = int(0.9 * SR); env[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
m *= env[:, None].astype(np.float32)
if a.bed_out:      # the reel's music bed alone, for the Resolve timeline (A3, same fader as the long bed)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-channel_layout', 'stereo', '-i', '-', '-af', 'aformat=sample_fmts=s32:channel_layouts=stereo', '-c:a', 'pcm_s24le', X(a.bed_out)], input=m.astype(np.float32).tobytes(), check=True)
    print('bed ->', a.bed_out, '%.3f s' % (len(m) / SR)); raise SystemExit
mix = 1.414 * dial + 0.708 * m
od = X(S['out_dir']); os.makedirs(od, exist_ok=True); tmp = tempfile.mkdtemp()
raw = tmp + '/mix.f32'; mix.astype(np.float32).tofile(raw)
# two-pass loudnorm to -14 LUFS / -1 dBTP
p1 = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(SR), '-channel_layout', 'stereo', '-i', raw, '-af', 'loudnorm=I=-14:TP=-1:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
js = json.loads(p1[p1.rfind('{'):p1.rfind('}') + 1])
af = 'loudnorm=I=-14:TP=-1:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true,aresample=48000,aformat=sample_fmts=s32:channel_layouts=stereo' % (js['input_i'], js['input_tp'], js['input_lra'], js['input_thresh'], js['target_offset'])
wav = tmp + '/mix.wav'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-channel_layout', 'stereo', '-i', raw, '-af', af, '-c:a', 'pcm_s24le', wav], check=True)
print('speech regions', len(merged), 'body %.2f s total %.2f s' % (body, total), 'input loudness', js['input_i'])
if a.audio_only:
    subprocess.run(['cp', wav, od + '/' + R['name'] + '.wav']); raise SystemExit
# ---- CTA overlay
cta = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0)); d = ImageDraw.Draw(cta)
ft = ImageFont.truetype(X(S['font']), S.get('cta_size', 64))
d.text((540, S.get('cta_y', 1345)), S['cta'], font=ft, fill=(255, 255, 255, 255), anchor='ms')
cta.save(tmp + '/cta.png')
# ---- picture
args = ['ffmpeg', '-v', 'error', '-y']; fc = []; ins = 0
for f0, f1, _ in segs:
    args += ['-ss', '%.4f' % ((f0 - T0) / FPS), '-t', '%.4f' % ((f1 - f0 + 2) / FPS), '-i', EXP]
    fc.append('[%d:v]trim=end_frame=%d,setpts=PTS-STARTPTS,fps=%d[v%d]' % (ins, f1 - f0, FPS, ins)); ins += 1
ca = (c0 - T0) / FPS
args += ['-ss', '%.4f' % (ca), '-t', '%.4f' % ((c1 - c0 + 2) / FPS), '-i', EXP]; ci = ins; ins += 1
args += ['-loop', '1', '-i', tmp + '/cta.png']; li = ins; ins += 1
args += ['-i', wav]; ai = ins
hf = int(round((hold_at - ca) * FPS))
fc.append('[%d:v]trim=end_frame=%d,setpts=PTS-STARTPTS,fps=%d,split[ca][cb]' % (ci, c1 - c0, FPS))
fc.append('[ca]trim=end_frame=%d,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=%.3f[cA]' % (hf, hold_s))
fc.append('[cb]trim=start_frame=%d,setpts=PTS-STARTPTS[cB]' % hf)
fc.append('[cA][cB]concat=n=2:v=1:a=0[card0]')
ctain = S.get('cta_in', 0.8)
fc.append('[%d:v]format=rgba,trim=duration=%.3f,setpts=PTS-STARTPTS,fade=t=in:st=%.2f:d=0.5:alpha=1,fade=t=out:st=%.3f:d=0.7:alpha=1[ctav]' % (li, card_len, ctain, card_len - 0.75))
fc.append('[card0][ctav]overlay=0:0:format=auto,format=yuv420p[card]')
fc.append(''.join('[v%d]' % i for i in range(len(segs))) + '[card]concat=n=%d:v=1:a=0,format=yuv420p[vout]' % (len(segs) + 1))
out = od + '/' + R['name'] + '.mp4'
args += ['-filter_complex', ';'.join(fc), '-map', '[vout]', '-map', '%d:a' % ai, '-c:v', 'libx264', '-preset', 'fast', '-crf', '15',
         '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-g', str(FPS * 2), '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
         '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-shortest', '-movflags', '+faststart', out]
subprocess.run(args, check=True)
print('wrote', out)
