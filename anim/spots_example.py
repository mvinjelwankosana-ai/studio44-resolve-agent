"""Example spots file. Copy next to a project, edit, then:
  python3 explainer.py --spots spots_example.py --preview stat_card --at 3 --out preview.jpg
  python3 explainer.py --spots spots_example.py --out "/path/Animations" --suffix _v1
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from explainer import *          # Ctx text/line/dot helpers, fonts SERIF/SERIF_M/ITAL/SANS/SANS_B, WHITE/GOLD/ROSE

def kicker(c, x, y, s, t, t0, size=26):
    a = fade(t, t0); c.text(x, y, s, SANS_B, size, GOLD, a, track=7, rise=rise(a))

def stat_card(c, t):              # small heading, big number counting up, gold rule, line under it
    cx = 540
    kicker(c, cx, 120, "THE FIRST & ONLY", t, 0.0)
    a = fade(t, 0.25, 0.7); n = int(round(100 * ease_out((t - 0.25) / 1.1))) if t > 0.25 else 0
    c.text(cx, 245, f"{n}%", SERIF, 150, WHITE, a, track=2, rise=rise(a, 26))
    c.line(cx - 130, 335, cx + 130, 335, prog(t, 1.0, 0.8), GOLD, 1, 3)
    a2 = fade(t, 1.2); c.text(cx, 390, "CLIENT SATISFACTION", SANS_B, 36, WHITE, a2, track=6, rise=rise(a2))

def place_pin(name, sub):         # location pin + name, for a stop on a tour
    def fn(c, t, x=540, y=200):
        p = ease_out(t / 0.5)
        c.line(x, y + 20, x, y + 20 + 70 * p, 1, GOLD, 0.9, 2); c.dot(x, y, 14 * p, GOLD, p)
        a = fade(t, 0.25); c.text(x, y - 90, name, SERIF, 72, WHITE, a, track=1, rise=rise(a))
        a2 = fade(t, 0.5); c.text(x, y - 38, sub, SANS_B, 26, WHITE, a2, track=6, rise=rise(a2))
    return fn

SPOTS = {
    "stat_card": (5.0, stat_card),
    "pin_venue": (3.8, place_pin("The Venue", "CAPE TOWN · FIRST STOP")),
    "client_logo": (6.8, logo_fn("~/mnt/Desktop/logo/client_logo_white.png")),
}
CENTRE = {"client_logo": 1420}      # logo sits lower (on the chest) so it never covers a talking mouth
