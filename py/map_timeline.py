#!/usr/bin/env python3
"""Map a cut from its FCP7 XML: pieces, black holes, repeated shots, long stretches without cutaways.
Writes <xml>.items.json for the other tools.

  python3 map_timeline.py --project project.json --xml ~/mnt/Downloads/cut_v7.xml [--piece LONG] [--gap 8]
"""
import argparse, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_project, read_xml, pieces, holes, is_footage

ap = argparse.ArgumentParser()
ap.add_argument('--project', required=True); ap.add_argument('--xml', required=True)
ap.add_argument('--piece', help='only report this piece (name from the list)')
ap.add_argument('--gap', type=float, default=8.0, help='flag A-roll stretches longer than this many seconds with no cutaway')
a = ap.parse_args()
P = load_project(a.project); fps = P.get('fps', 25)
items = read_xml(a.xml)
out = os.path.expanduser(a.xml) + '.items.json'; json.dump(items, open(out, 'w'))
PC = pieces(items, P)
print(f'{len(items)} items -> {out}')
print('PIECES: ' + ', '.join(f"{p['name']} {p['start']}-{p['end']} ({(p['end'] - p['start']) / fps:.1f}s)" for p in PC))
A_TRACK, B_TRACK = P.get('aroll_track', 1), P.get('cutaway_track', 2)
for p in PC:
    if a.piece and p['name'] != a.piece: continue
    inside = [x for x in items if x['start'] < p['end'] and x['end'] > p['start']]
    foot = [x for x in inside if is_footage(x, P)]
    print(f"\n== {p['name']}  {p['start']}-{p['end']}  footage clips {len(foot)}")
    short = [h for h in holes(items, p['start'], p['end'], P) if h[1] <= 3]
    print('  black holes (<=3 fr):', short or 'none')
    # repeated shots: same file, overlapping source seconds (in/out are timeline-rate frames)
    by = collections.defaultdict(list)
    for x in foot: by[x['path'] or x['name']].append(x)
    reps = []
    for path, xs in by.items():
        xs = sorted(xs, key=lambda x: x['start'])
        for i in range(len(xs)):
            for j in range(i + 1, len(xs)):
                a0, a1 = xs[i]['i'] / fps, xs[i]['o'] / fps; b0, b1 = xs[j]['i'] / fps, xs[j]['o'] / fps
                ov = min(a1, b1) - max(a0, b0)
                if ov > 0.3 or (xs[i]['track'] == B_TRACK and xs[j]['track'] == B_TRACK and abs(a0 - b0) < 6):
                    reps.append((xs[i]['name'], xs[i]['track'], xs[i]['start'], xs[j]['track'], xs[j]['start'], round(max(ov, 0), 1)))
    print('  repeated shots (first use -> repeat):', 'none' if not reps else '')
    for r in reps: print(f'    {r[0]}: V{r[1]}@{r[2]} -> V{r[3]}@{r[4]}  overlap {r[5]}s')
    # long A-roll stretches with no cutaway on top
    cut = sorted([(x['start'], x['end']) for x in inside if x['kind'] == 'video' and x['track'] >= B_TRACK and is_footage(x, P)])
    for x in sorted([x for x in foot if x['track'] == A_TRACK], key=lambda x: x['start']):
        t, gaps = x['start'], []
        for s, e in cut:
            if e <= x['start'] or s >= x['end']: continue
            if s - t > a.gap * fps: gaps.append((t, s))
            t = max(t, e)
        if x['end'] - t > a.gap * fps: gaps.append((t, x['end']))
        for g0, g1 in gaps: print(f"  no cutaway {g0}-{g1} ({(g1 - g0) / fps:.1f}s) over {x['name']}")
