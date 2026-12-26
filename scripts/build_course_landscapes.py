#!/usr/bin/env python3
"""Draw the landscapes of the wide course screen (course-landscape.js).

One lesson is one painting. Each scene is written in four looks of the same
drawing: `day`/`night` are the painted ones, `ink`/`nightink` the unpainted
ones that show through until the learner passes a part. The course screen lays
the first over the second, so the shapes must stay identical.

Usage: python3 scripts/build_course_landscapes.py --write | --check
"""
import math
import random
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "app/static/assets/landscape"

W, H = 1336, 790
PAL={
 'day':dict(sky=['#F2D79E','#F9EBCB','#FDF6E6'],sun='#E04A40',far=['#A8CCCB','#C6DDD0'],
   blue=['#14506B','#1E6F8A','#3A95A0','#79BDB0','#BFDDBE','#EBDCA8'],
   green=['#17573F','#23805C','#4BA47A','#8CC69A','#CBE0B0','#F0DFAE'],
   gold='#F3D58C',mist='#FDF6E6',water=['#BFDCD3','#E3EBD8'],wave='#7FB3AE',trunk='#4A3222',pine=['#0F4A3A','#1C6B50'],leaf=['#E04A40','#B23530'],path='#FFF8E8',edge='#D9A441',wall='#FFF4DC',roof='#B23530',pil='#7A2A22',bird='#4A3222'),
 'ink':dict(sky=['#FDF9F0','#FDF9F0','#FDF9F0'],sun='#F3EADA',far=['#F7F1E5','#F9F4EA'],
   blue=['#F1E9DA','#F4EDE0','#F6F0E5','#F8F3E9','#FAF6EE','#FCF8F1'],green=['#EFE7D7','#F2EBDD','#F5EFE3','#F8F2E8','#FAF5ED','#FCF8F1'],
   gold='#C6B897',mist='#FDF9F0',water=['#FBF6EC','#FDF9F0'],wave='#DDD2BD',trunk='#C9BCA2',pine=['#E9E0CD','#EDE5D5'],leaf=['#EFE6D5','#E9DFCB'],path='#FFFFFF',edge='#CFC2A8',wall='#FFFFFF',roof='#E9DFCB',pil='#D3C7AF',bird='#C9BCA2'),
 'night':dict(sky=['#00263D','#06405C','#0D5B77'],sun='#FFDB82',far=['#0C506C','#0B5A76'],
   blue=['#8FE3F7','#3FB9D8','#1C8FB3','#12708F','#0D5975','#094A64'],green=['#8AEFC0','#48C79A','#219A84','#147A74','#0F6069','#0A4E62'],
   gold='#BFEFFC',mist='#0B4C66',water=['#063A54','#0A4761'],wave='#2E9DBF',trunk='#04212F',pine=['#062F3F','#0A4354'],leaf=['#F4C95D','#D9A52E'],path='#D7F4FC',edge='#20BCEB',wall='#E9F9FE',roof='#0E3A52',pil='#04212F',bird='#D7F4FC'),
 'nightink':dict(sky=['#002F49','#002F49','#002F49'],sun='#0B4059',far=['#03354F','#03354F'],
   blue=['#073F5A','#063B55','#053851','#04354E','#03334C','#02314A'],green=['#083F59','#063B55','#053851','#04354E','#03334C','#02314A'],
   gold='#17617D',mist='#002F49',water=['#03344E','#002F49'],wave='#125069',trunk='#17617D',pine=['#0A4660','#0A4660'],leaf=['#0D4F6A','#0D4F6A'],path='#0B4C66',edge='#2B7C98',wall='#0B4C66',roof='#0D5672',pil='#17617D',bird='#17617D')}
def f(v):
    out = ('%.1f' % v).rstrip('0').rstrip('.')
    return {'-0': '0', '': '0'}.get(out, out).replace('-0.', '-.') if out.startswith('-') else (out[1:] if out.startswith('0.') else out)

def smooth(p, close=''):
    """A soft line through the points; relative numbers keep the file small."""
    at = [round(p[0][0], 1), round(p[0][1], 1)]
    d = f'M{f(at[0])} {f(at[1])}c'
    parts = []
    for i in range(len(p) - 1):
        a = p[max(i - 1, 0)]; b = p[i]; c = p[i + 1]; e = p[min(i + 2, len(p) - 1)]
        end = [round(c[0], 1), round(c[1], 1)]
        xs = [b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6, end[0], end[1]]
        parts.append(' '.join(f(v - at[k % 2]) for k, v in enumerate(xs)))
        at = end
    return (d + ' '.join(parts)).replace(' -', '-') + close


def mountain(o,P,fam,cx,base,w,h,seed,bands=6,line=1):
    r=random.Random(seed); sh=[(0,1,.23+.05*r.random())]
    for s in (-1,1):
        n=r.choice([1,2])
        for k in range(n): sh.append((s*(.26+.2*k+.06*r.random()),(.66-.24*k)*(.85+.3*r.random()),.11+.04*r.random()))
    def prof(t):
        v=0
        for c,a,sg in sh: v=max(v,a*math.exp(-(abs((t-c)/sg)**1.75)))
        s=sum((a*math.exp(-(abs((t-c)/sg)**1.75)))**5 for c,a,sg in sh)**(1/5)
        return s*max(0,1-abs(t)**6)
    N=26
    for k in range(bands):
        sc=1-k*(.80/bands); ww=1-.02*k; ph=.022*k*(1 if seed%2 else -1)
        pts=[]
        for i in range(N+1):
            t=-1+2*i/N
            y=prof(t*ww+ph*.6)*h*sc*(1+.012*k*math.sin(t*9+seed+k))
            pts.append((cx+t*w/2,base-y))
        o.append(f'<path d="{smooth(pts)}Z" fill="{P[fam][min(k,5)]}"/>')
        if line and k<bands-1: o.append(f'<path d="{smooth(pts)}" fill="none" stroke="{P["gold"]}" stroke-width="{1.5 if k==0 else 1}" opacity="{.95 if k==0 else .55}"/>')
def far(o,P,y,amp,c,seed):
    r=random.Random(seed);pts=[(x,y-amp*(.35+.65*abs(math.sin(x/113+seed)*math.cos(x/271+seed*2)))) for x in range(-40,W+80,44)]
    o.append(f'<path d="{smooth(pts)}V{H}H-40Z" fill="{P["far"][c]}"/>')
def ground(o,P,y,amp,seed,c,op=1):
    pts=[(x,y+amp*math.sin(x/97+seed)*math.cos(x/211+seed*1.7)) for x in range(-40,W+80,40)]
    o.append(f'<path d="{smooth(pts)}V{H}H-40Z" fill="{c}"/><path d="{smooth(pts)}" fill="none" stroke="{P["gold"]}" stroke-width="1.2" opacity=".6"/>')
def cloud(o,P,x,y,s,flip=1):
    # auspicious cloud with curls
    d="M-120 0C-140 0 -140 -20 -120 -20H-84C-92 -44 -58 -58 -42 -40C-34 -72 18 -74 26 -42C44 -58 74 -44 66 -20H118C138 -20 138 0 118 0Z"
    o.append(f'<g transform="translate({x} {y}) scale({s*flip} {s})"><path d="{d}" fill="{P["mist"]}"/><path d="M-60 -20C-46 -18 -40 -34 -53 -36C-62 -37 -65 -26 -57 -25M-12 -20C16 -16 24 -46 2 -51C-16 -54 -22 -32 -7 -30C2 -29 4 -40 -4 -41M48 -20C36 -20 34 -34 45 -35C53 -36 55 -26 48 -26M-104 -9H-30M20 -9H96" fill="none" stroke="{P["edge"]}" stroke-width="1.7" stroke-linecap="round" opacity=".6"/></g>')
def pine(o,P,x,y,s,flip=1):
    o.append(f'<g transform="translate({x} {y}) scale({s*flip} {s})"><path d="M0 0C-3 -22 5 -34 -2 -54C-6 -66 2 -78 8 -88" fill="none" stroke="{P["trunk"]}" stroke-width="5.5" stroke-linecap="round"/><path d="M1 -40C12 -44 20 -44 28 -50M-2 -56C-12 -60 -18 -60 -25 -65" fill="none" stroke="{P["trunk"]}" stroke-width="3" stroke-linecap="round"/>')
    for (cx,cy,w) in [(30,-54,24),(-27,-70,22),(10,-93,30),(34,-76,17)]:
        o.append(f'<path d="M{cx-w} {cy}C{cx-w} {cy-9} {cx-w*.5} {cy-13} {cx-w*.2} {cy-11}C{cx} {cy-19} {cx+w*.5} {cy-16} {cx+w*.5} {cy-10}C{cx+w} {cy-11} {cx+w*1.1} {cy} {cx+w*.9} {cy+1}Z" fill="{P["pine"][1]}"/><path d="M{cx-w} {cy}C{cx-w*.4} {cy-6} {cx+w*.5} {cy-6} {cx+w*.9} {cy+1}Z" fill="{P["pine"][0]}"/>')
    o.append('</g>')
def maple(o,P,x,y,s):
    r=random.Random(int(x));o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M0 0C1 -16 -3 -24 0 -38M0 -22L10 -34M-1 -18L-11 -31" fill="none" stroke="{P["trunk"]}" stroke-width="3.4" stroke-linecap="round"/>')
    for cx,cy,q,c in [(-13,-36,11,1),(13,-38,12,1),(0,-46,14,0),(-7,-52,9,0),(9,-54,8,0),(-17,-41,6,0),(20,-43,6,0)]: o.append(f'<circle cx="{cx}" cy="{cy}" r="{q}" fill="{P["leaf"][c]}"/>')
    o.append('</g>')
def pagoda(o,P,x,y,s,n=3):
    o.append(f'<g transform="translate({x} {y}) scale({s})">')
    yy=0
    o.append(f'<rect x="-46" y="-8" width="92" height="9" rx="2" fill="{P["wall"]}"/><path d="M-46 -8H46" stroke="{P["edge"]}" stroke-width="1.5"/>');yy=-8
    for k in range(n):
        w=34-7*k;h=26-2*k
        o.append(f'<rect x="{-w}" y="{yy-h}" width="{2*w}" height="{h}" fill="{P["wall"]}"/>')
        for q in (-1,-.36,.36,1): o.append(f'<rect x="{f(q*(w-2)-1.6)}" y="{yy-h}" width="3.2" height="{h}" fill="{P["pil"]}"/>')
        yy-=h; a=w+17
        o.append(f'<path d="M{-a} {yy+5}C{-a+10} {yy+2} {-w*.8:.1f} {yy-6} {-w*.62:.1f} {yy-14}H{w*.62:.1f}C{w*.8:.1f} {yy-6} {a-10} {yy+2} {a} {yy+5}C{a-14} {yy+7} {-a+14} {yy+7} {-a} {yy+5}Z" fill="{P["roof"]}"/><path d="M{-a} {yy+5}C{-a+14} {yy+7} {a-14} {yy+7} {a} {yy+5}" fill="none" stroke="{P["gold"]}" stroke-width="1.8"/>')
        yy-=14
    o.append(f'<path d="M0 {yy-18}V{yy}" stroke="{P["edge"]}" stroke-width="3" stroke-linecap="round"/><circle cx="0" cy="{yy-9}" r="4" fill="{P["edge"]}"/></g>')
def crane(o,P,x,y,s):
    o.append(f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke="{P["bird"]}" stroke-width="2.4" stroke-linecap="round"><path d="M-20 -9C-12 -13 -5 -8 0 0C6 -10 15 -13 24 -8M0 0L14 5"/></g>')
def boat(o,P,x,y,s):
    o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M-46 0C-28 14 26 14 48 -4C34 6 -26 8 -46 0Z" fill="{P["trunk"]}"/><path d="M-16 3C-16 -14 16 -14 16 3Z" fill="{P["leaf"][1]}"/><path d="M-16 3C-16 -14 16 -14 16 3" fill="none" stroke="{P["gold"]}" stroke-width="1.4"/><path d="M30 0L46 -40" stroke="{P["trunk"]}" stroke-width="2"/><path d="M-58 14H-10M4 18H58M-30 23H24" stroke="{P["wave"]}" stroke-width="1.6" stroke-linecap="round"/></g>')
def water(o,P,y):
    sh=[(x,y+7*math.sin(x/83)+4*math.sin(x/37)) for x in range(-40,W+80,30)]
    o.append(f'<path d="{smooth(sh)}V{H+20}H-40Z" fill="url(#w)"/><path d="{smooth(sh)}" fill="none" stroke="{P["edge"]}" stroke-width="1.6" opacity=".45"/>')
    r=random.Random(5)
    for i in range(46):
        x=r.random()*W; yy=y+12+r.random()*(H-y-14); L=16+r.random()*44
        o.append(f'<path d="M{f(x)} {f(yy)}q{f(L/4)} -5 {f(L/2)} 0t{f(L/2)} 0" fill="none" stroke="{P["wave"]}" stroke-width="1.4" stroke-linecap="round" opacity="{f(.35+.4*r.random())}"/>')

# ---- landmarks -------------------------------------------------------------
def tower(o, P, x, y, s):
    """A watchtower of the Great Wall."""
    o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M-30 0L-25 -56H25L30 0Z" fill="{P["wall"]}"/><path d="M-31 -56H31V-68H-31Z" fill="{P["wall"]}"/>')
    o.append(f'<path d="M-31 -68v-9h9v9M-13 -68v-9h9v9M4 -68v-9h9v9M22 -68v-9h9v9" fill="{P["wall"]}" stroke="{P["edge"]}" stroke-width="1.4"/><path d="M-31 -56H31M-31 -68H31M-28 -24H28" stroke="{P["edge"]}" stroke-width="1.6"/>')
    for q in (-14, 0, 14):
        o.append(f'<path d="M{q-4} -34v-8a4 4 0 0 1 8 0v8Z" fill="{P["pil"]}"/>')
    o.append(f'<path d="M-7 0v-12a7 7 0 0 1 14 0V0Z" fill="{P["pil"]}"/></g>')


def wall(o, P, pts, h=20):
    """The wall itself along a ridge, with battlements."""
    d = smooth(pts)
    o.append(f'<path d="{d}" fill="none" stroke="{P["edge"]}" stroke-width="{h+3}" stroke-linejoin="round"/><path d="{d}" fill="none" stroke="{P["wall"]}" stroke-width="{h}" stroke-linejoin="round"/>')
    o.append(f'<path d="{d}" fill="none" stroke="{P["edge"]}" stroke-width="{h-9}" stroke-dasharray="1.4 11" opacity=".55"/>')
    up = smooth([(x, y - h / 2 - 3) for x, y in pts])
    o.append(f'<path d="{up}" fill="none" stroke="{P["edge"]}" stroke-width="8" stroke-dasharray="8 7"/><path d="{up}" fill="none" stroke="{P["wall"]}" stroke-width="5.6" stroke-dasharray="6 9" stroke-dashoffset="-1"/>')


def pavilion(o, P, x, y, s):
    o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M-52 0H52V-9H-52Z" fill="{P["wall"]}"/><path d="M-52 -9H52" stroke="{P["edge"]}" stroke-width="1.6"/>')
    for q in (-38, -14, 14, 38):
        o.append(f'<path d="M{q-2.5} -9h5v-46h-5Z" fill="{P["roof"]}"/>')
    o.append(f'<path d="M-38 -24H38" stroke="{P["pil"]}" stroke-width="2"/><path d="M-74 -46C-56 -52 -34 -64 -24 -78H24C34 -64 56 -52 74 -46C52 -44 -52 -44 -74 -46Z" fill="{P["roof"]}"/><path d="M-74 -46C-52 -44 52 -44 74 -46M-24 -78H24" fill="none" stroke="{P["gold"]}" stroke-width="2"/>')
    o.append(f'<path d="M-40 -78C-26 -84 -12 -94 0 -112C12 -94 26 -84 40 -78Z" fill="{P["roof"]}"/><path d="M-40 -78C-26 -84 -12 -94 0 -112C12 -94 26 -84 40 -78" fill="none" stroke="{P["gold"]}" stroke-width="2"/><circle cx="0" cy="-116" r="5" fill="{P["edge"]}"/></g>')


def bridge(o, P, x, y, s):
    """A moon bridge and its reflection."""
    o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M-120 0C-84 -10 -52 -58 0 -58C52 -58 84 -10 120 0H44C42 -26 24 -40 0 -40C-24 -40 -42 -26 -44 0Z" fill="{P["wall"]}"/><path d="M-120 0C-84 -10 -52 -58 0 -58C52 -58 84 -10 120 0M44 0C42 -26 24 -40 0 -40C-24 -40 -42 -26 -44 0" fill="none" stroke="{P["edge"]}" stroke-width="2.4"/>')
    o.append(f'<path d="M-112 -14C-80 -24 -50 -72 0 -72C50 -72 80 -24 112 -14" fill="none" stroke="{P["edge"]}" stroke-width="2.4"/>')
    for q, a, c in ((-92, -9, -24), (-66, -28, -43), (-36, -48, -63), (0, -58, -72), (36, -48, -63), (66, -28, -43), (92, -9, -24)):
        o.append(f'<path d="M{q} {a}V{c}" stroke="{P["edge"]}" stroke-width="3"/>')
    o.append(f'<path d="M-44 4C-42 24 -24 34 0 34C24 34 42 24 44 4" fill="none" stroke="{P["wave"]}" stroke-width="2.4" stroke-dasharray="14 7" opacity=".8"/></g>')


def lotus(o, P, x, y, s):
    o.append(f'<g transform="translate({x} {y}) scale({s})"><path d="M-34 6C-34 -4 -4 -4 -4 6C-4 14 -34 14 -34 6Z" fill="{P["pine"][1]}"/><path d="M10 12C10 4 40 4 40 12C40 19 10 19 10 12Z" fill="{P["pine"][0]}"/><path d="M4 2C-8 -4 -8 -16 -4 -20C2 -16 4 -10 4 2C4 -10 6 -20 10 -24C16 -18 14 -6 4 2C14 0 20 -6 22 -14C26 -6 18 4 4 2Z" fill="{P["leaf"][0]}"/></g>')


# ---- scenes ----------------------------------------------------------------
# Where the parts stand on the road; course-landscape.js holds the same points.
NODES = {
    "pagoda": [(150, 664), (280, 596), (412, 662), (556, 574), (700, 646), (826, 560), (956, 628), (1070, 530), (1188, 440)],
    "wall": [(146, 618), (276, 680), (410, 610), (548, 664), (684, 582), (818, 646), (950, 566), (1074, 610), (1192, 500)],
    "lake": [(148, 652), (282, 590), (416, 640), (556, 566), (694, 618), (832, 690), (964, 622), (1080, 556), (1190, 462)],
}
START = {"pagoda": [(-30, 730), (60, 712)], "wall": [(-30, 640), (58, 604)], "lake": [(-30, 700), (60, 694)]}


def road(o, P, name):
    d = smooth(START[name] + NODES[name])
    o.append(f'<path d="{d}" fill="none" stroke="{P["trunk"]}" stroke-width="19" stroke-linecap="round" opacity=".16" transform="translate(0 5)"/><path d="{d}" fill="none" stroke="{P["edge"]}" stroke-width="18" stroke-linecap="round"/><path d="{d}" fill="none" stroke="{P["path"]}" stroke-width="14" stroke-linecap="round"/>')


def frame(P):
    return [f'<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{P["sky"][0]}"/><stop offset=".45" stop-color="{P["sky"][1]}"/><stop offset=".8" stop-color="{P["sky"][2]}"/></linearGradient><linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{P["water"][1]}"/><stop offset="1" stop-color="{P["water"][0]}"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#s)"/>']


def scene_pagoda(P):
    o = frame(P)
    o.append(f'<circle cx="842" cy="190" r="66" fill="{P["sun"]}"/>')
    cloud(o, P, 898, 244, .82); cloud(o, P, 640, 300, .62, -1); cloud(o, P, 1010, 116, .55)
    for x, y, k in [(690, 140, 1.1), (740, 112, .8), (640, 170, .7)]: crane(o, P, x, y, k)
    far(o, P, 470, 150, 0, 1.3); far(o, P, 540, 120, 1, 4.1)
    ground(o, P, 560, 16, 2, P["blue"][4])
    mountain(o, P, 'blue', 566, 630, 470, 290, 3)
    mountain(o, P, 'blue', 930, 640, 520, 350, 8)
    cloud(o, P, 745, 512, .8)
    ground(o, P, 606, 12, 5, P["green"][4])
    mountain(o, P, 'green', 330, 680, 500, 240, 5)
    mountain(o, P, 'blue', 1206, 730, 760, 405, 14)
    mountain(o, P, 'green', 770, 710, 470, 215, 12)
    cloud(o, P, 470, 560, .72, -1); cloud(o, P, 1016, 560, .7)
    ground(o, P, 668, 10, 9, P["green"][5])
    mountain(o, P, 'green', 46, 740, 420, 220, 6)
    mountain(o, P, 'green', 1300, 750, 420, 170, 17)
    pine(o, P, 474, 690, .9); pine(o, P, 214, 620, .72, -1); maple(o, P, 352, 632, .95); maple(o, P, 886, 650, 1); pine(o, P, 768, 606, .8, -1); pine(o, P, 1128, 500, .72, -1); maple(o, P, 628, 634, .9); maple(o, P, 1010, 594, .8); pine(o, P, 1282, 500, .9, -1); maple(o, P, 1236, 560, .8)
    water(o, P, 716)
    mountain(o, P, 'green', 500, 800, 500, 112, 22, 5); mountain(o, P, 'blue', 880, 806, 400, 98, 23, 5); mountain(o, P, 'blue', 190, 806, 470, 84, 25, 5)
    cloud(o, P, 690, 786, .62); cloud(o, P, 40, 784, .66, -1); cloud(o, P, 1290, 700, .8)
    road(o, P, "pagoda")
    pagoda(o, P, 1212, 346, 1.06)
    boat(o, P, 1130, 760, 1)
    return o


def scene_wall(P):
    o = frame(P)
    o.append(f'<circle cx="468" cy="206" r="58" fill="{P["sun"]}"/>')
    cloud(o, P, 520, 254, .74, -1); cloud(o, P, 826, 176, .8); cloud(o, P, 1060, 118, .5, -1)
    for x, y, k in [(640, 150, 1), (690, 126, .75), (742, 158, .65)]: crane(o, P, x, y, k)
    far(o, P, 440, 130, 0, 2.2); far(o, P, 520, 110, 1, .7)
    ground(o, P, 540, 14, 4, P["blue"][4])
    mountain(o, P, 'blue', 300, 640, 560, 250, 9)
    mountain(o, P, 'blue', 760, 640, 620, 285, 4)
    ridge = [(330, 452), (420, 420), (510, 448), (604, 404), (700, 372), (790, 404), (880, 382), (970, 428), (1060, 408), (1140, 436), (1216, 416)]
    foot = [(210, 560), (268, 500)] + [(x, y + 6) for x, y in ridge] + [(1300, 440), (1380, 470)]
    o.append(f'<path d="{smooth(foot)}V700H210Z" fill="{P["blue"][3]}"/>')
    low = [(x, y + 34 + 10 * math.sin(x / 60)) for x, y in foot]
    o.append(f'<path d="{smooth(low)}V700H210Z" fill="{P["blue"][4]}"/><path d="{smooth(low)}" fill="none" stroke="{P["gold"]}" stroke-width="1" opacity=".55"/>')
    mountain(o, P, 'green', 1060, 700, 700, 230, 7)
    wall(o, P, ridge, 16)
    tower(o, P, 604, 418, .62); tower(o, P, 880, 396, .7)
    cloud(o, P, 420, 520, .8); cloud(o, P, 900, 540, .84, -1)
    ground(o, P, 600, 14, 8, P["green"][4])
    mountain(o, P, 'green', 520, 716, 470, 190, 13)
    mountain(o, P, 'green', 60, 700, 380, 236, 11)
    mountain(o, P, 'blue', 1250, 760, 620, 330, 21)
    ground(o, P, 664, 11, 3, P["green"][5])
    pine(o, P, 206, 628, .8); maple(o, P, 340, 640, .95); pine(o, P, 478, 624, .84, -1); maple(o, P, 612, 612, .85); pine(o, P, 748, 616, .76); maple(o, P, 884, 602, .9); pine(o, P, 1012, 590, .8, -1); maple(o, P, 1130, 566, .85); pine(o, P, 1284, 566, .95, -1)
    ground(o, P, 742, 9, 12, P["green"][4])
    mountain(o, P, 'blue', 300, 812, 520, 104, 31, 5); mountain(o, P, 'green', 760, 812, 560, 92, 33, 5); mountain(o, P, 'blue', 1160, 816, 480, 112, 35, 5)
    maple(o, P, 520, 786, 1.05); maple(o, P, 560, 792, .8); pine(o, P, 966, 790, .9); maple(o, P, 60, 782, 1)
    cloud(o, P, 150, 778, .66, -1); cloud(o, P, 1300, 742, .7)
    road(o, P, "wall")
    tower(o, P, 1216, 430, 1.18)
    return o


def scene_lake(P):
    o = frame(P)
    o.append(f'<circle cx="690" cy="196" r="62" fill="{P["sun"]}"/>')
    cloud(o, P, 742, 246, .8); cloud(o, P, 470, 236, .66, -1); cloud(o, P, 980, 170, .7)
    for x, y, k in [(860, 150, 1), (910, 124, .75), (560, 150, .7)]: crane(o, P, x, y, k)
    far(o, P, 450, 140, 0, 3.4); far(o, P, 500, 96, 1, 1.1)
    mountain(o, P, 'blue', 420, 560, 520, 210, 3)
    mountain(o, P, 'blue', 860, 560, 560, 236, 5)
    mountain(o, P, 'green', 640, 566, 380, 130, 12)
    cloud(o, P, 620, 500, .8, -1)
    water(o, P, 548)
    bridge(o, P, 690, 560, .92)
    lotus(o, P, 486, 716, 1.1); lotus(o, P, 660, 742, 1.25); lotus(o, P, 590, 690, .8); lotus(o, P, 1010, 720, 1)
    mountain(o, P, 'green', 70, 740, 560, 300, 6)
    mountain(o, P, 'green', 300, 760, 520, 150, 17)
    mountain(o, P, 'blue', 1230, 740, 720, 350, 14)
    mountain(o, P, 'green', 1060, 760, 460, 150, 9)
    cloud(o, P, 1010, 560, .7); cloud(o, P, 190, 560, .62)
    pine(o, P, 214, 616, .8, -1); maple(o, P, 346, 606, .95); pine(o, P, 1022, 590, .8, -1); maple(o, P, 1136, 520, .85); pine(o, P, 1290, 520, .95, -1)
    mountain(o, P, 'green', 330, 812, 480, 88, 22, 5); mountain(o, P, 'blue', 1180, 816, 520, 104, 23, 5)
    boat(o, P, 780, 764, .95)
    cloud(o, P, 60, 780, .7, -1); cloud(o, P, 940, 786, .6)
    road(o, P, "lake")
    pavilion(o, P, 1228, 400, .98)
    return o


SCENES = {"pagoda": scene_pagoda, "wall": scene_wall, "lake": scene_lake}


def svg(name, look):
    out = "".join(SCENES[name](PAL[look]))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'{out}</svg>\n')


def main(argv):
    files = {OUT / f"{name}-{look}.svg": svg(name, look) for name in SCENES for look in PAL}
    if "--write" in argv:
        OUT.mkdir(parents=True, exist_ok=True)
        for path, text in files.items():
            path.write_text(text, encoding="utf-8")
        return 0
    stale = [p.name for p, text in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
    if stale:
        print("stale landscapes, run with --write:", ", ".join(stale))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
