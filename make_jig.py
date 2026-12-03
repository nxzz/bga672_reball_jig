#!/usr/bin/env python3
"""Reball jig for Altera 672-pin UBGA (04R-00437, 23x23 mm, 0.8 mm pitch, 28x28).

Generates:
  base.step / base.stl        ... aluminium base for JLCCNC (chip pocket + 2 dowel holes)
  stencil_gerber.zip          ... JLCPCB frameless stencil (paste layer + outline)
  stencil.step                ... the same stencil as a 3D model (for checking / assembly)

Coordinates: origin at lower-left of the 60x60 jig, viewed from above.
The chip sits balls-side up, so the layout equals the datasheet BOTTOM VIEW
(column 1 on the right, row A at the top).
"""
import math, os, zipfile
import cadquery as cq

# ---- parameters (mm) -------------------------------------------------------
JIG = 60.0                 # base / stencil outer size
BASE_T = 4.0               # base thickness
CHIP = 23.0                # package body (D, E)
POCKET_CLR = 0.075         # clearance per side -> pocket 23.15
CHIP_T = 1.50              # body thickness without balls: A2 max (= A max - A1 min)
STANDOFF = 0.00            # stencil underside height above chip surface
POCKET_TOL = 0.05          # machining tolerance (+/-) of the pocket depth
POCKET_D = CHIP_T + STANDOFF + POCKET_TOL   # 1.55 +/-0.05 -> never shallower than CHIP_T
RELIEF_D = 2.0             # corner relief holes for the CNC end mill
NOTCH_W, NOTCH_L = 8.0, 4.0   # through notches for removing the chip (overlap pocket by 1 mm)
NOTCH_R = 1.0              # inside corner radius of the notches (>= end mill radius)
MARK_R = 0.5               # corner radius of the engraved A1 triangle
PIN_D = 3.0                # dowel pin (press fit, ream/H7 in base)
PIN_DEPTH = BASE_T          # through hole
PINS = [(6.0, 6.0), (54.0, 48.0)]               # asymmetric -> stencil can only go on one way
STENCIL_PIN_D = 3.10
PITCH = 0.8
BALL_D = 0.55              # b max
BALL_APERTURE = BALL_D + 0.10
STENCIL_T = 0.30
C = JIG / 2

ROWS = ['A','B','C','D','E','F','G','H','J','K','L','M','N','P','R','T','U','V','W','Y',
        'AA','AB','AC','AD','AE','AF','AG','AH']
here = os.path.dirname(os.path.abspath(__file__))

def balls():
    out = []
    for line in open(os.path.join(here, 'ballmap.txt')):
        s = line.strip()
        if not s: continue
        i = len(s.rstrip('0123456789'))
        r, c = s[:i], int(s[i:])
        x = C + (14.5 - c) * PITCH
        y = C + (14.5 - (ROWS.index(r) + 1)) * PITCH
        out.append((s, x, y))
    assert len(out) == 672, len(out)
    return out

# ---- base -------------------------------------------------------------------
def make_base():
    P = CHIP + 2 * POCKET_CLR
    b = cq.Workplane('XY').box(JIG, JIG, BASE_T, centered=(False, False, False))
    b = b.edges('|Z').fillet(3.0)
    top = cq.Workplane('XY').workplane(offset=BASE_T)
    cut = top.center(C, C).rect(P, P).extrude(-POCKET_D)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cut = cut.union(top.center(C + sx * P / 2, C + sy * P / 2)
                            .circle(RELIEF_D / 2).extrude(-POCKET_D))
    nd = BASE_T
    for sx in (-1, 1):   # notches on left / right edges of pocket
        cut = cut.union(top.center(C + sx * (P / 2 + NOTCH_L / 2 - 1), C)
                        .rect(NOTCH_L + 2, NOTCH_W).extrude(-nd)
                        .edges('|Z').fillet(NOTCH_R))
    for (px, py) in PINS:
        cut = cut.union(top.center(px, py).circle(PIN_D / 2).extrude(-PIN_DEPTH))
    # A1 mark: engraved triangle next to the chip's A1 corner (top-right)
    a1 = C + P / 2 + 1.0
    tri = top.polyline([(a1, a1), (a1 + 3, a1), (a1, a1 + 3)]).close().extrude(-0.3)
    tri = tri.edges('|Z').fillet(MARK_R)
    cut = cut.union(tri)
    return b.cut(cut)

# ---- stencil (3D, same geometry as the gerber) --------------------------------
def make_stencil(bl):
    a1 = C + CHIP / 2 + POCKET_CLR + 1.0
    st = cq.Workplane('XY').box(JIG, JIG, STENCIL_T, centered=(False, False, False))
    top = cq.Workplane('XY').workplane(offset=STENCIL_T)
    cut = top.pushPoints([(x, y) for _, x, y in bl]).circle(BALL_APERTURE / 2).extrude(-STENCIL_T)
    cut = cut.union(top.pushPoints(PINS).circle(STENCIL_PIN_D / 2).extrude(-STENCIL_T))
    cut = cut.union(top.polyline([(a1, a1), (a1 + 2, a1), (a1, a1 + 2)]).close().extrude(-STENCIL_T))
    return st.cut(cut)

# ---- stencil gerbers ---------------------------------------------------------
def g(v): return f'{round(v * 1e6):d}'

def header(name):
    return ['%FSLAX46Y46*%', '%MOMM*%', f'G04 {name}*', '%LPD*%']

def make_gerbers(bl):
    a1 = C + CHIP / 2 + POCKET_CLR + 1.0
    paste = header('Paste top - BGA672 reball stencil') + [
        f'%ADD10C,{BALL_APERTURE:.4f}*%', f'%ADD11C,{STENCIL_PIN_D:.4f}*%']
    paste.append('D10*')
    for _, x, y in bl:
        paste.append(f'X{g(x)}Y{g(y)}D03*')
    paste.append('D11*')
    for px, py in PINS:
        paste.append(f'X{g(px)}Y{g(py)}D03*')
    paste += ['G36*', f'X{g(a1)}Y{g(a1)}D02*', 'G01*', f'X{g(a1+2)}Y{g(a1)}D01*',
              f'X{g(a1)}Y{g(a1+2)}D01*', f'X{g(a1)}Y{g(a1)}D01*', 'G37*', 'M02*']
    edge = header('Outline') + ['%ADD10C,0.1000*%', 'D10*']
    pts = [(0, 0), (JIG, 0), (JIG, JIG), (0, JIG), (0, 0)]
    edge.append(f'X{g(0)}Y{g(0)}D02*')
    edge += [f'X{g(x)}Y{g(y)}D01*' for x, y in pts[1:]]
    edge.append('M02*')
    files = {'stencil.GTP': paste, 'stencil.GKO': edge}
    zp = os.path.join(here, 'stencil_gerber.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, l in files.items():
            z.writestr(n, '\n'.join(l) + '\n')
    return zp

if __name__ == '__main__':
    bl = balls()
    base = make_base()
    cq.exporters.export(base, os.path.join(here, 'base.step'))
    cq.exporters.export(base, os.path.join(here, 'base.stl'), tolerance=0.01)
    make_gerbers(bl)
    stencil = make_stencil(bl)
    cq.exporters.export(stencil, os.path.join(here, 'stencil.step'))
    print('pocket', CHIP + 2 * POCKET_CLR, 'depth', POCKET_D, 'balls', len(bl))
