"""Studio44 Resolve Agent - shared Python helpers (run in the Cowork Linux shell or any machine with
ffmpeg + numpy + Pillow). Paths in Resolve are Mac paths; project.json `path_map` turns them into
paths this machine can open."""
import json, os, subprocess, urllib.parse, xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT = os.path.dirname(HERE)


def load_project(path):
    p = json.load(open(os.path.expanduser(path)))
    p['_file'] = os.path.abspath(os.path.expanduser(path))
    return p


def local_path(project, mac_path):
    """Mac path from Resolve -> path readable here, using project['path_map'] = [[mac_prefix, local_prefix], ...]."""
    if not mac_path: return mac_path
    for mac, loc in project.get('path_map', []):
        if mac_path.startswith(mac):
            return os.path.expanduser(loc) + mac_path[len(mac):]
    return mac_path


# ---------------------------------------------------------------- timeline XML (FCP7, from export_xml.lua)
def read_xml(path):
    """Every clip item: kind, track, name, start, end (exclusive), in, out (timeline frames), path (Mac)."""
    r = ET.parse(os.path.expanduser(path)).getroot()
    seq = r.find('.//sequence')
    files = {}
    for f in r.iter('file'):
        pu = f.findtext('pathurl')
        if pu: files[f.get('id')] = urllib.parse.unquote(pu.replace('file://localhost', '').replace('file://', ''))
    items = []
    for kind in ('video', 'audio'):
        node = seq.find('media/' + kind)
        if node is None: continue
        for ti, t in enumerate(node.findall('track'), 1):
            for c in t.findall('clipitem'):
                fe = c.find('file')
                items.append(dict(kind=kind, track=ti, name=c.findtext('name') or '',
                                  start=int(c.findtext('start')), end=int(c.findtext('end')),
                                  i=int(c.findtext('in')), o=int(c.findtext('out')),
                                  path=files.get(fe.get('id')) if fe is not None else None))
    return items


def is_footage(item, project):
    pre = tuple(project.get('footage_prefixes', ['IMG_', 'DSCF', 'C0', 'GX', 'DJI_']))
    return item['kind'] == 'video' and item['name'].startswith(pre)


def pieces(items, project):
    """Pieces (reels / long edit) from the end-card clips: each piece runs from the first picture after the
    previous card to the end of its own card. Override with project['pieces'] = [[name, start, end], ...]."""
    if project.get('pieces'):
        return [dict(name=n, start=a, end=b) for n, a, b in project['pieces']]
    card = project.get('card_match', 'END_')
    cards = sorted([x for x in items if x['kind'] == 'video' and x['name'].startswith(card)], key=lambda x: x['start'])
    vids = sorted([x for x in items if is_footage(x, project)], key=lambda x: x['start'])
    out, prev = [], 0
    for k, c in enumerate(cards, 1):
        first = min([v['start'] for v in vids if v['start'] >= prev] or [prev])
        out.append(dict(name=f'P{k:02d}', start=first, end=c['end'])); prev = c['end']
    if out: out[-1]['name'] = 'LONG' if (out[-1]['end'] - out[-1]['start']) > 3 * 25 * 60 else out[-1]['name']
    return out


def holes(items, a, b, project):
    overlay = set(project.get('overlay_tracks', [5])); titles = set(project.get('title_tracks', [3, 4]))
    cov = bytearray(max(b, max(x['end'] for x in items)) + 1)
    for x in items:
        if x['kind'] != 'video' or x['track'] in overlay: continue
        if x['track'] in titles and not is_footage(x, project): continue
        for f in range(max(x['start'], a), min(x['end'], b)): cov[f] = 1
    out, f = [], a
    while f < b:
        if not cov[f]:
            g = f
            while g < b and not cov[g]: g += 1
            out.append((f, g - f)); f = g
        else: f += 1
    return out


# ---------------------------------------------------------------- media
def grab(path, t, w=540, h=960, gray=False, crop=True):
    """One frame at t seconds, scaled to fill w x h. Returns uint8 array (HxW or HxWx3)."""
    vf = f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}' if crop else f'scale={w}:{h}'
    fmt = 'gray' if gray else 'rgb24'
    r = subprocess.run(['timeout', '60', 'ffmpeg', '-v', 'error', '-ss', '%.3f' % t, '-i', path, '-frames:v', '1',
                        '-vf', vf + f',format={fmt}', '-f', 'rawvideo', '-'], capture_output=True).stdout
    n = w * h * (1 if gray else 3)
    if len(r) < n: return None
    a = np.frombuffer(r[:n], np.uint8)
    return a.reshape(h, w) if gray else a.reshape(h, w, 3)


def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=r_frame_rate,avg_frame_rate,width,height,nb_frames:format=duration', '-of', 'json', path],
                       capture_output=True, text=True).stdout
    j = json.loads(r or '{}'); s = (j.get('streams') or [{}])[0]
    num, den = (s.get('r_frame_rate') or '0/1').split('/')
    return dict(fps=float(num) / float(den or 1), w=s.get('width'), h=s.get('height'),
                frames=int(s.get('nb_frames') or 0), duration=float((j.get('format') or {}).get('duration') or 0))


def blur(gray):
    """No-reference blur (Crete et al. 2007): 0 = sharp ... 1 = very blurred. ~0.22-0.28 sharp, >0.35 soft.
    Smooth or dark subjects read a little higher - always eyeball the worst ones."""
    g = gray.astype(float)
    cs = np.cumsum(np.pad(g, ((4, 4), (0, 0)), 'edge'), 0); bv = (cs[8:] - np.vstack([np.zeros((1, g.shape[1])), cs[:-9]])) / 9
    cs = np.cumsum(np.pad(g, ((0, 0), (4, 4)), 'edge'), 1); bh = (cs[:, 8:] - np.hstack([np.zeros((g.shape[0], 1)), cs[:, :-9]])) / 9
    dfv, dfh = np.abs(np.diff(g, axis=0)), np.abs(np.diff(g, axis=1))
    dbv, dbh = np.abs(np.diff(bv, axis=0)), np.abs(np.diff(bh, axis=1))
    sv, sh = dfv.sum(), dfh.sum()
    return max((sv - np.maximum(0, dfv - dbv).sum()) / max(sv, 1), (sh - np.maximum(0, dfh - dbh).sum()) / max(sh, 1))


def sheet(tiles, out, w=240, h=427, cols=8, title=None):
    """tiles: list of (PIL image or path, label). Saves a labelled JPEG contact sheet."""
    rows = (len(tiles) + cols - 1) // cols
    top = 24 if title else 0
    s = Image.new('RGB', (cols * (w + 6), top + rows * (h + 18)), 'white'); d = ImageDraw.Draw(s)
    if title: d.text((4, 5), title, fill='black')
    for k, (im, lab) in enumerate(tiles):
        if isinstance(im, str): im = Image.open(im)
        if isinstance(im, np.ndarray): im = Image.fromarray(im)
        x = (k % cols) * (w + 6); y = top + (k // cols) * (h + 18)
        s.paste(im.convert('RGB').resize((w, h)), (x, y + 18)); d.text((x + 2, y + 3), str(lab)[:40], fill='black')
    s.save(out, quality=86)
    return out
