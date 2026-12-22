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
DIAMETRO_DISCO_MM   = 175.0
SPESSORE_DISCO_MM   = 2.0
DIAM_ETICHETTA_MM   = 90.0    # misurato in proporzione su foto_disco.jpeg (~89,5)
DIAM_FORO_DISCO_MM  = 38.0
QR_STAMPATO_MM      = 50.0    # foglio totale, margine bianco incluso
QR_CODICE_MM        = 36.0    # lato del solo codice (moduli neri)
GIOCO               = 0.2     # per lato
# base
BASE_X, BASE_Y, BASE_Z = 156.0, 76.0, 14.0
SMUSSO_SOTTO, SMUSSO_SOPRA = 0.5, 0.6
# scanalatura
LARGH_SCANALATURA   = 2.6
PROF_SCANALATURA    = 22.0    # radiale, dal bordo del disco
SMUSSO_INGRESSO     = 1.0
Y_DISCO             = 4.0     # piano medio del disco
GIOCO_CORNICE_ETICH = 0.6     # aria (in vista frontale) fra cornice QR ed etichetta
# supporti
SUP_X_INTERNO, SUP_X_ESTERNO_BASSO = 33.0, 64.0
SUP_PUNTA           = (79.0, 95.0)
SUP_CURVA           = ((33.0, 17.0), (45.0, 42.0))   # inizio e controllo della curva interna
SUP_PARETE_RETRO, SUP_PARETE_FRONTE_ALTO = 4.0, 3.3
SUP_Y_FRONTE_BASSO  = -16.0
# cornice QR
CORNICE_SP, CORNICE_BORDO, CORNICE_TASCA = 3.0, 4.0, 0.6
CORNICE_BATTUTA     = 2.0     # quanto il foglio e' coperto davanti, per lato
CORNICE_Y           = -20.0   # faccia frontale
PIEDE_QR            = (30.0, 8.0)   # larghezza, lunghezza
# stelo
STELO_L, STELO_SP   = 10.0, 6.0
STELO_SOPRA_DISCO   = 30.0
STELO_DIST_DISCO    = 5.0     # aria retro disco -> stelo (logo 3 mm + 2: il disco si sfila)
TORRETTA_Z          = 30.0    # collare sulla base che allunga la fessura dello stelo
TORRETTA_PARETE     = 2.4
STELO_PIEDE_L       = 24.0
FONDO_FESSURA       = 3.8
# logo
LOGO_SP, LOGO_LARGH, LOGO_SIMBOLO_D = 3.0, 110.0, 31.0
LOGO_BARRETTA       = (2.6, 3.0, 3.4)    # luce, altezza, quota sul centro del simbolo
LOGO_SOPRA_DISCO    = 1.5
FONT_LOGO           = 'font/Poppins-Bold.ttf'
# targhetta
TARGA_SP, TARGA_TASCA, TARGA_TESTO = 2.0, 1.0, 'Play our song'
TARGA_LARGH_MAX, TARGA_ALT_MAX = 78.0, 9.15
SOTTOLINEATURA      = 1.5
TARGA_GRASSETTO     = 0.20    # ingrossamento uniforme del carattere, per lato
FONT_TARGA          = 'font/Poppins-SemiBoldItalic.ttf'
# note
NOTA_SP             = 2.0
# regole
PIENO_MIN, FORO_MIN, PONTE_MIN = 1.2, 1.0, 1.5
RIBALTAMENTO_MIN    = 15.0
# masse (stime)
PLA_G_CM3, RIEMPIMENTO, GUSCIO_MM = 1.24, 0.15, 1.0
MASSA_DISCO_G       = 42.0    # tipico 45 giri; 35-50
PIATTO, DIST_PEZZI  = 256.0, 10.0
VERDE, NERO = (30, 190, 84), (44, 44, 47)
# =======================================================================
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
    w = 0.6
    while w < 6 and not parti_sottili(g, w+0.05): w += 0.05
    return round(w, 2)
def risana(g, nome):
    a = g.area; g = g.buffer(0.2).buffer(-0.2)                       # fessure < 0,4 mm fra lettere: non stampabili, si chiudono
    if g.area-a > 0.05: correzioni.append(f'{nome}: fessure sotto 0,4 mm chiuse ({g.area-a:.2f} mm2)')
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

# ---------- quote derivate ----------
EST = QR_STAMPATO_MM + 2*GIOCO + 2*CORNICE_BORDO            # lato esterno cornice
FIN = QR_STAMPATO_MM - 2*CORNICE_BATTUTA                    # finestra
Z_CORNICE_TOP = BASE_Z + EST
ZC = round(Z_CORNICE_TOP + GIOCO_CORNICE_ETICH + DIAM_ETICHETTA_MM/2, 1)   # centro disco
Z_DISCO_TOP = ZC + R
RS = R + GIOCO                                              # raggio fondo scanalatura
Y_STELO_F = Y_DISCO + SPESSORE_DISCO_MM/2 + STELO_DIST_DISCO
Y_STELO_R = Y_STELO_F + STELO_SP

# ---------- 1. BASE ----------
def targa2d():
    def comp(em):
        x = 0; gs = []
        for g, adv in glifi(FONT_TARGA, TARGA_TESTO, em):
            if not g.is_empty: gs.append(A.translate(g, x, 0).buffer(TARGA_GRASSETTO))
            x += adv + 0.035*em
        h = 0.80*em; r = h*0.29
        t = np.linspace(0, 2*math.pi, 160)                  # cuore parametrico
        cu = Polygon([(16*math.sin(a)**3, 13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)) for a in t]).buffer(0)
        k = h/(cu.bounds[3]-cu.bounds[1]); cu = A.scale(cu, k, k, origin=(0, 0))
        cu = A.translate(cu, x+0.12*em-cu.bounds[0], -0.75-cu.bounds[1])
        x0 = gs[0].bounds[0]
        u = box(x0, -SOTTOLINEATURA+0.5, cu.centroid.x+1.6, 0.5)
        return unary_union(gs+[cu, u])
    em = 6.0
    while True:
        b = comp(em+0.05).bounds
        if b[2]-b[0] > TARGA_LARGH_MAX or b[3]-b[1] > TARGA_ALT_MAX: break
        em += 0.05
    g = risana(comp(em), 'targhetta'); b = g.bounds
    return A.translate(g, -(b[0]+b[2])/2, -b[1]), em
T2, EM_T = targa2d()
TW, TH = T2.bounds[2]*2, T2.bounds[3]
Z_TARGA = 1.6 + GIOCO                                       # quota bordo basso targhetta

def sagoma_supporto():
    def pol(r, th): return (r*math.sin(th), ZC - r*math.cos(th))
    d = math.radians; p = [(SUP_X_ESTERNO_BASSO, BASE_Z-4), (SUP_X_INTERNO, BASE_Z-4)]
    q0, q1 = SUP_CURVA; q2 = pol(R-PROF_SCANALATURA-0.6, d(65.5)-0)   # la curva finisce alla profondita' voluta
    p += [tuple((1-t)**2*np.array(q0)+2*t*(1-t)*np.array(q1)+t*t*np.array(q2)) for t in np.linspace(0, 1, 60)]
    p.append(SUP_PUNTA)
    x1, z1 = SUP_PUNTA; x0, z0 = SUP_X_ESTERNO_BASSO, BASE_Z  # fianco esterno curvo
    p += [(x1+(x0-x1)*(1-(1-t)**1.6), z1+(z0-z1)*t) for t in np.linspace(0, 1, 20)[1:]]
    g = Polygon(p).buffer(0)
    return g.buffer(-3).buffer(3).union(box(SUP_X_INTERNO, BASE_Z-4, SUP_X_ESTERNO_BASSO, BASE_Z+2))
SUP = sagoma_supporto()
Y_SR = Y_DISCO + LARGH_SCANALATURA/2 + SUP_PARETE_RETRO
Y_SF_ALTO = Y_DISCO - LARGH_SCANALATURA/2 - SUP_PARETE_FRONTE_ALTO
ANG_FACCIA = math.atan2(Y_SF_ALTO-SUP_Y_FRONTE_BASSO, SUP_PUNTA[1]-BASE_Z)

def base():
    st = LineString([(-(BASE_X-BASE_Y)/2, 0), ((BASE_X-BASE_Y)/2, 0)]).buffer(BASE_Y/2, quad_segs=48)
    def fetta(o, z): return ex(st.buffer(-o) if o else st, 0.001, z)
    H = lambda a, b: m3.Manifold.batch_hull([a, b])
    B = H(fetta(SMUSSO_SOTTO, 0), fetta(0, SMUSSO_SOTTO)) + H(fetta(0, SMUSSO_SOTTO), fetta(0, BASE_Z-SMUSSO_SOPRA-0.001)) \
        + H(fetta(0, BASE_Z-SMUSSO_SOPRA-0.001), fetta(SMUSSO_SOPRA, BASE_Z-0.001))
    prof = Polygon([(SUP_Y_FRONTE_BASSO, BASE_Z), (Y_SF_ALTO, SUP_PUNTA[1]), (Y_SF_ALTO, 130), (Y_SR, 130), (Y_SR, BASE_Z-4), (SUP_Y_FRONTE_BASSO, BASE_Z-4)])
    P = tr(ex(prof, 200, -100), [[0,0,1],[1,0,0],[0,1,0]], (0,0,0))
    # scanalatura: tutto cio' che sta sopra il bordo inferiore del disco
    arco = [(RS*math.sin(t), ZC-RS*math.cos(t)) for t in np.linspace(-math.pi/2, math.pi/2, 400)]
    cut = Polygon(arco+[(RS, 260), (-RS, 260)])
    sopra = su_xz(ex(cut, 40), Y_DISCO+20)
    for s in (1, -1):
        g = SUP if s == 1 else A.scale(SUP, -1, 1, origin=(0, 0))
        B += su_xz(ex(g, 80), 40) ^ P
        # smusso d'ingresso lungo il bordo superiore della scanalatura
        c = [q for q in g.exterior.segmentize(1.0).coords if q[1] > BASE_Z+12 and math.hypot(q[0], q[1]-ZC) < R+1.5]
        vs = []
        for a, b in zip(g.exterior.segmentize(1.0).coords[:-1], g.exterior.segmentize(1.0).coords[1:]):
            if a not in c or b not in c: continue
            dx, dz = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dz)
            if L < 1e-6: continue
            ccw = 1 if g.exterior.is_ccw else -1; n = (dz/L*ccw, -dx/L*ccw)
            w = LARGH_SCANALATURA/2; e = SMUSSO_INGRESSO
            def tri(q): return [(q[0]-n[0]*e, Y_DISCO+v, q[1]-n[1]*e) for v in (-w, w)] + [(q[0]+n[0], Y_DISCO+v, q[1]+n[1]) for v in (-w-e-1, w+e+1)]
            u = (dx/L*.05, dz/L*.05); vs.append(hull2(tri((a[0]-u[0], a[1]-u[1])), tri((b[0]+u[0], b[1]+u[1]))))   # sovrapposti: niente gradini
        B -= m3.Manifold.batch_boolean(vs, m3.OpType.Add) ^ sopra
    B -= su_xz(ex(cut, LARGH_SCANALATURA), Y_DISCO+LARGH_SCANALATURA/2)
    # torretta + fessura stelo
    o = GIOCO+TORRETTA_PARETE
    B += cubo(-STELO_L/2-o, STELO_L/2+o, Y_STELO_F-o, Y_STELO_R+o, BASE_Z-2, TORRETTA_Z)
    B -= cubo(-STELO_L/2-GIOCO, STELO_L/2+GIOCO, Y_STELO_F-GIOCO, Y_STELO_R+GIOCO, FONDO_FESSURA, TORRETTA_Z+1)
    # fessura piede QR
    B -= cubo(-PIEDE_QR[0]/2-GIOCO, PIEDE_QR[0]/2+GIOCO, CORNICE_Y-GIOCO, CORNICE_Y+CORNICE_SP+GIOCO, BASE_Z-PIEDE_QR[1]-GIOCO, BASE_Z+1)
    # tasca targhetta, cielo a 45 gradi
    yf = -BASE_Y/2; x = TW/2+GIOCO; z0 = Z_TARGA-GIOCO; z1 = Z_TARGA+TH+GIOCO
    pr = Polygon([(yf-1, z0), (yf+TARGA_TASCA, z0), (yf+TARGA_TASCA, z1), (yf-1, z1+TARGA_TASCA+1)])
    B -= tr(ex(pr, 2*x, -x), [[0,0,1],[1,0,0],[0,1,0]], (0,0,0))
    return B

# ---------- 2. STELO (sdraiato, retro sul piatto) ----------
Z_STELO0 = FONDO_FESSURA+GIOCO; Z_STELO1 = Z_DISCO_TOP+STELO_SOPRA_DISCO
def stelo2d():
    l, p = STELO_L/2, STELO_PIEDE_L/2; z = TORRETTA_Z
    return Polygon([(-l, Z_STELO0), (l, Z_STELO0), (l, z), (p, z), (p, z+3), (l, z+14), (l, Z_STELO1), (-l, Z_STELO1), (-l, z+14), (-p, z+3), (-p, z), (-l, z)])

# ---------- 3. CORNICE QR (fronte sul piatto) ----------
def cornice():
    q = lambda s, r: box(-s/2+r, BASE_Z+EST/2-s/2+r, s/2-r, BASE_Z+EST/2+s/2-r).buffer(r) if r else box(-s/2, BASE_Z+EST/2-s/2, s/2, BASE_Z+EST/2+s/2)
    fuori = q(EST, 4.0).union(box(-PIEDE_QR[0]/2, BASE_Z-PIEDE_QR[1], PIEDE_QR[0]/2, BASE_Z+1))
    return ex(fuori.difference(q(FIN, 1.0)), CORNICE_SP) - ex(q(QR_STAMPATO_MM+2*GIOCO, 0), 5, CORNICE_SP-CORNICE_TASCA)

# ---------- 4. LOGO ----------
def simbolo():
    k = LOGO_SIMBOLO_D/24; T = lambda x, y: ((x-12)*k, (12-y)*k)
    c = Point(0, 0).buffer(LOGO_SIMBOLO_D/2, quad_segs=64)
    archi = [((4.85,8.25),(12.2,7.45),(19.65,9.75),2.2), ((5.75,12.0),(12.3,11.35),(18.25,13.65),1.8), ((5.7,15.7),(11.6,15.2),(16.95,16.95),1.45)]
    vs = [LineString(arc3(T(*a), T(*b), T(*d))).buffer(w*k/2) for a, b, d, w in archi]
    return c.difference(unary_union(vs)), vs
def logo2d():
    sim, archi = simbolo()
    def parola(em):
        w = None
        for (g, adv), ch in zip(glifi(FONT_LOGO, 'Spotify', em), 'Spotify'):
            if ch == 'i':
                pp = sorted(polys(g), key=lambda p: p.centroid.y); cx = pp[0].centroid.x
                g = unary_union([g, box(cx-1.0, pp[0].bounds[3]-1, cx+1.0, pp[1].centroid.y)])
            if w is None: w = A.translate(g, -g.bounds[0], 0); continue
            d = w.bounds[2]-g.bounds[0]+0.5                # avvicina finche' il collo e' >= ponte minimo
            while len(polys(w.union(A.translate(g, d, 0)).buffer(-(PONTE_MIN+0.1)/2))) > 1: d -= 0.05
            w = w.union(A.translate(g, d, 0))
        return w
    lo, hi = 10.0, 40.0; target = LOGO_LARGH-LOGO_SIMBOLO_D-LOGO_BARRETTA[0]
    for _ in range(14):
        em = (lo+hi)/2; b = parola(em).bounds
        lo, hi = (em, hi) if b[2]-b[0] < target else (lo, em)
    w = parola(lo); cap = 0.35*lo                          # centro maiuscole ~ centro simbolo
    w = A.translate(w, LOGO_SIMBOLO_D/2+LOGO_BARRETTA[0]-w.bounds[0], -cap)
    zb = LOGO_BARRETTA[2]; h = LOGO_BARRETTA[1]/2
    s = w.intersection(box(0, zb-h, LOGO_SIMBOLO_D/2+LOGO_BARRETTA[0]+8, zb+h))
    bar = box(math.sqrt((LOGO_SIMBOLO_D/2)**2-(zb+h)**2)-1.0, zb-h, s.bounds[0]+2.0, zb+h)
    g = risana(unary_union([sim, w, bar]), 'logo')
    return A.translate(g, LOGO_SIMBOLO_D/2-LOGO_LARGH/2, 0), lo, min(LOGO_SIMBOLO_D/2-max(math.hypot(*p) for p in v.exterior.coords) for v in archi)
L2, EM_L, BORDO_ARCHI = logo2d()
Z_LOGO = Z_DISCO_TOP+LOGO_SOPRA_DISCO+LOGO_SIMBOLO_D/2

# ---------- 6. NOTE ----------
def nota2d():
    te = lambda x, y: A.rotate(A.scale(Point(x, y).buffer(1, quad_segs=32), 2.9, 2.2), 20)
    return unary_union([te(-4.6, -7), te(5.0, -5.4), box(-3.6, -7, -1.8, 6.5), box(6.0, -5.4, 7.8, 8.1),
                        Polygon([(-3.6, 4.4), (7.8, 6.3), (7.8, 10), (-3.6, 8.1)])])
N2 = risana(nota2d(), 'nota')
_b = N2.bounds; N2 = A.translate(N2, -(_b[0]+_b[2])/2, -(_b[1]+_b[3])/2)
def monta_nota(M, x, z):                                    # appoggiata alla faccia inclinata
    c, s = math.cos(ANG_FACCIA), math.sin(ANG_FACCIA)
    y = SUP_Y_FRONTE_BASSO+(z-BASE_Z)*math.tan(ANG_FACCIA)
    return tr(M, [[1,0,0],[0,s,-c],[0,c,s]], (x, y, z))
NOTA_POS = (49.5, 31.0)

# ---------- costruzione ----------
P = {'base': base(), 'stelo': ex(stelo2d(), STELO_SP), 'cornice_qr': cornice(), 'logo_spotify': ex(L2, LOGO_SP),
     'targhetta': ex(T2, TARGA_SP), 'nota_sx': ex(N2, NOTA_SP), 'nota_dx': ex(N2, NOTA_SP)}
COLORE = {k: 'nero' if k in ('base', 'stelo') else 'verde' for k in P}
ORIENT = {'base': 'fondo sul piatto', 'stelo': 'sdraiato, faccia posteriore sul piatto (strati lungo l\'asta)',
          'cornice_qr': 'faccia frontale sul piatto (tasca del foglio verso l\'alto)', 'logo_spotify': 'retro sul piatto, faccia a vista in alto',
          'targhetta': 'retro sul piatto, faccia a vista in alto', 'nota_sx': 'retro sul piatto', 'nota_dx': 'retro sul piatto'}
MONT = {'base': P['base'], 'stelo': su_xz(P['stelo'], Y_STELO_R), 'cornice_qr': cornice_xz(P['cornice_qr'], CORNICE_Y),
        'logo_spotify': su_xz(P['logo_spotify'], Y_STELO_F).translate((0, 0, Z_LOGO)),
        'targhetta': su_xz(P['targhetta'], -BASE_Y/2+TARGA_TASCA).translate((0, 0, Z_TARGA)),
        'nota_sx': monta_nota(P['nota_sx'], -NOTA_POS[0], NOTA_POS[1]), 'nota_dx': monta_nota(P['nota_dx'], *NOTA_POS)}
D2 = Point(0, ZC).buffer(R, quad_segs=90).difference(Point(0, ZC).buffer(DIAM_FORO_DISCO_MM/2, quad_segs=40))
DISCO = su_xz(ex(D2, SPESSORE_DISCO_MM), Y_DISCO+SPESSORE_DISCO_MM/2)
FOGLIO = su_xz(ex(box(-QR_STAMPATO_MM/2, BASE_Z+EST/2-QR_STAMPATO_MM/2, QR_STAMPATO_MM/2, BASE_Z+EST/2+QR_STAMPATO_MM/2), 0.3), CORNICE_Y+CORNICE_SP-CORNICE_TASCA+0.3)

for n, M in P.items(): P[n] = M.translate(tuple(-np.array(M.bounding_box())[:3]))   # origine sull'angolo, z = 0
# ---------- piatti e 3MF ----------
def ruota(M):
    M = M.rotate((0, 0, 90)); b = np.array(M.bounding_box()).reshape(2, 3); return M.translate(tuple(-b[0]))
LAV = {'nero': [['base'], ['stelo']], 'verde': [['logo_spotify'], ['cornice_qr', 'nota_sx', 'nota_dx'], ['targhetta']]}
PIATTI = {}
for job, righe in LAV.items():
    R_ = [[(n, ruota(P[n]) if n == 'stelo' else P[n]) for n in r] for r in righe]
    dim = lambda M: np.array(M.bounding_box()).reshape(2, 3)[1]
    H = sum(max(dim(M)[1] for _, M in r) for r in R_)+DIST_PEZZI*(len(R_)-1); y = PIATTO/2+H/2; PIATTI[job] = {}
    for r in R_:
        h = max(dim(M)[1] for _, M in r); W = sum(dim(M)[0] for _, M in r)+DIST_PEZZI*(len(r)-1); x = PIATTO/2-W/2
        for n, M in r: PIATTI[job][n] = (M, (x, y-h/2-dim(M)[1]/2, 0)); x += dim(M)[0]+DIST_PEZZI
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
VISTE = [('fronte', 0, 2), ('lato destro', 90, 2), ('retro', 180, 8), ("dall'alto", -35, 38)]
def ob_piatto(job): return [(tm(M.translate(t)), VERDE if job == 'verde' else (92, 92, 98)) for M, t in PIATTI[job].values()]+[(tm(cubo(0, 256, 0, 256, -2, -0.02)), (222, 217, 200))]
LAVORI = [(scena+[(TAV, (176, 138, 104))], 28, 20, 1300, 1500, dict(scala=4.9, centro=np.array([0, 0, 116.])))] \
    + [(scena, a, e, 450, 750, dict(scala=2.35, centro=np.array([0, 0, 119.]))) for _, a, e in VISTE] \
    + [(ob_piatto(j), 0, 89.9, 1080, 1100, dict(scala=4.1, centro=np.array([128, 128, 0.]), sfondo=(255, 255, 255))) for j in LAV] \
    + [([(TM['logo_spotify'], VERDE), (TM['stelo'], NERO)], 0, 0, 2000, 620, dict(scala=17, centro=np.array([0, 0, Z_LOGO]))),
       ([(TM['base'], NERO), (TM['targhetta'], VERDE)], 0, 0, 2000, 460, dict(scala=23, centro=np.array([0, 0, 8.])))]
tempo('scene')
def lavora(i): t = time.time(); o, a, e, w, h, k = LAVORI[i]; im = render(o, a, e, w, h, **k); tempo(f'render {i}: {time.time()-t:.1f}s'); return im
POOL = ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context('fork'))   # i render girano durante i controlli
FUT = {i: POOL.submit(lavora, i) for i in sorted(range(len(LAVORI)), key=lambda i: -LAVORI[i][3]*LAVORI[i][4])}
tempo('geometria')
# ---------- controlli ----------
err = []
def check(c, msg):
    if not c: err.append(msg)
    return bool(c)
rep = {"pezzi": {}}
for n, M in P.items():
    t = tm(M); t.export(f'{n}.stl'); s = trimesh.load(f'{n}.stl')         # verifica sul file riletto
    spig = np.unique(np.sort(s.edges, axis=1), axis=0, return_counts=True)[1]
    # sbalzi: facce rivolte in basso oltre 45 gradi, non sul piatto
    nz = s.face_normals[:, 2]; giu = (nz < -0.72) & (s.triangles_center[:, 2] > 0.05)
    d = {'colore': COLORE[n], 'orientazione': ORIENT[n], 'ingombro_mm': [round(float(v), 2) for v in s.extents],
         'volume_cm3': round(float(s.volume)/1000, 2), 'watertight': bool(s.is_watertight), 'manifold': bool((spig == 2).all()),
         'corpi': int(s.body_count), 'triangoli': len(s.faces), 'area_sbalzo_oltre_45_mm2': round(float(s.area_faces[giu].sum()), 2)}
    guscio = min(s.volume, s.area*GUSCIO_MM*0.9); d['massa_stimata_g'] = round((guscio+(s.volume-guscio)*RIEMPIMENTO)/1000*PLA_G_CM3, 1)
    if COLORE[n] == 'verde' : d['massa_stimata_g'] = round(s.volume/1000*PLA_G_CM3, 1)
    check(d['watertight'] and d['manifold'] and d['corpi'] == 1, f'{n}: mesh non valida'); check(max(s.extents[:2]) <= PIATTO, f'{n}: non sta sul piatto')
    check(d['area_sbalzo_oltre_45_mm2'] < 0.5, f'{n}: sbalzi {d["area_sbalzo_oltre_45_mm2"]} mm2')
    rep['pezzi'][n] = d
for n, g in (('logo_spotify', L2), ('targhetta', T2), ('nota_sx', N2)):
    fo = [diam_inscritto(h) for h in fori(g)]
    d = {'pieno_min_mm': spessore_min(g), 'foro_min_mm': round(min(fo), 2) if fo else None, 'numero_fori': len(fo), 'corpo_unico': len(polys(g)) == 1,
         'resta_unito_erodendo_ponte_mm': None}
    w = 1.0
    while len(polys(g.buffer(-(w+.05)/2))) == 1 and w < 4: w += .05
    d['resta_unito_erodendo_ponte_mm'] = round(w, 2)
    check(d['pieno_min_mm'] >= PIENO_MIN-0.01 and (not fo or min(fo) >= FORO_MIN) and d['corpo_unico'], f'{n}: regole 2D {d}')
    check(w >= PIENO_MIN-.01, f'{n}: strozzatura {w:.2f} mm')
    if n == 'logo_spotify': check(w >= PONTE_MIN-.01, f'{n}: ponte {w}'); d['archi_distanza_bordo_mm'] = round(BORDO_ARCHI, 2); check(BORDO_ARCHI >= 1.5, 'archi vicini al bordo')
    rep['pezzi'][n]['regole'] = d
rep['pezzi']['nota_dx']['regole'] = rep['pezzi']['nota_sx']['regole']

tutti = dict(MONT, disco=DISCO, foglio_qr=FOGLIO); nn = list(tutti); inter = {}
for i, a in enumerate(nn):
    for b in nn[i+1:]:
        v = (tutti[a] ^ tutti[b]).volume(); inter[f'{a}|{b}'] = round(v, 4)+0.0; check(v < 1e-3, f'interferenza {a}|{b} = {v:.4f} mm3')
rep['interferenze_mm3'] = {'coppie_controllate': len(inter), 'massima': max(inter.values()), 'non_nulle': {k: v for k, v in inter.items() if v}}
gap = lambda a, b, L=60: round(tutti[a].min_gap(tutti[b], L), 3)
# disco appoggiato: scende finche' tocca il fondo
giu = bisez(lambda h: (DISCO.translate((0, 0, -h)) ^ MONT['base']).volume() < 1e-4, 5.0)
# inclinazione massima avanti/indietro nella scanalatura
def inclina(a):
    z0 = ZC-R; return DISCO.translate((0, -Y_DISCO, -z0)).rotate((a, 0, 0)).translate((0, Y_DISCO, z0))
fissi = MONT['stelo']+MONT['logo_spotify']+MONT['cornice_qr']
def max_incl(s):
    return bisez(lambda a: (inclina(s*a) ^ MONT['base']).volume() < 1e-3, 10.0)
ia, ir = max_incl(1), max_incl(-1)
tocca = max((inclina(ia) ^ fissi).volume(), (inclina(-ir) ^ fissi).volume()); check(tocca < 1e-3, 'il disco inclinato tocca stelo/logo/cornice')
sfila = max((DISCO.translate((0, 0, h)) ^ (MONT['base']+fissi)).volume() for h in np.arange(0, 200, 4.0)); check(sfila < 1e-3, 'il disco non si sfila verso l\'alto')
anello = su_xz(ex(Point(0, ZC).buffer(DIAM_ETICHETTA_MM/2), 40), Y_DISCO+20); et = (anello ^ MONT['base']).volume(); check(et < 1e-6, 'base sull\'etichetta')
# profondita' effettiva della scanalatura e area di incollaggio
prof = max(R-math.hypot(x, z-ZC) for x, z in SUP.exterior.segmentize(0.2).coords if z > ZC-R)
colla = A.translate(L2, 0, Z_LOGO).intersection(stelo2d()).area
nfaccia = A.translate(N2, NOTA_POS[0], NOTA_POS[1])        # proiezione: la nota deve cadere sulla faccia
nota_su = nfaccia.difference(SUP).area; check(nota_su < 0.01, f'la nota sborda dal supporto di {nota_su:.2f} mm2')
rep['montaggio'] = {'giochi_mm': {
    'disco-base (minimo)': gap('disco', 'base'), 'scanalatura per faccia': round((LARGH_SCANALATURA-SPESSORE_DISCO_MM)/2, 3),
    'stelo-fessura per lato': GIOCO, 'piede QR-fessura per lato': GIOCO, 'targhetta-tasca per lato': GIOCO, 'foglio QR-tasca per lato': GIOCO,
    'disco-stelo': gap('disco', 'stelo'), 'disco-logo': gap('disco', 'logo_spotify'), 'disco-cornice QR': gap('disco', 'cornice_qr'), 'cornice QR-supporti (X)': round(SUP_X_INTERNO-EST/2, 2)},
    'discesa_disco_in_appoggio_mm': round(giu, 2), 'inclinazione_max_disco_gradi': {'avanti': round(ia, 2), 'indietro': round(ir, 2)},
    'spostamento_bordo_superiore_mm': {'avanti': round(2*R*math.sin(math.radians(ia)), 1), 'indietro': round(2*R*math.sin(math.radians(ir)), 1)},
    'disco_inclinato_tocca_altri_pezzi': tocca >= 1e-3, 'disco_sfilabile_verticalmente': sfila < 1e-3,
    'profondita_scanalatura_radiale_mm': round(prof, 1), 'distanza_supporti_etichetta_mm': round(R-prof-DIAM_ETICHETTA_MM/2, 1),
    'cornice_copre_etichetta_mm': round(max(0, Z_CORNICE_TOP-(ZC-DIAM_ETICHETTA_MM/2)), 2), 'area_incollaggio_logo_stelo_mm2': round(colla, 1)}
check(abs(prof-PROF_SCANALATURA) < 1.5, 'profondita scanalatura')
# giochi reali misurati spostando i pezzi nelle loro sedi
def corsa(n, v):
    return round(bisez(lambda s: (MONT[n].translate(tuple(np.array(v)*s)) ^ MONT['base']).volume() < 1e-5, 2.0), 2)
rep['montaggio']['corsa_misurata_mm'] = {f'{n} {a}': corsa(n, v) for n, vv in (('stelo', {'+x': (1,0,0), '-x': (-1,0,0), '+y': (0,1,0), '-y': (0,-1,0)}),
    ('cornice_qr', {'+x': (1,0,0), '-x': (-1,0,0), '+y': (0,1,0), '-y': (0,-1,0)}), ('targhetta', {'+x': (1,0,0), '-x': (-1,0,0), '+z': (0,0,1), '-z': (0,0,-1)})) for a, v in vv.items()}
for k, v in rep['montaggio']['corsa_misurata_mm'].items(): check(abs(v-GIOCO) < 0.05, f'gioco {k} = {v}')

rep['pareti_minime_mm'] = {'supporto fronte in cima (netto smusso)': SUP_PARETE_FRONTE_ALTO-SMUSSO_INGRESSO, 'supporto retro (netto smusso)': SUP_PARETE_RETRO-SMUSSO_INGRESSO,
    'torretta stelo': TORRETTA_PARETE, 'fondo sotto stelo': FONDO_FESSURA, 'fondo sotto piede QR': BASE_Z-PIEDE_QR[1]-GIOCO, 'fronte cornice davanti al foglio': CORNICE_SP-CORNICE_TASCA,
    'cornice attorno alla tasca': CORNICE_BORDO, 'bordo sopra tasca targhetta': BASE_Z-SMUSSO_SOPRA-(Z_TARGA+TH+GIOCO+TARGA_TASCA), 'bordo sotto tasca targhetta': Z_TARGA-GIOCO}
rep['pareti_minime_mm'] = {k: round(v, 2) for k, v in rep['pareti_minime_mm'].items()}
for k, v in rep['pareti_minime_mm'].items(): check(v >= PIENO_MIN, f'parete {k} = {v}')
b_ = MONT['base'].bounding_box(); check(abs(b_[0]+b_[3]) < 0.02, 'base non simmetrica')

# stabilita'
def stabil(md, fatt=1.0):
    mt = md; c = np.array([0, Y_DISCO, ZC])*md
    for n, M in MONT.items():
        m = rep['pezzi'][n]['massa_stimata_g']*(fatt if n == 'base' else 1); c = c+m*tm(M).center_mass; mt += m
    c /= mt; r = BASE_Y/2-SMUSSO_SOTTO; a = (BASE_X-BASE_Y)/2; best = 1e9; ang = {}
    for t in range(360):
        d = np.array([math.cos(math.radians(t)), math.sin(math.radians(t))]); s = a*abs(d[0])+r-c[:2]@d   # funzione di supporto dello stadio
        g = math.degrees(math.atan2(s, c[2])); best = min(best, g)
        if t in (0, 90, 180, 270): ang[{0: 'destra', 90: 'indietro', 180: 'sinistra', 270: 'avanti'}[t]] = round(g, 1)
    return {'massa_totale_g': round(mt, 1), 'baricentro_mm': [round(float(v), 1)+0.0 for v in c], 'angolo_ribaltamento_gradi': ang, 'minimo_gradi': round(best, 1)}
rep['stabilita'] = {'nominale': stabil(MASSA_DISCO_G), 'caso_peggiore (base -40%, disco 55 g)': stabil(55, .6), 'soglia_gradi': RIBALTAMENTO_MIN,
                    'ipotesi': f'PLA {PLA_G_CM3} g/cm3, riempimento {RIEMPIMENTO:.0%}, disco {MASSA_DISCO_G} g: masse stimate, non pesate'}
for k in list(rep['stabilita'])[:2]: check(rep['stabilita'][k]['minimo_gradi'] >= RIBALTAMENTO_MIN, 'ribaltamento '+k)

tempo('controlli')
# ---------- controllo piatti e 3MF ----------
for job in LAV:
    pos = {n: M.translate(t) for n, (M, t) in PIATTI[job].items()}; k = list(pos)
    bb = [np.array(m.bounding_box()).reshape(2, 3) for m in pos.values()]
    dist = [max(max(bb[i][0][a]-bb[j][1][a], bb[j][0][a]-bb[i][1][a]) for a in (0, 1)) for i in range(len(k)) for j in range(i)]
    check(min(dist) >= DIST_PEZZI-1e-3, f'{job}: distanza pezzi {min(dist)}'); check(min(b[0][:2].min() for b in bb) >= 5 and max(b[1][:2].max() for b in bb) <= PIATTO-5, f'{job}: fuori piatto')
    rep.setdefault('piatti', {})[job] = {'pezzi': k, 'distanza_minima_mm': round(float(min(dist)), 2), 'ingombro_mm': [round(float(max(b[1][a] for b in bb)-min(b[0][a] for b in bb)), 1) for a in (0, 1)],
        'massa_stimata_g': round(sum(rep['pezzi'][n]['massa_stimata_g'] for n in k), 1)}
    col = '#%02X%02X%02XFF' % (VERDE if job == 'verde' else (20, 20, 20)); ob, it = [], []
    for i, (n, (M, t)) in enumerate(PIATTI[job].items(), 2):
        m = tm(M)
        ob.append(f'<object id="{i}" name="{n}" type="model" pid="1" pindex="0"><mesh><vertices>'+''.join('<vertex x="%.5f" y="%.5f" z="%.5f"/>' % tuple(v) for v in m.vertices)
                  + '</vertices><triangles>'+''.join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in m.faces)+'</triangles></mesh></object>')
        it.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {t[0]:.4f} {t[1]:.4f} 0"/>')
    with zipfile.ZipFile(f'{job}_A1.3mf', 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="r0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model', f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="it" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><basematerials id="1"><base name="PLA {job}" displaycolor="{col}"/></basematerials>'+''.join(ob)+'</resources><build>'+''.join(it)+'</build></model>')
    sc = trimesh.load(f'{job}_A1.3mf'); check(len(sc.geometry) == len(k) and all(g.is_watertight for g in sc.geometry.values()), f'{job}_A1.3mf non rileggibile')

rep = {'esito': 'OK' if not err else 'ERRORI', 'errori': err, 'correzioni_automatiche': correzioni,
       'parametri': {k: v for k, v in list(globals().items()) if k.isupper() and isinstance(v, (int, float, str, tuple)) and k not in ('QUI', 'EST', 'FIN', 'RS', 'R', 'TW', 'TH')},
       'quote': {'centro_disco_z': ZC, 'cima_disco_z': Z_DISCO_TOP, 'cima_totale_z': round(max(Z_STELO1, Z_LOGO+LOGO_SIMBOLO_D/2), 1), 'cornice_lato_esterno': EST, 'cornice_finestra': FIN, 'tasca_foglio': QR_STAMPATO_MM+2*GIOCO,
                 'margine_bianco_visibile': (FIN-QR_CODICE_MM)/2, 'targhetta_mm': [round(TW, 1), round(TH, 1)], 'corpo_font_logo': round(EM_L, 2), 'corpo_font_targhetta': round(EM_T, 2), 'inclinazione_faccia_note_gradi': round(math.degrees(ANG_FACCIA), 1)}, **rep}
json.dump(rep, open('report.json', 'w'), indent=1, ensure_ascii=False, default=float)

IM = [FUT[i].result() for i in range(len(LAVORI))]; POOL.shutdown()
tempo('render')
out = Image.new('RGB', (2200, 1500), (232, 230, 226)); out.paste(IM[0], (0, 0))
for i, (t, _, _) in enumerate(VISTE):
    q = (1300+450*(i % 2), 750*(i//2)); out.paste(IM[1+i], q); scrivi(out, (q[0]+16, q[1]+10), t)
scrivi(out, (24, 18), 'Montaggio con disco simulato (il QR è un segnaposto)'); out.save('preview_montaggio_3d.png', optimize=True)
out = Image.new('RGB', (2200, 1200), (255, 255, 255))
for i, job in enumerate(LAV):
    im = IM[5+i]; d = ImageDraw.Draw(im)
    for n, (M, t) in PIATTI[job].items():
        b = np.array(M.bounding_box()).reshape(2, 3)[1]; x, y = 540+(t[0]-128)*4.1, 550-(t[1]-128)*4.1+6; m = '×'.join(f'{v:.1f}' for v in b)
        d.multiline_text((x, y), n+('\n' if b[0] < 30 else '   ')+m, font=FT(13 if b[0] < 30 else 17), fill=(150, 30, 30))
    out.paste(im, (10+1100*i, 90)); scrivi(out, (30+1100*i, 30), f'{job}_A1.3mf — piatto A1 256×256 mm')
out.save('preview_pezzi.png', optimize=True)
out = Image.new('RGB', (2000, 1230), (232, 230, 226)); out.paste(IM[7], (0, 60)); out.paste(IM[8], (0, 770))
scrivi(out, (24, 14), f'logo {LOGO_LARGH:.0f} mm, spessore {LOGO_SP:.0f} mm (dietro: lo stelo nero)'); scrivi(out, (24, 716), f'targhetta {TW:.1f}×{TH:.1f} mm nella tasca della base'); out.save('preview_logo.png', optimize=True)

# ============================== DOCUMENTI ==============================
pz, mo, st, q = rep['pezzi'], rep['montaggio'], rep['stabilita'], rep['quote']
it = lambda v, n=1: f'{v:.{n}f}'.rstrip('0').rstrip('.').replace('.', ',') if isinstance(v, (int, float)) else str(v)
tab = '\n'.join(f"| `{n}` | {d['colore']} | {' × '.join(it(v) for v in d['ingombro_mm'])} | {d['orientazione']} | {it(d['massa_stimata_g'])} |" for n, d in pz.items())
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
Tasca sul retro: {it(q['tasca_foglio'])} × {it(q['tasca_foglio'])} mm. La finestra davanti è {it(q['cornice_finestra'])} × {it(q['cornice_finestra'])} mm: copre {it(CORNICE_BATTUTA)} mm di foglio per lato e lascia visibili {it(q['margine_bianco_visibile'])} mm di bianco attorno al codice.
Il foglietto si inserisce da dietro, con il lato stampato verso la finestra: la colla va messa solo sulla fascia di {it(CORNICE_BATTUTA)} mm che appoggia sulla cornice. In alternativa, fermare i bordi da dietro con nastro sottile.
""")
corr = '\n'.join(f'- {c}' for c in correzioni)
open('CONTESTO.md', 'w').write(f"""# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Dati completi in `report.json`. Esito controlli: **{rep['esito']}**._

## Obiettivo
Portadisco stampato in 3D per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, ispirato a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore e i pezzi si incollano. Il disco non si stampa. Il QR è stampato in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ {it(PIENO_MIN)} mm, foro ≥ {it(FORO_MIN)} mm, ponti ≥ {it(PONTE_MIN)} mm, gioco {it(GIOCO)} mm per lato, nessun supporto, ribaltamento ≥ {it(RIBALTAMENTO_MIN)}°, un solo corpo chiuso per pezzo.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
{tab}

STL e 3MF sono già orientati così.

## Parametri principali (in testa a `genera.py`)
- Disco {it(DIAMETRO_DISCO_MM)} × {it(SPESSORE_DISCO_MM)} mm, scanalatura {it(LARGH_SCANALATURA)} mm, profondità effettiva {it(mo['profondita_scanalatura_radiale_mm'])} mm.
- Base {it(BASE_X)} × {it(BASE_Y)} × {it(BASE_Z)} mm. Altezza totale montato: {it(q['cima_totale_z'])} mm.
- Cornice QR {it(EST)} mm di lato, finestra {it(FIN)} mm, foglio {it(QR_STAMPATO_MM)} mm, codice {it(QR_CODICE_MM)} mm.
- Logo {it(pz['logo_spotify']['ingombro_mm'][0])} mm, font Poppins Bold; targhetta {it(TW)} × {it(TH)} mm, font Poppins SemiBold Italic. Licenza OFL, file in `font/`.

## Risultati
- Interferenza massima fra {rep['interferenze_mm3']['coppie_controllate']} coppie di pezzi (disco e foglio QR compresi): {it(rep['interferenze_mm3']['massima'])} mm³.
- I supporti restano a {it(mo['distanza_supporti_etichetta_mm'])} mm dall'etichetta. La cornice QR, vista di fronte, non la copre.
- Il disco si sfila verso l'alto senza smontare nulla. Nella scanalatura oscilla al massimo di ±{it(mo['spostamento_bordo_superiore_mm']['indietro'])} mm in cima e non tocca stelo, logo o cornice.
- Baricentro a {it(st['nominale']['baricentro_mm'][2])} mm di altezza. Ribaltamento minimo **{it(st['nominale']['minimo_gradi'])}°**; {it(st['caso_peggiore (base -40%, disco 55 g)']['minimo_gradi'])}° nel caso sfavorevole (base più leggera del 40%, disco da 55 g). Masse stimate, non pesate: nessuna zavorra necessaria.

## Scelte rispetto alla richiesta
- Base {it(BASE_X)} × {it(BASE_Y)} invece di 150 × 75, per dare alla targhetta un tratto frontale piano.
- Disco rialzato ({it(ZC-R-BASE_Z)} mm sopra la base): così la cornice QR non copre l'etichetta. I supporti sono quindi più alti che nel riferimento.
- Fessura dello stelo prolungata da un collare alto {it(TORRETTA_Z-BASE_Z)} mm: nei soli {it(BASE_Z)} mm di base un'asta così lunga ballerebbe.
- Logo sopra il disco e dietro il suo piano, non appoggiato sul vinile come nel riferimento.

## Correzioni automatiche dello script
{corr}

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 (stelo: 5) | 4 |
| Riempimento | {it(RIEMPIMENTO*100)}% gyroid (stelo: 100%) | 100% |
| Supporti | no | no |
| Brim | no (stelo: 3 mm se si solleva) | no |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Montaggio
1. Provare tutto **a secco**, anche il disco.
2. Incollare il foglio QR nella cornice, poi la cornice nella fessura anteriore.
3. Incollare lo stelo nel collare posteriore, a piombo.
4. Incollare il logo in cima allo stelo: il cerchio deve stare {it(LOGO_SOPRA_DISCO)} mm sopra il bordo del disco. Usare il disco come riferimento e toglierlo prima della colla.
5. Incollare targhetta e note.
6. Rimettere il disco solo a colla asciutta: i vapori di cianoacrilato possono lasciare un velo bianco.

## Punti aperti
- **Misurare il disco vero**: spessore e diametro sono valori standard. Se il bordo supera 2,2 mm, aumentare `LARGH_SCANALATURA`.
- Le pareti della scanalatura arrivano a {it(PROF_SCANALATURA)} mm dal bordo, quindi sulla zona incisa: il disco può strisciare quando lo si infila. Se lo si ascolta ancora, foderare con feltro sottile e allargare la scanalatura.
- Lo stelo nero si intravede dal foro centrale del disco.
- Il logo è incollato su {it(mo['area_incollaggio_logo_stelo_mm2'])} mm²: basta per {it(pz['logo_spotify']['massa_stimata_g'])} g, ma non va usato come maniglia.
- Non provato nello slicer né stampato: controllare l'anteprima strati. Consigliata prima una prova della sola targhetta, il pezzo più fine.
- Link del brano da scegliere e QR da creare.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
""")
tempo('fine')
print(json.dumps({k: rep[k] for k in ('esito', 'errori', 'correzioni_automatiche', 'quote', 'montaggio', 'stabilita', 'interferenze_mm3', 'piatti')}, indent=1, ensure_ascii=False, default=float))
for n, d in rep['pezzi'].items(): print(n, {k: v for k, v in d.items() if k not in ('orientazione',)})
