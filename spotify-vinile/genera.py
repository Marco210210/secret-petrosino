#!/usr/bin/env python3
"""Portadisco 45 giri + QR Spotify per Bambu Lab A1 senza AMS (un colore per pezzo).
Uso:  pip install -r requirements.txt && python3 genera.py
Assi montaggio: X destra, Y verso il retro (fronte = -Y), Z alto. Unita': mm."""
import functools, json, math, multiprocessing, os, zipfile
from concurrent.futures import ProcessPoolExecutor
import sys, time
T0 = time.time()
def tempo(t): print(f'[{time.time()-T0:5.1f}s] {t}', file=sys.stderr)
import numpy as np, trimesh, manifold3d as m3
from shapely.geometry import Polygon, Point, LineString, box, MultiPolygon
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
from shapely import affinity as A
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from PIL import Image, ImageDraw, ImageFont

# ============================== PARAMETRI ==============================
# disco: valori STANDARD, da sostituire con quelli misurati (poi DISCO_MISURATO = True)
DISCO_MISURATO      = False
DIAMETRO_DISCO_MM   = 175.0
SPESSORE_DISCO_MM   = 2.0
DIAM_ETICHETTA_MM   = 90.0    # in proporzione su foto_disco.jpeg (~89,5)
DIAM_FORO_DISCO_MM  = 38.0
QR_STAMPATO_MM      = 50.0    # foglio totale, margine bianco incluso
QR_CODICE_MM        = 36.0
GIOCO               = 0.2     # per lato
# base
BASE_X, BASE_Y, BASE_Z = 156.0, 76.0, 20.0
BASE_RASTREMA       = 2.5     # rientro dei fianchi in cima, per lato
SMUSSO_SOTTO, SMUSSO_SOPRA = 0.5, 0.6
# scanalatura
LARGH_SCANALATURA   = SPESSORE_DISCO_MM + 0.6
GIOCO_RADIALE       = 0.5
RAGGIO_INGRESSO     = 1.0     # labbro arrotondato: nessuno spigolo contro il vinile
PROF_MAX            = 8.0
Y_DISCO             = 4.0
GIOCO_CORNICE_ETICH = 0.6     # aria in vista frontale fra cornice QR ed etichetta
# supporti ad ala (x, z sopra la base)
ALA_INTERNA         = ((18.0, -1.0), (45.0, 12.0), (69.5, 55.0))   # curva concava: piede, controllo, punta
ALA_PUNTA_EST       = (75.0, 55.0)
ALA_PIEDE_EST       = 64.0
ALA_PARETE_RETRO, ALA_PARETE_FRONTE = 3.5, 3.0
ALA_Y_FRONTE        = -14.0
SELLA_X, SELLA_PROF = 23.0, 7.5     # appoggio centrale, nascosto dalla cornice QR
# cornice QR
CORNICE_SP, CORNICE_PARETE, CORNICE_TASCA = 3.0, 2.0, 0.6
CORNICE_BATTUTA     = 2.0
CORNICE_RAGGIO      = 3.0
CORNICE_Y           = -20.0
PIEDE_QR            = (30.0, 10.0)
# stelo a gancio (sfilabile)
STELO_L, STELO_SP   = 10.0, 6.0
ARIA_RETRO, ARIA_FRONTE = 6.0, 4.8  # faccia disco -> stelo, a riposo
GANCIO_SP, GANCIO_PONTE, ARIA_SOPRA = 3.5, 3.2, 1.6
COLLARE_Z           = 70.0    # cima della sede: piu' lunga = meno gioco in cima
COLLARE_PARETE      = 2.4
FINTO_Z             = 46.0    # blocco simmetrico al collare, solo estetico
FONDO_FESSURA       = 3.8
ARIA_MIN            = 1.0     # residua, con le inclinazioni estreme sommate
INCLINAZIONE_MAX    = 1.0
# tondo dietro il foro
TONDO_D, TONDO_SP, TONDO_LINGUETTA, TONDO_ARIA_MIN = 44.0, 2.0, 16.0, 2.0
# logo
LOGO_SP, LOGO_LARGH, LOGO_SIMBOLO_D = 3.0, 100.0, 28.0
LOGO_ANGOLO         = -6.0    # misurato su riferimento.png
LOGO_LUCE_SIMBOLO   = 4.0
LOGO_FESSURA        = 0.8     # fra lettera e lettera, sul davanti
FESSURA_MIN         = 0.6
LOGO_PONTE_SP, LOGO_PONTE_H, LOGO_PONTE_SIMB = 1.2, 3.0, 4.5
FONT_LOGO           = 'font/Poppins-Bold.ttf'
# scritta sulla base
PAROLE              = ('Play', 'our', 'song')
TESTO_CORPO, TESTO_INGROSSA, TESTO_SCALA_X = 12.8, 0.30, 0.86
TESTO_RACCORDO      = 0.7
TESTO_S             = (1.08, 0.20)   # la s: scala verticale e ingrossamento propri, per tenerla aperta
TESTO_SPAZIO, CUORE_ALT = 2.6, 7.5
TESTO_SP, SEDE_PROF = 2.0, 1.0
FONT_TESTO          = 'font/Poppins-MediumItalic.ttf'
# note
NOTA_SP, NOTA_SCALA, NOTA_POS = 2.0, 0.88, (55.6, 31.5)
# regole
PIENO_MIN, FORO_MIN, PONTE_MIN = 1.2, 1.0, 1.5
RIBALTAMENTO_MIN    = 15.0
# masse (stime)
PLA_G_CM3, RIEMPIMENTO, GUSCIO_MM = 1.24, 0.15, 1.0
MASSA_DISCO_G       = 42.0
PIATTO, DIST_PEZZI  = 256.0, 10.0
VERDE, NERO = (30, 190, 84), (44, 44, 47)
# =======================================================================
PARAMETRI = {k: v for k, v in list(globals().items()) if k.isupper() and k != 'T0' and isinstance(v, (int, float, str, tuple))}
QUI = os.path.dirname(os.path.abspath(__file__)); os.chdir(QUI)
R = DIAMETRO_DISCO_MM/2
correzioni = []

# ---------- helper ----------
def polys(g): return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1e-9]
def ex(g, h, z=0.0):
    c = []
    for p in polys(g):
        p = orient(p.simplify(0.01))   # esterno antiorario, fori orari
        c.append(np.array(p.exterior.coords)[:-1]); c += [np.array(i.coords)[:-1] for i in p.interiors]
    return m3.Manifold.extrude(m3.CrossSection(c), h).translate((0, 0, z))
def cubo(x0, x1, y0, y1, z0, z1): return ex(box(x0, y0, x1, y1), z1-z0, z0)
def tr(M, R3, t): return M.transform(np.column_stack([np.array(R3, float), t]))
def su_xz(M, y_retro):  # locale (u,v,w) -> (x=u, z=v, y=y_retro-w): retro sul piatto
    return tr(M, [[1,0,0],[0,0,-1],[0,1,0]], (0, y_retro, 0))
def cornice_xz(M, y_fronte):  # fronte sul piatto
    return tr(M, [[-1,0,0],[0,0,1],[0,1,0]], (0, y_fronte, 0))
def tm(M):
    m = M.to_mesh(); return trimesh.Trimesh(np.array(m.vert_properties)[:, :3], np.array(m.tri_verts), process=True)
def hull2(a, b): return m3.Manifold.hull_points(np.array(list(a)+list(b), float))
def arc3(p, q, r, n=60):
    (ax,ay),(bx,by),(cx,cy) = p,q,r
    d = 2*(ax*(by-cy)+bx*(cy-ay)+cx*(ay-by))
    ux = ((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/d
    uy = ((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/d
    rr = math.hypot(ax-ux, ay-uy); a0 = math.atan2(ay-uy, ax-ux); a1 = math.atan2(cy-uy, cx-ux)
    return [(ux+rr*math.cos(t), uy+rr*math.sin(t)) for t in np.linspace(a0, a1, n)]
def glifi(font, testo, em): return [(A.scale(g, em, em, origin=(0, 0)), adv*em) for g, adv in _glifi(font, testo)]
@functools.lru_cache
def _glifi(font, testo):
    em = 1.0; f = TTFont(font); gs = f.getGlyphSet(); cm = f.getBestCmap(); k = em/f['head'].unitsPerEm; out = []
    for ch in testo:
        n = cm[ord(ch)]; pen = DecomposingRecordingPen(gs); gs[n].draw(pen); cs = []; cur = []
        for op, a in pen.value:
            if op == 'moveTo': cur = [a[0]]
            elif op == 'lineTo': cur.append(a[0])
            elif op == 'qCurveTo':
                pts = list(a); p0 = cur[-1]
                for i in range(len(pts)-1):
                    c = pts[i]; e = pts[-1] if i == len(pts)-2 else ((c[0]+pts[i+1][0])/2, (c[1]+pts[i+1][1])/2)
                    for t in np.linspace(0, 1, 11)[1:]:
                        cur.append(((1-t)**2*p0[0]+2*t*(1-t)*c[0]+t*t*e[0], (1-t)**2*p0[1]+2*t*(1-t)*c[1]+t*t*e[1]))
                    p0 = e
            elif op == 'closePath': cs.append(Polygon(cur).buffer(0) if len(cur) > 2 else None); cs[-1] = (cs[-1], sum(x0*y1-x1*y0 for (x0,y0),(x1,y1) in zip(cur, cur[1:]+cur[:1])))
        pieni = unary_union([c for c, s in cs if s < 0]); vuoti = unary_union([c for c, s in cs if s > 0])
        out.append((A.scale(pieni.difference(vuoti), k, k, origin=(0,0)), gs[n].width*k))
    return out
def parti_sottili(g, w):
    ap = g.buffer(-w/2+0.01).buffer(w/2+0.01)       # tolte solo punte < 0,6 mm: sono spigoli, non tratti
    return [p for p in polys(g.difference(ap)) if p.area > 0.02 and p.hausdorff_distance(ap) > 0 and max(ap.distance(Point(q)) for q in p.exterior.segmentize(0.3).coords) > 0.6]
def fori(g): return [Polygon(i) for p in polys(g) for i in p.interiors]
def bisez(libero, hi, lo=0.0):   # corsa massima senza contatto (moto monotono), risoluzione < 0,005
    while hi-lo > 0.004:
        m = (lo+hi)/2; lo, hi = (m, hi) if libero(m) else (lo, m)
    return lo
def diam_inscritto(p):
    lo, hi = 0, 2*math.sqrt(p.area/math.pi)+.01
    for _ in range(14):
        mid = (lo+hi)/2
        lo, hi = (mid, hi) if not p.buffer(-mid/2).is_empty else (lo, mid)
    return lo
def spessore_min(g):  # massima apertura che non stacca/perde nulla (a passi di 0,05)
    w = 0.8; g = g.simplify(0.005)
    while w < 3 and not parti_sottili(g, w+0.05): w += 0.05
    return round(w, 2)
def risana(g, nome):
    a = g.area; g = g.buffer(0.1).buffer(-0.1)                       # fessure < 0,2 mm fra lettere: non stampabili, si chiudono
    if g.area-a > 0.05: correzioni.append(f'{nome}: fessure sotto 0,2 mm chiuse ({g.area-a:.2f} mm2)')
    s = parti_sottili(g, PIENO_MIN)
    if s:
        n0 = len(s)
        for _ in range(8):
            g = unary_union([g]+[p.buffer(0.12) for p in s]).buffer(0.02).buffer(-0.02); s = parti_sottili(g, PIENO_MIN)
            if not s: break
        correzioni.append(f'{nome}: {n0} zone sotto {PIENO_MIN} mm ingrossate localmente')
    for h in fori(g):
        if diam_inscritto(h) < FORO_MIN:
            g = g.union(h.buffer(0.02)); correzioni.append(f'{nome}: foro da {diam_inscritto(h):.2f} mm (< {FORO_MIN}) chiuso')
    a = g.area; g = g.buffer(-PIENO_MIN/2).buffer(PIENO_MIN/2)     # punte vive arrotondate r = 0,6
    if a-g.area > 0.05: correzioni.append(f'{nome}: punte vive arrotondate a raggio {PIENO_MIN/2} mm ({a-g.area:.2f} mm2 in tutto)')
    return g


def intero(g, w): return len(polys(g.buffer(-w/2))) == 1
def strozzatura(g):   # punto piu' stretto che tiene unito il pezzo: scansione crescente (non e' monotona, la bisezione sbaglia)
    w = 0.8; g = g.simplify(0.005)      # misura fino a 3 mm: oltre non serve
    while w < 3 and intero(g, w+0.05): w += 0.05
    return w
def su_piano(M, x, y, z, ang):   # pezzo appoggiato a una faccia che rientra di ang verso l'alto
    c, s = math.cos(ang), math.sin(ang); return tr(M, [[1,0,0],[0,s,-c],[0,c,s]], (x, y, z))

# ---------- quote derivate ----------
TASCA = QR_STAMPATO_MM + 2*GIOCO
EST = TASCA + 2*CORNICE_PARETE
FIN = QR_STAMPATO_MM - 2*CORNICE_BATTUTA
Z_CORNICE_TOP = BASE_Z + EST
ZC = round(Z_CORNICE_TOP + GIOCO_CORNICE_ETICH + DIAM_ETICHETTA_MM/2, 1)   # centro del disco APPOGGIATO sul fondo
ZF, RS = ZC + GIOCO_RADIALE, R + GIOCO_RADIALE                              # centro e raggio del fondo scanalatura
Z_DISCO_TOP = ZC + R
YDF, YDR = Y_DISCO - SPESSORE_DISCO_MM/2, Y_DISCO + SPESSORE_DISCO_MM/2
ANG_BASE = math.atan2(BASE_RASTREMA, BASE_Z)
Y_STELO_F = YDR + ARIA_RETRO; Y_STELO_R = Y_STELO_F + STELO_SP
Y_GANCIO_R = YDF - ARIA_FRONTE; Y_LOGO = Y_GANCIO_R - GANCIO_SP            # Y_LOGO: retro del logo
z_bordo = lambda x: ZC + math.sqrt(R*R - x*x)

# ---------- LOGO (coordinate finali: x, z rispetto al centro del disco) ----------
def simbolo():
    k = LOGO_SIMBOLO_D/24; T = lambda x, y: ((x-12)*k, (12-y)*k)
    c = Point(0, 0).buffer(LOGO_SIMBOLO_D/2, quad_segs=64)
    archi = [((4.85,8.25),(12.2,7.45),(19.65,9.75),2.2), ((5.75,12.0),(12.3,11.35),(18.25,13.65),1.8), ((5.7,15.7),(11.6,15.2),(16.95,16.95),1.45)]
    vs = [LineString(arc3(T(*a), T(*b), T(*d))).buffer(w*k/2) for a, b, d, w in archi]
    return c.difference(unary_union(vs)), vs
def logo2d():
    sim, _ = simbolo()
    def testo(em):
        out = []
        for (g, _), ch in zip(glifi(FONT_LOGO, 'Spotify', em), 'Spotify'):
            if not out: out.append((ch, A.translate(g, -g.bounds[0], 0))); continue
            pre = unary_union([q for _, q in out]); lo, hi = pre.bounds[2]-g.bounds[0]-6, pre.bounds[2]-g.bounds[0]+2
            for _ in range(12):
                m = (lo+hi)/2; lo, hi = (lo, m) if pre.distance(A.translate(g, m, 0)) >= LOGO_FESSURA else (m, hi)
            out.append((ch, A.translate(g, hi, 0)))
        return out
    def ruotato(em):
        t = [(c, A.rotate(g, LOGO_ANGOLO, origin=(0, 0.35*em))) for c, g in testo(em)]
        x0 = t[0][1].bounds[0]; return [(c, A.translate(g, LOGO_SIMBOLO_D/2+LOGO_LUCE_SIMBOLO-x0, -0.35*em+2.0)) for c, g in t]
    lo, hi = 14.0, 30.0
    for _ in range(9):
        em = (lo+hi)/2; w = max(g.bounds[2] for _, g in ruotato(em))+LOGO_SIMBOLO_D/2
        lo, hi = (em, hi) if w < LOGO_LARGH else (lo, em)
    pezzi = [('simbolo', sim)]
    for c, g in ruotato(lo):
        q = sorted(polys(g), key=lambda p: p.centroid.y)
        pezzi += [('i', q[0]), ('puntino', q[1])] if c == 'i' else [(c, g)]
    pezzi = [(n, g.buffer(-.3).buffer(.6).buffer(-.3)) for n, g in pezzi]          # spigoli vivi r = 0,3
    # ponti ribassati: rettangoli sul retro, dove la luce e' minore
    ponti = []; d = dict(pezzi); a = math.radians(LOGO_ANGOLO)
    def ponte(g1, g2, n, h):
        cand = []
        for z in np.arange(g2.bounds[1]-3, g2.bounds[3]+3, 0.4):
            ban = A.rotate(box(-80, z-h/2, 160, z+h/2), LOGO_ANGOLO, origin=((g1.bounds[2]+g2.bounds[0])/2, z))
            i1, i2 = polys(g1.intersection(ban)), polys(g2.intersection(ban))
            if not i1 or not i2: continue
            i1 = max(i1, key=lambda p: p.bounds[2]); i2 = min(i2, key=lambda p: p.bounds[0]); xa, xb = i1.bounds[2], i2.bounds[0]
            if xb-xa > 7: continue
            cx = (xa+xb)/2; k = max((xb-xa)/2, 0)+2.4
            b = A.rotate(box(cx-k, z-h/2, cx+k, z+h/2), LOGO_ANGOLO, origin=(cx, z))
            lu = unary_union([g1, g2]); rc = max(xb-xa, LOGO_FESSURA)/2+0.8; b = b.intersection(lu.buffer(rc).buffer(-rc))     # solo la fessura fra le due
            fuori = [p for p in polys(b.difference(lu)) if p.distance(g1) < 1e-6 and p.distance(g2) < 1e-6]
            if not fuori: continue
            fuori = unary_union(fuori); b = b.intersection(lu).union(fuori).buffer(0.01)      # niente sporgenze oltre le lettere
            if fuori.distance(g1) > 1e-6 or fuori.buffer(.05).intersection(g1).area < .05*(h-.6) or fuori.buffer(.05).intersection(g2).area < .05*(h-.6): continue
            if min(b.intersection(g1).area, b.intersection(g2).area) < 1.1*h: continue
            cand.append((fuori.area, z, b))
        cand.sort(key=lambda t: t[0]); sc = []
        for c in cand:
            if len(sc) < n and all(abs(c[1]-o[1]) > h+1.0 for o in sc) and (not sc or c[0] < 2.5*sc[0][0]+3): sc.append(c)
        return [c[2] for c in sc]
    seq = ['simbolo', 'S', 'p', 'o', 't', 'i', 'f', 'y']; n_p = {}
    for u, v in zip(seq, seq[1:]):
        b = ponte(d[u], d[v], 1 if u == 'simbolo' else 2, LOGO_PONTE_SIMB if u == 'simbolo' else LOGO_PONTE_H); n_p[u+'-'+v] = len(b); ponti += b
    pi, dot = d['i'], d['puntino']; cx, cz = dot.centroid.coords[0]
    ponti.append(A.rotate(box(cx-1.1, cz-(dot.bounds[3]-dot.bounds[1])/2-3.2, cx+1.1, cz), LOGO_ANGOLO, origin=(cx, cz))); n_p['i-puntino'] = 1
    # posizione: massimo margine dentro la corona fra etichetta e bordo
    tutto = unary_union([g for _, g in pezzi]+ponti); xy = np.vstack([np.array(p.exterior.coords) for p in polys(tutto)]); best = (-9,)
    mx = -(tutto.bounds[0]+tutto.bounds[2])/2
    for dx in np.arange(mx-3, mx+3.1, 0.5):
        for dz in np.arange(45, 75, 0.25):
            r = np.hypot(xy[:, 0]+dx, xy[:, 1]+dz); m1, m2 = R-r.max(), r.min()-DIAM_ETICHETTA_MM/2
            m = min(m1, m2+.0) if m1 < 1.5 or m2 < 1.5 else 1.5+0.01*dz      # con 1,5 mm di margine: il piu' in alto possibile
            if m > best[0]: best = (m, dx, dz, m1, m2)
    _, dx, dz, m1, m2 = best; mv = lambda g: A.translate(g, dx, dz)
    return [(n, mv(g)) for n, g in pezzi], [mv(g) for g in ponti], lo, (dx, dz), dict(bordo=round(m1, 2), etichetta=round(m2, 2)), n_p
LP, LPONTI, EM_L, (SIM_X, SIM_Z), LOGO_MARG, N_PONTI = logo2d()
LFRONTE = unary_union([g for _, g in LP]); LRETRO = unary_union([LFRONTE]+LPONTI)
LRETRO = unary_union([LRETRO]+[h.buffer(.02) for h in fori(LRETRO) if diam_inscritto(h) < FORO_MIN+0.1 and h.intersection(unary_union(LPONTI).buffer(.1)).area > 0])   # forellini fra due ponti
STELO_X = round(SIM_X, 1)
XS0, XS1 = STELO_X-STELO_L/2, STELO_X+STELO_L/2

# ---------- SCRITTA: quattro pezzi ----------
def lettera(c):
    k, gr = TESTO_S if c == 's' else (1.0, TESTO_INGROSSA)
    return A.scale(glifi(FONT_TESTO, c, TESTO_CORPO)[0][0], TESTO_SCALA_X, k, origin=(0, 0)).buffer(gr)
def parola(t):
    w = None
    for c in t:
        g = lettera(c)
        if w is None: w = g; continue
        lo, hi = w.bounds[2]-g.bounds[0]-6, w.bounds[2]-g.bounds[0]+1
        for _ in range(12):
            m = (lo+hi)/2; lo, hi = (lo, m) if w.distance(A.translate(g, m, 0)) > 0 else (m, hi)
        g = A.translate(g, hi-0.10, 0); c = max(polys(w.intersection(g)), key=lambda p: p.area).centroid    # contatto + raccordo
        w = w.union(g); w = w.union(w.buffer(TESTO_RACCORDO).buffer(-TESTO_RACCORDO).intersection(c.buffer(1.6)))
    return w
def cuore():
    t = np.linspace(0, 2*math.pi, 160)
    c = Polygon([(16*math.sin(a)**3, 13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)) for a in t]).buffer(0)
    k = CUORE_ALT/(c.bounds[3]-c.bounds[1]); return A.scale(c, k, k, origin=(0, 0)).buffer(-1).buffer(1)      # punta arrotondata
def testo2d():
    x = 0; out = {}
    for n in PAROLE+('cuore',):
        g = risana(parola(n), n.lower()) if n != 'cuore' else cuore()
        if n == 'cuore': g = A.translate(g, 0, 0.35*TESTO_CORPO-(g.bounds[1]+g.bounds[3])/2)
        g = A.translate(g, x-g.bounds[0], 0); x = g.bounds[2]+TESTO_SPAZIO; out[n.lower()] = g
    u = unary_union(list(out.values())).bounds; L = BASE_Z/math.cos(ANG_BASE)
    return {n: A.translate(g, -(u[0]+u[2])/2, L/2-(u[1]+u[3])/2) for n, g in out.items()}   # v lungo la faccia inclinata
TESTO = testo2d()
def sede2d(g):   # contorno esterno + gioco; nessuna isola nei fori, nessuna lama nera sotto il pieno minimo
    s = unary_union([Polygon(p.exterior) for p in polys(g)]).buffer(GIOCO).buffer(PIENO_MIN/2).buffer(-PIENO_MIN/2)
    return unary_union([Polygon(p.exterior) for p in polys(s)])
SEDI = {n: sede2d(g) for n, g in TESTO.items()}
sul_fronte = lambda M: su_piano(M, 0, -BASE_Y/2, 0, ANG_BASE)

# ---------- BASE ----------
def bez(p, n=80): t = np.linspace(0, 1, n)[:, None]; p = np.array(p); return (1-t)**2*p[0]+2*t*(1-t)*p[1]+t*t*p[2]
def ala2d():
    q = [(x, z+BASE_Z) for x, z in ALA_INTERNA]; x1, z1 = ALA_PUNTA_EST[0], ALA_PUNTA_EST[1]+BASE_Z; x0 = ALA_PIEDE_EST
    p = [tuple(v) for v in bez(q)]+[(x1, z1)]+[(x0+(x1-x0)*t**1.5, BASE_Z+(z1-BASE_Z)*t) for t in np.linspace(1, 0, 30)[1:]]+[(x0, BASE_Z-4), (q[0][0], BASE_Z-4)]
    return Polygon(p).buffer(0).buffer(-1.2).buffer(1.2).union(box(q[0][0]+3, BASE_Z-4, x0, BASE_Z+.5))
ALA = ala2d()
SELLA = Polygon([(-SELLA_X, BASE_Z-4), (SELLA_X, BASE_Z-4)]+[(x, ZF-math.sqrt((RS-SELLA_PROF)**2-x*x)) for x in np.linspace(SELLA_X, -SELLA_X, 40)]).buffer(-1).buffer(1).union(box(-SELLA_X, BASE_Z-4, SELLA_X, BASE_Z+1))
WY = LARGH_SCANALATURA/2
Y_AR = Y_DISCO+WY+ALA_PARETE_RETRO; Y_AF = Y_DISCO-WY-ALA_PARETE_FRONTE
ANG_FACCIA = math.atan2(Y_AF-ALA_Y_FRONTE, ALA_PUNTA_EST[1])
FONDO = Polygon([(RS*math.sin(t), ZF-RS*math.cos(t)) for t in np.linspace(-math.pi/2, math.pi/2, 721)]+[(RS, 260), (-RS, 260)])
def labbro(g):   # taglio arrotondato lungo il bordo superiore delle pareti
    g = orient(g).segmentize(1.2); co = list(g.exterior.coords); e = RAGGIO_INGRESSO; vs = []; np_ = None
    prof = [(e*(1-math.sin(a)), e*(1-math.cos(a))) for a in np.linspace(0, math.pi/2, 5)]     # (profondita' dal bordo, allargamento)
    prof = [(d, w) for d, w in prof]+[(-0.6, e+0.6)]
    for a, b in zip(co[:-1], co[1:]):
        if min(a[1], b[1]) < BASE_Z+3 or min(math.hypot(q[0], q[1]-ZF) for q in (a, b)) > RS+2: continue
        dx, dz = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dz)
        if L < 1e-6: continue
        n = (dz/L, -dx/L); u = (dx/L*.05, dz/L*.05); A_, B_ = (a[0]-u[0], a[1]-u[1]), (b[0]+u[0], b[1]+u[1])
        for (d0, w0), (d1, w1) in zip(prof[:-1], prof[1:]):
            f = lambda q: [(q[0]-n[0]*d, Y_DISCO+k*(WY+w), q[1]-n[1]*d) for d, w in ((d0, w0), (d1, w1)) for k in (-1, 1)]
            vs.append(hull2(f(A_), f(B_)))
            if np_ is not None and np_ != n: vs.append(m3.Manifold.hull_points(np.array(f(a)+[(q[0]-m[0]*d, Y_DISCO+k*(WY+w), q[1]-m[1]*d) for q, m in ((a, np_),) for d, w in ((d0, w0), (d1, w1)) for k in (-1, 1)])))   # raccordo nei vertici
        np_ = n
    return m3.Manifold.batch_boolean(vs, m3.OpType.Add) ^ su_xz(ex(FONDO, 40), Y_DISCO+20)
def base():
    st = LineString([(-(BASE_X-BASE_Y)/2, 0), ((BASE_X-BASE_Y)/2, 0)])
    def fetta(rientro, z): return ex(st.buffer(BASE_Y/2-rientro, quad_segs=48), 0.001, z)
    H = lambda a, b: m3.Manifold.batch_hull([a, b]); ri = lambda z: BASE_RASTREMA*z/BASE_Z; zt = BASE_Z-SMUSSO_SOPRA
    B = H(fetta(SMUSSO_SOTTO, 0), fetta(ri(SMUSSO_SOTTO), SMUSSO_SOTTO)) + H(fetta(ri(SMUSSO_SOTTO), SMUSSO_SOTTO), fetta(ri(zt), zt)) \
        + H(fetta(ri(zt), zt), fetta(ri(zt)+SMUSSO_SOPRA, BASE_Z-0.001))
    # collare dello stelo (prima della scanalatura, cosi' non la invade)
    o = GIOCO+COLLARE_PARETE
    B += cubo(XS0-o, XS1+o, Y_STELO_F-o, Y_STELO_R+o, BASE_Z-2, COLLARE_Z)
    B += cubo(-XS1-o, -XS0+o, Y_STELO_F-o, Y_STELO_R+o, BASE_Z-2, FINTO_Z)     # gemello basso a destra: stessa vista sotto il disco
    prof = Polygon([(ALA_Y_FRONTE, BASE_Z), (Y_AF, ALA_PUNTA_EST[1]+BASE_Z), (Y_AF, 130), (Y_AR, 130), (Y_AR, BASE_Z-4), (ALA_Y_FRONTE, BASE_Z-4)])
    PR = tr(ex(prof, 200, -100), [[0,0,1],[1,0,0],[0,1,0]], (0,0,0))
    B += su_xz(ex(SELLA, Y_AR-Y_AF), Y_AR)
    for s in (1, -1): B += su_xz(ex(ALA if s == 1 else A.scale(ALA, -1, 1, origin=(0, 0)), 80), 40) ^ PR
    B -= su_xz(ex(FONDO, LARGH_SCANALATURA), Y_DISCO+WY)
    B -= m3.Manifold.batch_boolean([labbro(unary_union([ALA, A.scale(ALA, -1, 1, origin=(0, 0)), SELLA]))], m3.OpType.Add)
    B -= cubo(XS0-GIOCO, XS1+GIOCO, Y_STELO_F-GIOCO, Y_STELO_R+GIOCO, FONDO_FESSURA, COLLARE_Z+1)
    B -= cubo(-PIEDE_QR[0]/2-GIOCO, PIEDE_QR[0]/2+GIOCO, CORNICE_Y-GIOCO, CORNICE_Y+CORNICE_SP+GIOCO, BASE_Z-PIEDE_QR[1]-GIOCO, BASE_Z+1)
    B = B.simplify(0.01)      # via le microfaccette del labbro, che si chiudono male in STL
    for g in SEDI.values(): B -= sul_fronte(ex(g, SEDE_PROF+1, -SEDE_PROF))
    return B

# ---------- STELO A GANCIO (sul fianco: profilo Y-Z estruso in X) ----------
Z_STELO0 = FONDO_FESSURA+0.0
Z_GANCIO = max(z_bordo(x) for x in np.linspace(XS0, XS1, 21))+ARIA_SOPRA
Z_GANCIO_GIU = ZC+SIM_Z-9.0
def stelo2d():   # (u = z, v = y)
    z1 = Z_GANCIO+GANCIO_PONTE; c = 2.0
    return Polygon([(Z_STELO0, Y_STELO_F+1), (Z_STELO0+1, Y_STELO_F), (Z_GANCIO, Y_STELO_F), (Z_GANCIO, Y_GANCIO_R), (Z_GANCIO_GIU, Y_GANCIO_R),
                    (Z_GANCIO_GIU, Y_LOGO), (z1-c, Y_LOGO), (z1, Y_LOGO+c), (z1, Y_STELO_R-c), (z1-c, Y_STELO_R), (Z_STELO0+1, Y_STELO_R), (Z_STELO0, Y_STELO_R-1)])
def tondo2d():
    h = TONDO_LINGUETTA/2; return Point(0, ZC).buffer(TONDO_D/2, quad_segs=48).union(box(XS0, ZC-h, 0, ZC+h))

# ---------- CORNICE QR (fronte sul piatto) ----------
def quadro(s, r): m = BASE_Z+EST/2; return box(-s/2+r, m-s/2+r, s/2-r, m+s/2-r).buffer(r) if r else box(-s/2, m-s/2, s/2, m+s/2)
C_FUORI = quadro(EST, CORNICE_RAGGIO).union(box(-PIEDE_QR[0]/2, BASE_Z-PIEDE_QR[1], PIEDE_QR[0]/2, BASE_Z+1))
C_FRONTE = C_FUORI.difference(quadro(FIN, 1.0)); C_RETRO = C_FUORI.difference(quadro(TASCA, 0))
def cornice(): return ex(C_FRONTE, CORNICE_SP) - ex(quadro(TASCA, 0), 5, CORNICE_SP-CORNICE_TASCA)

# ---------- NOTE ----------
def nota2d():
    te = lambda x, y: A.rotate(A.scale(Point(x, y).buffer(1, quad_segs=32), 2.9, 2.2), 20)
    g = unary_union([te(-4.6, -7), te(5.0, -5.4), box(-3.6, -7, -1.8, 6.5), box(6.0, -5.4, 7.8, 8.1), Polygon([(-3.6, 4.4), (7.8, 6.3), (7.8, 10), (-3.6, 8.1)])])
    return A.scale(g, NOTA_SCALA, NOTA_SCALA, origin=(0, 0))
N2 = risana(nota2d(), 'nota'); _b = N2.bounds; N2 = A.translate(N2, -(_b[0]+_b[2])/2, -(_b[1]+_b[3])/2)
def monta_nota(M, x, z): return su_piano(M, x, ALA_Y_FRONTE+(z-BASE_Z)*math.tan(ANG_FACCIA), z, ANG_FACCIA)

# ---------- costruzione e montaggio ----------
LOC = lambda g: A.translate(g, 0, ZC)
P = {'base': base(), 'stelo': ex(stelo2d(), STELO_L), 'tondo': ex(tondo2d(), TONDO_SP),
     'logo_spotify': ex(LFRONTE, LOGO_SP) + ex(LRETRO, LOGO_PONTE_SP), 'cornice_qr': cornice(), 'nota_sx': ex(N2, NOTA_SP), 'nota_dx': ex(N2, NOTA_SP)}
P.update({n: ex(g, TESTO_SP) for n, g in TESTO.items()})
VERDI = [n for n in P if n not in ('base', 'stelo', 'tondo')]
COLORE = {n: 'verde' if n in VERDI else 'nero' for n in P}
ORIENT = {n: 'retro sul piatto, faccia a vista in alto' for n in P}
ORIENT.update(base='fondo sul piatto', stelo="sul fianco (profilo a gancio sul piatto, strati lungo l'asta)", tondo='di piatto', cornice_qr="faccia frontale sul piatto (tasca del foglio verso l'alto)")
MONT = {'base': P['base'], 'stelo': tr(P['stelo'], [[0,0,-1],[0,1,0],[1,0,0]], (XS1, 0, 0)), 'tondo': su_xz(P['tondo'], Y_STELO_F),
        'logo_spotify': su_xz(P['logo_spotify'], Y_LOGO).translate((0, 0, ZC)), 'cornice_qr': cornice_xz(P['cornice_qr'], CORNICE_Y),
        'nota_sx': monta_nota(P['nota_sx'], -NOTA_POS[0], NOTA_POS[1]), 'nota_dx': monta_nota(P['nota_dx'], *NOTA_POS)}
MONT.update({n: sul_fronte(P[n].translate((0, 0, -SEDE_PROF))) for n in TESTO})
D2 = Point(0, ZC+0.005).buffer(R, quad_segs=180).difference(Point(0, ZC).buffer(DIAM_FORO_DISCO_MM/2, quad_segs=40))
DISCO = su_xz(ex(D2, SPESSORE_DISCO_MM), YDR)
FOGLIO = su_xz(ex(quadro(QR_STAMPATO_MM, 0), 0.3), CORNICE_Y+CORNICE_SP-CORNICE_TASCA+0.3)
for n, M in P.items(): P[n] = M.translate(tuple(-np.array(M.bounding_box())[:3]))
def ruota(M): M = M.rotate((0, 0, 90)); return M.translate(tuple(-np.array(M.bounding_box())[:3]))
LAV = {'nero': [['base'], ['stelo'], ['tondo']], 'verde': [['logo_spotify'], ['cornice_qr', 'nota_sx', 'nota_dx'], ['play', 'our', 'song', 'cuore']]}
PIATTI = {}
dim = lambda M: np.array(M.bounding_box()).reshape(2, 3)[1]
for job, righe in LAV.items():
    H = sum(max(dim(P[n])[1] for n in r) for r in righe)+DIST_PEZZI*(len(righe)-1); y = PIATTO/2+H/2; PIATTI[job] = {}
    for r in righe:
        h = max(dim(P[n])[1] for n in r); x = PIATTO/2-(sum(dim(P[n])[0] for n in r)+DIST_PEZZI*(len(r)-1))/2
        for n in r: PIATTI[job][n] = (P[n], (x, y-h/2-dim(P[n])[1]/2, 0)); x += dim(P[n])[0]+DIST_PEZZI
        y -= h+DIST_PEZZI

# ============================== ANTEPRIME (rasterizzatore numpy) ==============================
def raster(objs, Rm, scala, c, W, H):
    zb = np.full((H, W), -1e9, np.float32); idb = np.full((H, W), -1, np.int32); nb = np.zeros((H, W, 3), np.float32)
    for k, (m, _) in enumerate(objs):
        v = (m.vertices-c)@Rm.T; px = np.column_stack([v[:, 0]*scala+W/2, H/2-v[:, 1]*scala, v[:, 2]])
        vis = m.face_normals@Rm[2] > 0; coda = [(f, n) for f, n in zip(px[m.faces[vis]], m.face_normals[vis])]
        while coda:
            f, n = coda.pop(); w_, h_ = np.ptp(f[:, 0]), np.ptp(f[:, 1])
            if w_*h_ > 4000 and abs((f[1, 0]-f[0, 0])*(f[2, 1]-f[0, 1])-(f[2, 0]-f[0, 0])*(f[1, 1]-f[0, 1])) < .5*w_*h_:
                l = [((f[(i+1) % 3]-f[i])[:2]**2).sum() for i in range(3)]; i = int(np.argmax(l)); a, b, c_ = f[i], f[(i+1) % 3], f[(i+2) % 3]; mz = (a+b)/2
                coda += [(np.array([a, mz, c_]), n), (np.array([mz, b, c_]), n)]; continue
            x0, y0 = np.maximum(np.floor(f[:, :2].min(0)), 0).astype(int); x1 = min(int(f[:, 0].max())+1, W-1); y1 = min(int(f[:, 1].max())+1, H-1)
            if x1 < x0 or y1 < y0: continue
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = f.tolist(); d = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
            if abs(d) < 1e-9: continue
            X = np.arange(x0, x1+1, dtype=np.float32)+np.float32(.5); Y = (np.arange(y0, y1+1, dtype=np.float32)+np.float32(.5))[:, None]
            a = ((by-cy)*(X-cx)+(cx-bx)*(Y-cy))/d; b = ((cy-ay)*(X-cx)+(ax-cx)*(Y-cy))/d; g = 1-a-b
            z = a*az+b*bz+g*cz; s = (slice(y0, y1+1), slice(x0, x1+1)); ok = (a >= -1e-6) & (b >= -1e-6) & (g >= -1e-6) & (z > zb[s])
            zb[s][ok] = z[ok]; idb[s][ok] = k; nb[s][ok] = n
    return zb, idb, nb
def vista(az, el):
    a, e = math.radians(az), math.radians(el); f = np.array([math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e)])
    r = np.array([math.cos(a), math.sin(a), 0]); return np.array([r, np.cross(f, r), f])
FOTO = np.asarray(Image.open('foto_disco.jpeg').convert('RGB')).astype(np.float32)
def tinta_disco(p):                                         # etichetta campionata dalla foto vera
    x, z = p[:, 0], p[:, 2]-ZC; r = np.hypot(x, z); col = np.full((len(p), 3), 26.); s = 280/(DIAM_ETICHETTA_MM/2); t = math.radians(3)
    u = 709+s*(x*math.cos(t)+z*math.sin(t)); v = 1077-s*(z*math.cos(t)-x*math.sin(t))
    et = (r < DIAM_ETICHETTA_MM/2) & (p[:, 1] < Y_DISCO); k = FOTO.shape[1]/1500
    col[et] = FOTO[np.clip((v[et]*k).astype(int), 0, FOTO.shape[0]-1), np.clip((u[et]*k).astype(int), 0, FOTO.shape[1]-1)]*1.1
    so = ~et & (r > 50); col[so] += (6*np.sin(r[so]*5)+14*np.abs(np.cos(2*np.arctan2(z[so], x[so])-1.2))**8)[:, None]; return col
def tinta_foglio(p):                                        # segnaposto dichiarato, NON un QR vero
    x, z = p[:, 0], p[:, 2]-BASE_Z-EST/2; c = np.full((len(p), 3), 250.); q = QR_CODICE_MM/2
    d = (np.abs(x) < q) & (np.abs(z) < q); c[d] = 205; e = d & ((np.abs(x) > q-.6) | (np.abs(z) > q-.6)); c[e] = 60
    for sx, sz in ((-1, 1), (1, 1), (-1, -1)):
        k = np.maximum(np.abs(x-sx*(q-4.5)), np.abs(z-sz*(q-4.5))); c[(k < 4.4) & ~((k > 2.8) & (k < 3.6))] = 40
    return c
def render(objs, az, el, W, H, scala=None, centro=None, sfondo=(232, 230, 226), ss=2):
    V = np.vstack([m.vertices for m, _ in objs]); Rm = vista(az, el); q = V@Rm.T; lo, hi = q.min(0), q.max(0)
    scala = scala or min(W/(hi[0]-lo[0]), H/(hi[1]-lo[1]))*.92; c = centro if centro is not None else ((lo+hi)/2)@Rm
    W2, H2 = W*ss, H*ss; zb, idb, nb = raster(objs, Rm, scala*ss, c, W2, H2); img = np.ones((H2, W2, 3))*sfondo
    ys, xs = np.nonzero(idb >= 0); p = np.column_stack([(xs+.5-W2/2)/(scala*ss), (H2/2-ys-.5)/(scala*ss), zb[ys, xs]])@Rm+c
    L = np.array([-.45, -.75, .95]); L /= np.linalg.norm(L); L = L if abs(az) < 91 else L*[-1, -1, 1]
    r = np.cross([0, 0, 1], L); r /= np.linalg.norm(r); Lm = np.array([r, np.cross(L, r), L]); ql = V@Lm.T; cl = ((ql.min(0)+ql.max(0))/2)@Lm
    S = 1400; sl = S/np.ptp(ql[:, :2], axis=0).max()*.96; zs, _, _ = raster(objs, Lm, sl, cl, S, S); pl = (p-cl)@Lm.T
    omb = np.zeros(len(p))
    for dx, dy in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
        omb += zs[np.clip(S/2-pl[:, 1]*sl+dy, 0, S-1).astype(int), np.clip(pl[:, 0]*sl+S/2+dx, 0, S-1).astype(int)] > pl[:, 2]+.9
    n = nb[ys, xs]; dif = np.clip(n@L, 0, 1)*(1-.75*omb/5); hv = L+Rm[2]; hv /= np.linalg.norm(hv); sp = np.clip(n@hv, 0, 1)**30*(1-omb/5)
    col = np.zeros((len(p), 3)); ii = idb[ys, xs]
    for k, (_, t) in enumerate(objs):
        s = ii == k; col[s] = t(p[s]) if callable(t) else t
    img[ys, xs] = col*(.50+.62*dif)[:, None]+(34*sp+10*np.clip(n[:, 2], 0, 1))[:, None]
    z = np.where(zb < -1e8, np.nan, zb); bordo = np.zeros((H2, W2), bool)   # contorni
    for ax in (0, 1):
        j = np.abs(np.diff(np.nan_to_num(z, nan=-500), axis=ax)) > 1.2; k = np.diff(idb, axis=ax) != 0; e = j | k
        bordo[(slice(0, -1), slice(None)) if ax == 0 else (slice(None), slice(0, -1))] |= e
    img[bordo] = img[bordo]*.55
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
FT = lambda s: ImageFont.truetype(FONT_LOGO, s)
def scrivi(im, xy, t, s=26, c=(40, 40, 40)): ImageDraw.Draw(im).text(xy, t, font=FT(s), fill=c)
C = lambda n: VERDE if COLORE[n] == 'verde' else NERO
TM = {n: tm(M) for n, M in MONT.items()}; TAV = tm(cubo(-150, 150, -95, 95, -3, -0.02))
scena = [(TM[n], C(n)) for n in TM]+[(tm(DISCO), tinta_disco), (tm(FOGLIO), tinta_foglio)]
ob = lambda *nn: [(TM[n], C(n)) for n in nn]
CZ = np.array([0, 0, 106.]); VISTE = [('fronte', 0, 2), ('lato destro', 90, 2), ('retro', 180, 8), ("dall'alto", -35, 38)]
esploso = [(m.copy().apply_translation((0, 0, 75 if n in ('stelo', 'tondo', 'logo_spotify') else 0)), C(n)) for n, m in TM.items()]+scena[-2:]
def ob_piatto(job): return [(tm(M.translate(t)), VERDE if job == 'verde' else (92, 92, 98)) for M, t in PIATTI[job].values()]+[(tm(cubo(0, 256, 0, 256, -2, -0.02)), (222, 217, 200))]
LAVORI = [(scena+[(TAV, (176, 138, 104))], 28, 20, 1300, 1500, dict(scala=5.4, centro=np.array([0, 0, 102.])))] \
    + [(scena, a, e, 450, 750, dict(scala=2.4, centro=CZ)) for _, a, e in VISTE] \
    + [(ob_piatto(j), 0, 89.9, 1080, 1100, dict(scala=4.1, centro=np.array([128, 128, 0.]), sfondo=(255, 255, 255))) for j in LAV] \
    + [(ob('logo_spotify', 'stelo')+[scena[-2]], 0, 0, 2000, 760, dict(scala=17, centro=np.array([0, 0, ZC+SIM_Z]))),
       (ob('logo_spotify'), 180, 0, 1000, 420, dict(scala=9, centro=np.array([0, 0, ZC+SIM_Z]))), (ob('logo_spotify'), -25, 30, 1000, 420, dict(scala=9)),
       (ob('base', *TESTO), 0, 0, 2000, 520, dict(scala=23, centro=np.array([0, 0, 10.]))),
       (scena+[(TAV, (176, 138, 104))], 0, 7, 1096, 1168, dict(scala=838/175, centro=np.array([-2.5, 0, ZC-23.5]))),
       (esploso, 28, 15, 1000, 1500, dict(scala=4.3, centro=np.array([0, 0, 145.]))), (ob('stelo', 'tondo', 'logo_spotify'), 215, 15, 700, 1500, dict(scala=5.6))]
tempo('geometria')
def lavora(i): o, a, e, w, h, k = LAVORI[i]; return render(o, a, e, w, h, **k)
STRATI = {'logo_spotify': {'retro': LRETRO, **{f'davanti {n}': g for n, g in LP}}, 'cornice_qr': {'davanti': C_FRONTE, 'retro': C_RETRO}, 'nota_sx': {'unico': N2}, 'nota_dx': {'unico': N2},
          **{n: {'unico': g} for n, g in TESTO.items()}, 'tondo': {'unico': tondo2d()}, 'stelo': {'unico': stelo2d()}}
def regole(n): ss = STRATI[n]; return min((strozzatura(g), k) for k, g in ss.items()), min(spessore_min(g) for g in ss.values()), [diam_inscritto(h) for g in ss.values() for h in fori(g)]
POOL = ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context('fork'))   # i render girano durante i controlli
FUT = {i: POOL.submit(lavora, i) for i in sorted(range(len(LAVORI)), key=lambda i: -LAVORI[i][3]*LAVORI[i][4])}
REGOLE = {n: POOL.submit(regole, n) for n in STRATI}
# ============================== CONTROLLI ==============================
err = []; esiti = []
def check(c, voce, valore=None, richiesto=None):   # registra tutto; una voce fallita rende l'esito NON CONFORME
    esiti.append({'controllo': voce, 'valore': valore, 'richiesto': richiesto, 'conforme': bool(c)})
    if not c: err.append(f'{voce}: {valore} (richiesto {richiesto})')
    return bool(c)
rd = lambda v, n=2: round(float(v), n)
rep = {'pezzi': {}}
for n, M in P.items():
    t = tm(M); t.export(f'{n}.stl'); s = trimesh.load(f'{n}.stl')          # verifica sul file riletto
    spig = np.unique(np.sort(s.edges, axis=1), axis=0, return_counts=True)[1]
    c = s.triangles_center; giu = (s.face_normals[:, 2] < -0.72) & (c[:, 2] > 0.05)
    sedi = giu & (c[:, 1] < 5) & (c[:, 2] < BASE_Z-1) if n == 'base' else np.zeros(len(giu), bool)     # cielo delle sedi: mensola di 1 mm
    d = {'colore': COLORE[n], 'orientazione': ORIENT[n], 'ingombro_mm': [rd(v) for v in s.extents], 'volume_cm3': rd(s.volume/1000), 'watertight': bool(s.is_watertight),
         'manifold': bool((spig == 2).all()), 'corpi': int(s.body_count), 'area_sbalzo_oltre_45_mm2': rd(s.area_faces[giu & ~sedi].sum())}
    if n == 'base': d['area_cielo_sedi_testo_mm2'] = rd(s.area_faces[sedi].sum())
    guscio = min(s.volume, s.area*GUSCIO_MM*0.9); d['massa_stimata_g'] = rd((guscio+(s.volume-guscio)*RIEMPIMENTO if n == 'base' else s.volume)/1000*PLA_G_CM3, 1)
    check(d['watertight'] and d['manifold'] and d['corpi'] == 1, f'{n}: mesh chiusa, manifold, un corpo', d['corpi'], 1)
    check(max(s.extents[:2]) <= PIATTO, f'{n}: sta sul piatto', rd(max(s.extents[:2])), PIATTO)
    check(d['area_sbalzo_oltre_45_mm2'] < 0.5, f'{n}: sbalzi oltre 45 gradi (mm2)', d['area_sbalzo_oltre_45_mm2'], '< 0.5')
    rep['pezzi'][n] = d
# regole 2D: ogni strato distinto di ogni pezzo piatto; il ponte minimo e' bloccante per tutti i verdi
for n in STRATI:
    st_, pi_, fo_ = REGOLE[n].result()
    rep['pezzi'][n]['regole'] = {'ponte_min_mm': rd(st_[0]), 'dove': st_[1], 'pieno_min_mm': pi_, 'foro_min_mm': rd(min(fo_)) if fo_ else None}
    check(st_[0] >= PONTE_MIN, f'{n}: ponte minimo', rd(st_[0]), PONTE_MIN); check(pi_ >= PIENO_MIN, f'{n}: pieno minimo', pi_, PIENO_MIN)
    if fo_: check(min(fo_) >= FORO_MIN, f'{n}: foro minimo', rd(min(fo_)), FORO_MIN)
tempo('.. logo')
# logo
fess = {f'{a}-{b}': rd(ga.distance(gb)) for (a, ga), (b, gb) in zip(LP, LP[1:])}; fess['f-i'] = rd(dict(LP)['f'].distance(dict(LP)['i'])); fess['t-i'] = rd(dict(LP)['t'].distance(dict(LP)['i']))
fmin = min(ga.distance(gb) for i, (_, ga) in enumerate(LP) for _, gb in LP[i+1:]); nuovi = [strozzatura(LRETRO)]
check(fmin >= FESSURA_MIN, 'logo: fessura minima fra lettere', rd(fmin), FESSURA_MIN); check(1.0 <= LOGO_PONTE_SP <= 1.2, 'logo: spessore ponti', LOGO_PONTE_SP, '1.0-1.2')
check(LOGO_MARG['bordo'] > 0 and LOGO_MARG['etichetta'] > 0, 'logo dentro il disco e fuori dall\'etichetta', LOGO_MARG, '> 0')
lw = LFRONTE.bounds[2]-LFRONTE.bounds[0]; check(abs(lw-LOGO_LARGH) < 2, 'logo: larghezza', rd(lw), 'circa 100')
gamba = box(XS0, Z_GANCIO_GIU-ZC, XS1, Z_GANCIO+GANCIO_PONTE-ZC); pieno = unary_union([Polygon(p.exterior) for p in polys(LRETRO)])
vis = [z for z in np.arange(Z_GANCIO_GIU-ZC, R, .1) if not pieno.contains(LineString([(XS0+.05, z), (XS1-.05, z)])) and z < z_bordo(STELO_X)-ZC]
su, giu_ = [z for z in vis if z > SIM_Z], [z for z in vis if z < SIM_Z]; check(not giu_, 'stelo: non sporge sotto il logo', len(giu_), 0)
colla = LRETRO.intersection(gamba).area
rep['logo'] = {'larghezza_mm': rd(lw), 'corpo_font': rd(EM_L), 'fessure_mm': fess, 'fessura_minima_mm': rd(fmin), 'ponti_per_giunzione': N_PONTI, 'margini_mm': LOGO_MARG,
               'stelo_visibile_fra_simbolo_e_bordo_disco_mm': rd(z_bordo(STELO_X)-ZC-SIM_Z-LOGO_SIMBOLO_D/2), 'ponticello_sopra_bordo_disco_mm': rd(Z_GANCIO+GANCIO_PONTE-z_bordo(STELO_X)), 'area_incollaggio_mm2': rd(colla, 1)}
# scritta
sedi_d = min(a.distance(b) for i, a in enumerate(SEDI.values()) for b in list(SEDI.values())[i+1:]); L_ = BASE_Z/math.cos(ANG_BASE); u_ = unary_union(list(SEDI.values())).bounds
check(sedi_d >= PIENO_MIN, 'base: nero fra due sedi', rd(sedi_d), PIENO_MIN); m_ = min(u_[1], L_-SMUSSO_SOPRA-u_[3]); check(m_ >= PIENO_MIN, 'base: nero sopra/sotto le sedi', rd(m_), PIENO_MIN)
check(all(not fori(g) for g in SEDI.values()), 'sedi senza isole nere', 0, 0)
pi_s = min(spessore_min(box(-60, -5, 60, 25).difference(unary_union(list(SEDI.values())))) for _ in (0,)); check(pi_s >= PIENO_MIN, 'base: lame nere fra le lettere', pi_s, PIENO_MIN)
es = lettera('s')
curva = max(0, max(-u_[0], u_[2])-(BASE_X-BASE_Y)/2); curva = BASE_Y/2-math.sqrt((BASE_Y/2)**2-curva**2); check(curva < 0.1, 'testo sul tratto piano (scostamento)', rd(curva, 3), '< 0.1')
s_ap = max(w for w in np.arange(0, 2, .05) if es.buffer(w/2).buffer(-w/2).difference(es.buffer(.03)).area < .25)     # apertura massima che resta libera
rep['scritta'] = {'larghezza_totale_mm': rd(u_[2]-u_[0]-2*GIOCO), 'apertura_occhielli_s_mm': rd(s_ap), 'nero_fra_sedi_mm': rd(sedi_d), 'centratura_mm': rd((u_[0]+u_[2])/2)}
check(s_ap >= FORO_MIN-1e-6, 'occhielli della s aperti', rd(s_ap), FORO_MIN)

tempo('.. interferenze a riposo')
# interferenze a riposo
tutti = dict(MONT, disco=DISCO, foglio_qr=FOGLIO); nn = list(tutti); inter = {}
for i, a in enumerate(nn):
    for b in nn[i+1:]: inter[f'{a}|{b}'] = round((tutti[a] ^ tutti[b]).volume(), 4)+0.0
rep['interferenze_mm3'] = {'coppie_controllate': len(inter), 'massima': max(inter.values()), 'non_nulle': {k: v for k, v in inter.items() if v}}
check(max(inter.values()) < 1e-3, 'interferenza massima (mm3)', max(inter.values()), 0)
def corsa(n, v): return round(bisez(lambda s: (MONT[n].translate(tuple(np.array(v)*s)) ^ MONT['base']).volume() < 1e-5, 2.0), 2)
su_f = (0, math.sin(ANG_BASE), math.cos(ANG_BASE)); neg = lambda v: tuple(-x for x in v); X, Y = (1, 0, 0), (0, 1, 0)
giochi = {f'{n} {k}': corsa(n, v) for n, aa in [('stelo', (X, Y)), ('cornice_qr', (X, Y))]+[(n, (X, su_f)) for n in TESTO] for a, k0 in zip(aa, 'ab') for v, k in ((a, '+'+k0), (neg(a), '-'+k0))}
for k, v in giochi.items(): check(GIOCO-0.03 <= v <= GIOCO+0.08, f'gioco {k}', v, GIOCO)

tempo('.. inclinazioni estreme')
# inclinazioni estreme: pendenza che esaurisce il gioco sull'altezza davvero abbracciata, poi verificata sulla mesh
pareti = unary_union([ALA, SELLA]).buffer(-RAGGIO_INGRESSO).intersection(Point(0, ZC).buffer(R, quad_segs=90)); zb = pareti.bounds
H_D, ZP_D = zb[3]-zb[1], (zb[1]+zb[3])/2
A_D = bisez(lambda a: SPESSORE_DISCO_MM/math.cos(math.radians(a))+H_D*math.tan(math.radians(a)) <= LARGH_SCANALATURA, 10.0)
L_S = COLLARE_Z-(Z_STELO0+1); ZP_S = (COLLARE_Z+Z_STELO0+1)/2; YP_S = (Y_STELO_F+Y_STELO_R)/2
A_S = bisez(lambda a: STELO_SP/math.cos(math.radians(a))+L_S*math.tan(math.radians(a)) <= STELO_SP+2*GIOCO, 10.0)
def incl(M, a, y, z): return M.translate((0, -y, -z)).rotate((a, 0, 0)).translate((0, y, z))        # a > 0: la cima va in avanti (-Y)
SM = {n: MONT[n] for n in ('stelo', 'tondo', 'logo_spotify')}
posa_d = {k: incl(DISCO, k*A_D, Y_DISCO, ZP_D) for k in (-1, 0, 1)}; posa_s = {k: {n: incl(M, k*A_S, YP_S, ZP_S) for n, M in SM.items()} for k in (-1, 0, 1)}
su_y = lambda M: (M ^ cubo(-200, 200, -200, 200, BASE_Z+0.5, 400))     # esclude l'appoggio sul fondo
oltre = min((incl(DISCO, k*(A_D+.15), Y_DISCO, ZP_D) ^ MONT['base']).volume() for k in (-1, 1)); dentro = max((posa_d[k].translate((0, 0, .06)) ^ MONT['base']).volume() for k in (-1, 1))
check(dentro < 0.05 and oltre > 0, 'inclinazione disco confermata sulla mesh', [rd(dentro, 3), rd(oltre, 3)], 'libero al limite, contatto oltre')
s_den, s_olt = max((posa_s[k]['stelo'].translate((0, 0, .06)) ^ MONT['base']).volume() for k in (-1, 1)), min((incl(SM['stelo'], k*(A_S+.1), YP_S, ZP_S) ^ MONT['base']).volume() for k in (-1, 1))
check(s_den < 0.05 and s_olt > 0, 'inclinazione stelo confermata sulla mesh', [rd(s_den, 3), rd(s_olt, 3)], 'libero al limite, contatto oltre')
aria = {}
for kd in (-1, 0, 1):
    for ks in (-1, 0, 1):
        for n in SM: aria[(kd, ks, n)] = posa_d[kd].min_gap(posa_s[ks][n], 30)
aria_min = {n: rd(min(v for k, v in aria.items() if k[2] == n)) for n in SM}; aria_rip = {n: rd(aria[(0, 0, n)]) for n in SM}
check(A_D <= INCLINAZIONE_MAX, 'inclinazione massima disco (gradi)', rd(A_D), INCLINAZIONE_MAX)
for n in ('stelo', 'logo_spotify'): check(aria_min[n] >= ARIA_MIN, f'aria residua disco-{n}, caso peggiore', aria_min[n], ARIA_MIN)
check(aria_min['tondo'] >= TONDO_ARIA_MIN, 'aria disco-tondo, caso peggiore', aria_min['tondo'], TONDO_ARIA_MIN)
altri = min(posa_d[k].min_gap(MONT['cornice_qr'], 60) for k in posa_d)
# supporti
r_in = min(math.hypot(x, z-ZF) for g in (ALA, SELLA) for x, z in g.exterior.segmentize(.3).coords if z > BASE_Z+1); prof_r = RS-r_in
z_ala = ALA.bounds[3]-BASE_Z; check(45 <= z_ala <= 55.01, 'altezza ali sopra la base', rd(z_ala, 1), '45-55'); check(prof_r <= PROF_MAX, 'profondita radiale scanalatura', rd(prof_r), PROF_MAX)
ns = A.scale(N2, 1, math.cos(ANG_FACCIA), origin=(0, 0)); fuori_n = A.translate(ns, *NOTA_POS).difference(ALA.buffer(-0.5)).area; check(fuori_n < 0.01, 'note dentro la faccia dell\'ala con 0,5 mm di margine (mm2 fuori)', rd(fuori_n), 0)
cop = max(0, Z_CORNICE_TOP-(ZC-DIAM_ETICHETTA_MM/2)); check(cop == 0, 'cornice QR non copre l\'etichetta', cop, 0)
bordo_v = (EST-FIN)/2; check(abs(bordo_v-4.2) < .05, 'bordo visibile cornice', rd(bordo_v), 4.2)
visto = Point(0, 0).buffer(DIAM_FORO_DISCO_MM/2).difference(A.translate(tondo2d(), 0, -ZC)).area; check(visto == 0, 'tondo copre tutto il foro (mm2 scoperti)', rd(visto), 0)
tempo('.. sequenza di smontaggio')
# sequenza di smontaggio
fermi = MONT['base']+MONT['cornice_qr']+MONT['nota_sx']+MONT['nota_dx']
for n in TESTO: fermi += MONT[n]
gruppo = MONT['stelo']+MONT['tondo']+MONT['logo_spotify']; passi = np.concatenate([np.arange(0.5, 12, 1.5), np.arange(12, 260, 6.0)])
v1 = max((gruppo.translate((0, 0, h)) ^ (fermi+DISCO)).volume() for h in passi); v2 = max((DISCO.translate((0, 0, h)) ^ fermi).volume() for h in passi)
v0 = max((DISCO.translate((0, 0, h)) ^ (fermi+gruppo)).volume() for h in (5, 10, 40))
a1 = min(gruppo.translate((0, 0, h)).min_gap(DISCO, 30) for h in passi[::3])
check(v1 < 1e-3, 'smontaggio 1: stelo+logo+tondo salgono liberi (mm3)', rd(v1, 4), 0); check(v2 < 1e-3, 'smontaggio 2: poi il disco sale libero (mm3)', rd(v2, 4), 0)
rep['smontaggio'] = {'passo_1_stelo_logo_tondo': 'libero' if v1 < 1e-3 else 'BLOCCATO', 'aria_minima_dal_disco_durante_il_passo_1_mm': rd(a1), 'corsa_per_liberare_la_sede_mm': rd(COLLARE_Z-FONDO_FESSURA, 1),
                     'passo_2_disco': 'libero' if v2 < 1e-3 else 'BLOCCATO', 'disco_bloccato_se_lo_stelo_e_montato': bool(v0 > 1)}
rep['montaggio'] = {'giochi_misurati_mm': giochi, 'gioco_radiale_fondo_mm': GIOCO_RADIALE, 'scanalatura_mm': LARGH_SCANALATURA, 'profondita_radiale_mm': rd(prof_r), 'altezza_ali_mm': rd(z_ala, 1),
    'altezza_abbracciata_mm': rd(H_D), 'inclinazione_disco_gradi': rd(A_D), 'spostamento_cima_disco_mm': rd((Z_DISCO_TOP-ZP_D)*math.sin(math.radians(A_D))), 'inclinazione_stelo_gradi': rd(A_S),
    'spostamento_cima_stelo_mm': rd((Z_GANCIO-ZP_S)*math.sin(math.radians(A_S))), 'aria_a_riposo_mm': aria_rip, 'aria_caso_peggiore_mm': aria_min, 'aria_disco_cornice_mm': rd(altri), 'bordo_visibile_cornice_mm': rd(bordo_v)}
rep['pareti_minime_mm'] = {k: rd(v) for k, v in {'ala davanti in cima (netto labbro)': ALA_PARETE_FRONTE-RAGGIO_INGRESSO, 'ala dietro (netto labbro)': ALA_PARETE_RETRO-RAGGIO_INGRESSO, 'collare': COLLARE_PARETE,
    'fondo sotto stelo': FONDO_FESSURA, 'fondo sotto piede QR': BASE_Z-PIEDE_QR[1]-GIOCO, 'cornice attorno al foglio': CORNICE_PARETE, 'cornice nello spigolo': CORNICE_RAGGIO-(CORNICE_RAGGIO-CORNICE_PARETE)*math.sqrt(2), 'cornice davanti al foglio': CORNICE_SP-CORNICE_TASCA, 'gancio': GANCIO_SP}.items()}
for k, v in rep['pareti_minime_mm'].items(): check(v >= PIENO_MIN, f'parete: {k}', v, PIENO_MIN)

tempo('.. stabilita')
# stabilita'
def stabil(md, fatt=1.0):
    mt = md; c = np.array([0, Y_DISCO, ZC])*md
    for n, M in MONT.items(): m = rep['pezzi'][n]['massa_stimata_g']*(fatt if n == 'base' else 1); c = c+m*tm(M).center_mass; mt += m
    c /= mt; r = BASE_Y/2-SMUSSO_SOTTO; a = (BASE_X-BASE_Y)/2
    ang = [math.degrees(math.atan2(a*abs(d[0])+r-c[:2]@d, c[2])) for d in (np.array([math.cos(math.radians(t)), math.sin(math.radians(t))]) for t in range(360))]
    return {'massa_totale_g': rd(mt, 1), 'baricentro_mm': [rd(v, 1)+0.0 for v in c], 'minimo_gradi': rd(min(ang), 1), 'avanti': rd(ang[270], 1), 'indietro': rd(ang[90], 1)}
rep['stabilita'] = {'nominale': stabil(MASSA_DISCO_G), 'sfavorevole': stabil(55, .6), 'ipotesi': f'PLA {PLA_G_CM3} g/cm3, base al {RIEMPIMENTO:.0%}, disco {MASSA_DISCO_G} g; sfavorevole: base -40%, disco 55 g. Masse stimate, non pesate'}
for k in ('nominale', 'sfavorevole'): check(rep['stabilita'][k]['minimo_gradi'] >= RIBALTAMENTO_MIN, f'ribaltamento {k} (gradi)', rep['stabilita'][k]['minimo_gradi'], RIBALTAMENTO_MIN)
tempo('controlli')

# ---------- piatti e 3MF ----------
rep['piatti'] = {}
for job in LAV:
    k = list(PIATTI[job]); bb = [np.array(M.translate(t).bounding_box()).reshape(2, 3) for M, t in PIATTI[job].values()]
    dist = min(max(max(bb[i][0][a]-bb[j][1][a], bb[j][0][a]-bb[i][1][a]) for a in (0, 1)) for i in range(len(k)) for j in range(i))
    check(dist >= DIST_PEZZI-1e-3, f'{job}: distanza fra i pezzi', rd(dist), DIST_PEZZI); check(min(b[0][:2].min() for b in bb) >= 5 and max(b[1][:2].max() for b in bb) <= PIATTO-5, f'{job}: dentro il piatto', True, True)
    rep['piatti'][job] = {'pezzi': k, 'distanza_minima_mm': rd(dist), 'massa_stimata_g': rd(sum(rep['pezzi'][n]['massa_stimata_g'] for n in k), 1)}
    col = '#%02X%02X%02XFF' % (VERDE if job == 'verde' else (20, 20, 20)); o_, it_ = [], []
    for i, (n, (M, t)) in enumerate(PIATTI[job].items(), 2):
        m = tm(M)
        o_.append(f'<object id="{i}" name="{n}" type="model" pid="1" pindex="0"><mesh><vertices>'+''.join('<vertex x="%.5f" y="%.5f" z="%.5f"/>' % tuple(v) for v in m.vertices)
                  + '</vertices><triangles>'+''.join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in m.faces)+'</triangles></mesh></object>')
        it_.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {t[0]:.4f} {t[1]:.4f} 0"/>')
    with zipfile.ZipFile(f'{job}_A1.3mf', 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="r0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model', f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="it" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><basematerials id="1"><base name="PLA {job}" displaycolor="{col}"/></basematerials>'+''.join(o_)+'</resources><build>'+''.join(it_)+'</build></model>')
    sc = trimesh.load(f'{job}_A1.3mf'); check(len(sc.geometry) == len(k) and all(g.is_watertight for g in sc.geometry.values()), f'{job}_A1.3mf riletto', len(sc.geometry), len(k))
ESITO = 'OK' if not err else 'NON CONFORME'
rep = {'esito': ESITO, 'non_conformi': err, 'misure_disco': 'misurate' if DISCO_MISURATO else 'DA MISURARE (usati valori standard)', 'correzioni_automatiche': correzioni, 'parametri': PARAMETRI,
       'quote': {'centro_disco_z': ZC, 'cima_totale_z': rd(max(Z_DISCO_TOP, Z_GANCIO+GANCIO_PONTE), 1), 'cornice_lato': EST, 'finestra': FIN, 'tasca_foglio': TASCA, 'margine_bianco_visibile': (FIN-QR_CODICE_MM)/2, 'stelo_x': STELO_X}, **rep, 'controlli': esiti}
json.dump(rep, open('report.json', 'w'), indent=1, ensure_ascii=False, default=float)

# ---------- composizione anteprime ----------
IM = [FUT[i].result() for i in range(len(LAVORI))]; POOL.shutdown(); SF = (232, 230, 226)
out = Image.new('RGB', (2200, 1500), SF); out.paste(IM[0], (0, 0))
for i, (t, _, _) in enumerate(VISTE): q = (1300+450*(i % 2), 750*(i//2)); out.paste(IM[1+i], q); scrivi(out, (q[0]+16, q[1]+10), t)
scrivi(out, (24, 18), 'Montaggio con disco simulato (il QR è un segnaposto)'); out.save('preview_montaggio_3d.png', optimize=True)
out = Image.new('RGB', (2200, 1200), (255, 255, 255))
for i, job in enumerate(LAV):
    im = IM[5+i]; d = ImageDraw.Draw(im)
    for n, (M, t) in PIATTI[job].items():
        b = dim(M); x, y = 540+(t[0]-128)*4.1, 550-(t[1]-128)*4.1+4; d.multiline_text((x, y), n+('\n' if b[0] < 45 else '   ')+'×'.join(f'{v:.1f}' for v in b), font=FT(12 if b[0] < 45 else 16), fill=(150, 30, 30))
    out.paste(im, (10+1100*i, 90)); scrivi(out, (30+1100*i, 30), f'{job}_A1.3mf — piatto A1 256×256 mm')
out.save('preview_pezzi.png', optimize=True)
out = Image.new('RGB', (2000, 1860), SF)
for im, q, t in ((IM[7], (0, 50), f'logo {lw:.0f} mm davanti al disco'), (IM[8], (0, 860), f'retro: ponti spessi {LOGO_PONTE_SP} mm'), (IM[9], (1000, 860), 'di tre quarti'), (IM[10], (0, 1330), 'scritta in quattro pezzi, nelle sedi della base')): out.paste(im, q); scrivi(out, (q[0]+24, q[1]-44), t)
out.save('preview_logo.png', optimize=True)
rif = Image.open('riferimento.png').convert('RGB'); out = Image.new('RGB', (2212, 1228), SF); out.paste(rif, (0, 60)); out.paste(IM[11], (1116, 60)); scrivi(out, (24, 14), 'riferimento'); scrivi(out, (1140, 14), 'modello (stessa scala e inquadratura)'); out.save('preview_confronto.png', optimize=True)
out = Image.new('RGB', (1700, 1550), SF); out.paste(IM[12], (0, 50)); out.paste(IM[13], (1000, 50)); scrivi(out, (24, 10), '1) si sfila lo stelo con logo e tondo   2) si toglie il disco'); scrivi(out, (1024, 10), 'gruppo sfilabile, dal retro'); out.save('preview_smontaggio.png', optimize=True)
tempo('render')

# ============================== DOCUMENTI ==============================
pz, mo, q, sb = rep['pezzi'], rep['montaggio'], rep['quote'], rep['stabilita']
def it(v, n=2): return f'{v:.{n}f}'.rstrip('0').rstrip('.').replace('.', ',') if isinstance(v, (int, float)) else str(v)
tab = '\n'.join(f"| `{n}` | {d['colore']} | {' × '.join(it(v, 1) for v in d['ingombro_mm'])} | {d['orientazione']} | {it(d['massa_stimata_g'], 1)} |" for n, d in pz.items())
marg = (QR_STAMPATO_MM-QR_CODICE_MM)/2
open('README_copisteria.md', 'w').write(f"""# QR Spotify: istruzioni per la copisteria

| Voce | Misura |
|---|---|
| Foglietto finito (taglio) | **{it(QR_STAMPATO_MM)} × {it(QR_STAMPATO_MM)} mm**, tolleranza ±0,2 mm, angoli vivi |
| Codice QR (solo i moduli neri) | **{it(QR_CODICE_MM)} × {it(QR_CODICE_MM)} mm**, centrato |
| Margine bianco | **{it(marg)} mm** su ogni lato, già compreso nei {it(QR_STAMPATO_MM)} mm |
| Colore | nero pieno su bianco, nessuno sfondo e nessuna cornice stampata |
| Scala di stampa | **100%**, senza "adatta alla pagina" |

**Supporto consigliato:** cartoncino bianco **opaco** da 160-200 g/m². Va bene anche la carta adesiva opaca, lasciando la pellicola sul retro. Niente lucido né plastificazione lucida: i riflessi disturbano la lettura.
Spessore massimo, colla compresa: **{it(CORNICE_TASCA-0.1)} mm** (la tasca è profonda {it(CORNICE_TASCA)} mm).

**File da portare:** PDF o SVG vettoriale; se è un PNG, almeno 1200 × 1200 px. Chiedere 2-3 copie.

## Come preparare il QR
1. In Spotify: brano → Condividi → Copia link. Togliere dal link tutto ciò che segue `?` (compreso `?si=...`): il codice resta più semplice da leggere.
2. Creare un QR **statico** da quel link, correzione errori **M**, senza logo al centro.
3. Serve un QR normale (quadrato), non lo "Spotify Code" a barre.
4. **Provarlo con il telefono prima di stampare** e di nuovo sul foglietto, prima di incollarlo.

## Come va nella cornice
Cornice di {it(EST)} mm di lato, tasca sul retro {it(TASCA)} × {it(TASCA)} mm. La finestra davanti è {it(FIN)} × {it(FIN)} mm: copre {it(CORNICE_BATTUTA)} mm di foglio per lato e lascia visibili {it(q['margine_bianco_visibile'])} mm di bianco attorno al codice.
Il foglietto si inserisce da dietro, con il lato stampato verso la finestra: la colla va messa solo sulla fascia di {it(CORNICE_BATTUTA)} mm che appoggia sulla cornice. In alternativa, fermare i bordi da dietro con nastro sottile.
""")
corr = '\n'.join(f'- {c.replace("mm2", "mm²")}' for c in correzioni) or '- nessuna'
nc = '\n'.join(f'- {e}' for e in err) or '- nessuna'
mis = 'misurate' if DISCO_MISURATO else '**DA MISURARE**: usati i valori standard'
open('CONTESTO.md', 'w').write(f"""# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Tutti i controlli, voce per voce, sono in `report.json`._

**Esito controlli: {ESITO}** ({sum(e['conforme'] for e in esiti)} voci conformi su {len(esiti)})

## Misure del disco: {mis}
- Diametro {it(DIAMETRO_DISCO_MM)} mm, spessore massimo al bordo {it(SPESSORE_DISCO_MM)} mm.
- Misurare con un calibro, scrivere i valori in testa a `genera.py`, mettere `DISCO_MISURATO = True` e rilanciare. La scanalatura si adegua (spessore + 0,6 mm).

## Obiettivo
Portadisco stampato in 3D per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, ispirato a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore. Il disco non si stampa. Il QR è stampato in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ {it(PIENO_MIN)} mm, foro ≥ {it(FORO_MIN)} mm, ponti ≥ {it(PONTE_MIN)} mm (bloccante su tutti i verdi), fessure del logo ≥ {it(FESSURA_MIN)} mm, gioco {it(GIOCO)} mm per lato, nessun supporto, ribaltamento ≥ {it(RIBALTAMENTO_MIN)}°, interferenza 0. Se una voce non è rispettata l'esito diventa NON CONFORME.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
{tab}

STL e 3MF sono già orientati così.

## Come funziona
- **Disco:** appoggia sul fondo della scanalatura ({it(LARGH_SCANALATURA)} mm, profonda al massimo {it(mo['profondita_radiale_mm'])} mm) fra due ali alte {it(mo['altezza_ali_mm'], 1)} mm e una sella centrale nascosta dietro il QR. Oscilla al massimo di {it(mo['inclinazione_disco_gradi'])}° per verso.
- **Stelo a gancio:** non è incollato alla base. Sale dietro il disco, lo scavalca e scende dietro il simbolo Spotify. La sede è lunga {it(COLLARE_Z-FONDO_FESSURA, 1)} mm.
- **Tondo nero:** incollato davanti allo stelo, chiude la vista dal foro. Ha una linguetta perché lo stelo sta a sinistra (x = {it(STELO_X, 1)} mm), dietro il simbolo.
- **Aria disco-stelo** con le inclinazioni estreme sommate: {it(mo['aria_caso_peggiore_mm']['stelo'])} mm; disco-logo {it(mo['aria_caso_peggiore_mm']['logo_spotify'])} mm; disco-tondo {it(mo['aria_caso_peggiore_mm']['tondo'])} mm.
- **Stabilità:** ribaltamento minimo {it(sb['nominale']['minimo_gradi'], 1)}°, {it(sb['sfavorevole']['minimo_gradi'], 1)}° nel caso sfavorevole. {sb['ipotesi']}.

## Togliere il disco
1. Sfilare verso l'alto lo stelo, con logo e tondo, tenendolo dal ponticello o dal simbolo, **mai dalle lettere**. Dopo {it(COLLARE_Z-FONDO_FESSURA, 0)} mm la sede è libera; continuare finché il tondo ha superato il disco.
2. Sollevare il disco.

Con lo stelo montato il disco è bloccato: non forzarlo.

## Non conformità
{nc}

## Scelte da conoscere
- Lo stelo è dietro il simbolo e non al centro: è il punto in cui il logo arriva più vicino al bordo. Resta scoperto per {it(rep['logo']['stelo_visibile_fra_simbolo_e_bordo_disco_mm'], 1)} mm fra simbolo e bordo, più il ponticello ({it(rep['logo']['ponticello_sopra_bordo_disco_mm'], 1)} mm sopra il bordo). Al centro sarebbe rimasto scoperto per oltre 20 mm.
- A destra c'è un blocco basso simmetrico alla sede dello stelo: è solo estetico.
- Il cielo delle sedi della scritta è una mensola di {it(SEDE_PROF)} mm: si stampa senza supporti. Tenerli **disattivati** anche se lo slicer li propone.
- Il bordo luminoso del riferimento non è riprodotto.

## Correzioni automatiche dello script
{corr}

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 (stelo: 5) | 4 |
| Riempimento | {it(RIEMPIMENTO*100)}% gyroid (stelo e tondo: 100%) | 100% |
| Supporti | no | no |
| Brim | no (stelo: 3 mm se si solleva) | no |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Montaggio
1. Provare tutto **a secco**, disco compreso. Lo stelo deve scorrere senza forzare: se è duro, carteggiarlo.
2. Incollare il foglio QR nella cornice, poi la cornice nella fessura anteriore.
3. Incollare "Play", "our", "song", il cuore e le due note.
4. Con lo stelo nella sede e il disco montato, segnare a matita dove vanno tondo (centrato sul foro) e logo (simbolo centrato sulla gamba anteriore, bordo alto {it(LOGO_MARG['bordo'], 1)} mm dentro il bordo del disco).
5. **Togliere il disco**, poi incollare tondo e logo allo stelo. Non incollare lo stelo alla base.
6. Rimettere il disco solo a colla asciutta: i vapori di cianoacrilato possono lasciare un velo bianco.

## Punti aperti
- Disco: {mis}.
- Il logo è fissato allo stelo solo dal simbolo ({it(rep['logo']['area_incollaggio_mm2'], 0)} mm²) e le lettere sono unite da ponti spessi {it(LOGO_PONTE_SP)} mm: è la parte più delicata, non va usata come maniglia.
- Non provato nello slicer né stampato. Consigliata prima una prova della parola "song", il pezzo più fine.
- Link del brano da scegliere e QR da creare.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
""")
tempo('fine')
print(ESITO); print('\n'.join(err))
sys.exit(0 if ESITO == 'OK' else 1)
