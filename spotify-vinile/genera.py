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
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from shapely import contains_xy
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
# base ovale: fondello nero (con rialzo) + anello verde + corpo
BASE_X, BASE_Y, BASE_Z = 148.0, 80.0, 20.0
BASE_RASTREMA       = 3.0     # rientro dei fianchi in cima, per lato
SMUSSO_SOTTO, SMUSSO_SOPRA = 0.5, 0.6
ANELLO_Z, ANELLO_H, ANELLO_LARGH = 3.0, 2.0, 5.0
# scanalatura
LARGH_SCANALATURA   = SPESSORE_DISCO_MM + 0.6
GIOCO_RADIALE       = 0.5
RAGGIO_INGRESSO     = 1.0     # labbro arrotondato: nessuno spigolo contro il vinile
PROF_MAX            = 8.0
INCLINAZIONE_MAX    = 1.5
Y_DISCO             = 4.0
GIOCO_CORNICE_ETICH = 0.6     # aria in vista frontale fra cornice QR ed etichetta
# ali (x, z sopra la base): curve ricavate da riferimento.png
ALA_INTERNA         = ((20.0, -1.0), (52.0, 5.0), (62.5, 45.0))   # curva concava: piede, controllo, punta
ALA_PUNTA_EST       = (72.0, 45.0)
ALA_PIEDE_EST       = 62.0
ALA_PARETE_RETRO, ALA_PARETE_FRONTE = 3.5, 3.0
ALA_Y_FRONTE        = -11.0
SELLA_X, SELLA_PROF = 14.0, 5.0     # appoggio centrale basso, nascosto dalla cornice QR
# cornice QR nera + filetto verde
CORNICE_SP, CORNICE_PARETE, CORNICE_TASCA = 4.0, 2.3, 0.6
CORNICE_BATTUTA     = 2.0
CORNICE_RAGGIO      = 4.5
CORNICE_Y           = -17.0
FILETTO_L, FILETTO_SP, FILETTO_SEDE, FILETTO_BORDO = 1.6, 1.4, 1.0, 1.25    # larghezza, spessore, profondita' sede, nero esterno
PIEDE_QR            = (30.0, 10.0)
# logo: pezzi separati incollati sul disco
LOGO_SP, LOGO_LARGH, LOGO_SIMBOLO_D = 3.0, 102.0, 28.0
LOGO_ANGOLO         = -6.0    # misurato su riferimento.png
LOGO_LUCE_SIMBOLO   = 5.0
LOGO_FESSURA        = 1.21    # fra lettera e lettera (1,2 + tolleranza dei contorni): lascia 0,8 mm di dima fra due finestre
LOGO_BORDO_MIN      = 2.0
LOGO_SCALA_X, LOGO_GRASSETTO = 0.92, 0.15       # lettere piu' alte e piene, come nella foto
FONT_LOGO           = 'font/Poppins-Bold.ttf'
# dima
DIMA_SP, DIMA_GIOCO, DIMA_MARGINE = 1.2, 0.2, 4.0
DIMA_PARETE_MIN     = 0.8     # attrezzo provvisorio: minimo proprio, vale solo per la dima
SMUSSO_PIATTO       = 0.3     # finestre della dima e retro delle lettere: compensa il primo strato schiacciato
DIMA_LABBRO         = (1.8, 1.6)    # larghezza e altezza del bordino che abbraccia il disco
# note
NOTA_SP, NOTA_SCALA, NOTA_X, NOTA_BORDO = 2.0, 1.0, 41.5, 1.5   # NOTA_BORDO: margine dal bordo del disco
# adesivo (non stampato in 3D)
ADESIVO_LARGH, ADESIVO_Z = 50.0, 12.8
FONT_ADESIVO        = 'font/Poppins-MediumItalic.ttf'
# regole
PIENO_MIN, FORO_MIN, PONTE_MIN = 1.2, 1.0, 1.5
RIBALTAMENTO_MIN    = 15.0
# masse (stime)
PLA_G_CM3, RIEMPIMENTO, GUSCIO_MM = 1.24, 0.15, 1.0
MASSA_DISCO_G       = 42.0
PIATTO, DIST_PEZZI  = 256.0, 8.0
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
    ap = g.buffer(-w/2+0.01).buffer(w/2+0.01)
    if ap.is_empty: return polys(g)
    # tolte solo punte < 0,6 mm: sono spigoli, non tratti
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
    w = 0.4; g = g.simplify(0.005)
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
    w = 0.4; g = g.simplify(0.005)      # misura fino a 3 mm: oltre non serve
    while w < 3 and intero(g, w+0.05): w += 0.05
    return w
def smusso(g):   # smusso a 45 gradi lungo i contorni esterni di g, sulla faccia a z = 0 (da aggiungere a un foro o togliere a un pezzo)
    h = SMUSSO_PIATTO; e = .05; t = np.linspace(0, 2*math.pi, 17)[:-1]; giro = np.column_stack([np.cos(t), np.sin(t)])*(h+e); vs = []
    f = lambda q: [(q[0]+x, q[1]+y, -e) for x, y in giro]+[(q[0], q[1], h)]
    for p in polys(g): c = list(p.simplify(0.01).exterior.coords); vs += [hull2(f(a), f(b)) for a, b in zip(c[:-1], c[1:])]
    return m3.Manifold.batch_boolean(vs, m3.OpType.Add)
def pieno(g): return unary_union([Polygon(p.exterior) for p in polys(g)])

# ---------- quote derivate ----------
TASCA = QR_STAMPATO_MM + 2*GIOCO
EST = TASCA + 2*CORNICE_PARETE
FIN = QR_STAMPATO_MM - 2*CORNICE_BATTUTA
Z_CORNICE_TOP = BASE_Z + EST
ZC = round(Z_CORNICE_TOP + GIOCO_CORNICE_ETICH + DIAM_ETICHETTA_MM/2, 1)   # centro del disco APPOGGIATO sul fondo
ZF, RS = ZC + GIOCO_RADIALE, R + GIOCO_RADIALE                              # centro e raggio del fondo scanalatura
YDF, YDR = Y_DISCO - SPESSORE_DISCO_MM/2, Y_DISCO + SPESSORE_DISCO_MM/2
Z_CORPO = ANELLO_Z + ANELLO_H                                              # sotto: fondello e anello

# ---------- LOGO (x, z rispetto al centro del disco) ----------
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
            g = A.scale(g, LOGO_SCALA_X, 1, origin=(0, 0)).buffer(LOGO_GRASSETTO)
            if ch == 'i':                                    # puntino alzato quanto serve per avere la sua finestra
                a, b = sorted(polys(g), key=lambda p: p.centroid.y); g = unary_union([a, A.translate(b, 0, LOGO_FESSURA-a.distance(b))])
            if not out: out.append((ch, A.translate(g, -g.bounds[0], 0))); continue
            pre = unary_union([q for _, q in out]); lo, hi = pre.bounds[2]-g.bounds[0]-6, pre.bounds[2]-g.bounds[0]+3
            for _ in range(14):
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
    # posizione: il piu' in alto possibile, con il margine richiesto dal bordo (e 2 mm dall'etichetta)
    tutto = unary_union([g for _, g in pezzi]); xy = np.vstack([np.array(p.exterior.coords) for p in polys(tutto)]); best = (-9,)
    mx = -(tutto.bounds[0]+tutto.bounds[2])/2
    for dx in np.arange(mx-3, mx+3.1, 0.25):
        for dz in np.arange(45, 75, 0.25):
            r = np.hypot(xy[:, 0]+dx, xy[:, 1]+dz); m1, m2 = R-r.max(), r.min()-DIAM_ETICHETTA_MM/2
            m = min(m1-LOGO_BORDO_MIN-.1, m2-2)
            if m >= 0: m = 0.01*dz
            if m > best[0]: best = (m, dx, dz, m1, m2)
    _, dx, dz, m1, m2 = best
    global ALT_S; q = A.rotate(dict(pezzi)['S'], -LOGO_ANGOLO).bounds; ALT_S = q[3]-q[1]      # misurata lungo la lettera
    return [(n, A.translate(g, dx, dz)) for n, g in pezzi], lo, (dx, dz), dict(bordo=round(m1, 2), etichetta=round(m2, 2))
LP, EM_L, (SIM_X, SIM_Z), LOGO_MARG = logo2d()
LFRONTE = unary_union([g for _, g in LP])
NOME = {n: 'logo_'+n for n, _ in LP}

# ---------- DIMA (stesse coordinate del logo, vista da davanti) ----------
def dima2d():
    fin = [pieno(g).buffer(DIMA_GIOCO) for _, g in LP]; tutte = unary_union(fin); arco = Point(0, 0).buffer(R+GIOCO+DIMA_LABBRO[0], quad_segs=180)
    corpo = tutte.buffer(DIMA_MARGINE); x0, _, x1, _ = corpo.bounds
    corona = arco.difference(Point(0, 0).buffer(R-1, quad_segs=180)).intersection(box(x0+3, 0, x1-3, 200))
    d = unary_union([corpo, corona]).convex_hull.intersection(arco)
    zb = d.intersection(LineString([(0, 0), (0, R)])).bounds[1]
    tacca = [Polygon([(-1.5, zb-.1), (1.5, zb-.1), (0, zb+2)])]                    # centro: va sull'asse verticale dell'etichetta
    k = LOGO_SIMBOLO_D/24; rs = LOGO_SIMBOLO_D/2+DIMA_GIOCO                        # due tacche sulla finestra tonda: estremi dell'arco grande
    for x, y in ((4.85, 8.25), (19.65, 9.75)):
        a = math.atan2((12-y)*k, (x-12)*k); tacca.append(A.translate(A.rotate(Polygon([(rs-.5, -.8), (rs+.9, 0), (rs-.5, .8)]), math.degrees(a), origin=(0, 0)), SIM_X, SIM_Z))
    d = d.difference(tutte); d = d.buffer(-.39).buffer(.39).intersection(d)        # niente denti sotto 0,8 mm dentro le lettere
    d = max(polys(d), key=lambda p: p.area).difference(unary_union(tacca))
    return d, d.difference(Point(0, 0).buffer(R+GIOCO, quad_segs=180))
DIMA2, LABBRO2 = dima2d()

# ---------- BASE ----------
def ovale(z, inset=0.0):   # contorno del fianco rastremato alla quota z
    r = BASE_RASTREMA*z/BASE_Z+inset; return A.scale(Point(0, 0).buffer(1, quad_segs=90), BASE_X/2-r, BASE_Y/2-r)
def solido(*liv):          # guscio convesso fra ovali: (z, rientro in piu')
    return m3.Manifold.hull_points(np.array([(x, y, z) for z, i in liv for x, y in list(ovale(z, i).exterior.coords)[:-1]]))
RIALZO = ovale(Z_CORPO, ANELLO_LARGH+GIOCO)
def bez(p, n=80): t = np.linspace(0, 1, n)[:, None]; p = np.array(p); return (1-t)**2*p[0]+2*t*(1-t)*p[1]+t*t*p[2]
def ala2d():
    q = [(x, z+BASE_Z) for x, z in ALA_INTERNA]; x1, z1 = ALA_PUNTA_EST[0], ALA_PUNTA_EST[1]+BASE_Z; x0 = ALA_PIEDE_EST
    p = [tuple(v) for v in bez(q)]+[(x1, z1)]+[(x0+(x1-x0)*t**1.5, BASE_Z+(z1-BASE_Z)*t) for t in np.linspace(1, 0, 30)[1:]]+[(x0, BASE_Z-4), (q[0][0], BASE_Z-4)]
    return Polygon(p).buffer(0).buffer(-1.2).buffer(1.2).union(box(q[0][0]+3, BASE_Z-4, x0, BASE_Z-.5))
ALA = ala2d(); ALI = unary_union([ALA, A.scale(ALA, -1, 1, origin=(0, 0))])
SELLA = Polygon([(-SELLA_X, BASE_Z-4), (SELLA_X, BASE_Z-4)]+[(x, ZF-math.sqrt((RS-SELLA_PROF)**2-x*x)) for x in np.linspace(SELLA_X, -SELLA_X, 40)]).buffer(-1).buffer(1).union(box(-SELLA_X, BASE_Z-4, SELLA_X, BASE_Z+1))
WY = LARGH_SCANALATURA/2
Y_AR = Y_DISCO+WY+ALA_PARETE_RETRO; Y_AF = Y_DISCO-WY-ALA_PARETE_FRONTE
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
    prof = Polygon([(ALA_Y_FRONTE, BASE_Z), (Y_AF, ALA_PUNTA_EST[1]+BASE_Z), (Y_AF, 130), (Y_AR, 130), (Y_AR, BASE_Z-4), (ALA_Y_FRONTE, BASE_Z-4)])
    W = su_xz(ex(SELLA, Y_AR-Y_AF), Y_AR) + (su_xz(ex(ALI, 80), 40) ^ tr(ex(prof, 200, -100), [[0,0,1],[1,0,0],[0,1,0]], (0,0,0)))
    W -= su_xz(ex(FONDO, LARGH_SCANALATURA), Y_DISCO+WY)
    W -= labbro(ALA)+labbro(A.scale(ALA, -1, 1, origin=(0, 0)))+labbro(SELLA)
    B = solido((Z_CORPO, 0), (BASE_Z-SMUSSO_SOPRA, 0), (BASE_Z, SMUSSO_SOPRA)) + W.simplify(0.01)      # via le microfaccette del labbro, che si chiudono male in STL
    B -= cubo(-PIEDE_QR[0]/2-GIOCO, PIEDE_QR[0]/2+GIOCO, CORNICE_Y-GIOCO, CORNICE_Y+CORNICE_SP+GIOCO, BASE_Z-PIEDE_QR[1]-GIOCO, BASE_Z+1)
    return B
def fondello(): return solido((0, SMUSSO_SOTTO), (SMUSSO_SOTTO, 0), (ANELLO_Z, 0)) + ex(RIALZO, ANELLO_H+.5, ANELLO_Z-.5)
def anello(): return solido((ANELLO_Z, 0), (Z_CORPO, 0)) - ex(ovale(Z_CORPO, ANELLO_LARGH), 10, 0)

# ---------- CORNICE QR (fronte sul piatto) ----------
def quadro(s, r): m = BASE_Z+EST/2; return box(-s/2+r, m-s/2+r, s/2-r, m+s/2-r).buffer(r, quad_segs=24) if r else box(-s/2, m-s/2, s/2, m+s/2)
C_FUORI = quadro(EST, CORNICE_RAGGIO).union(box(-PIEDE_QR[0]/2, BASE_Z-PIEDE_QR[1], PIEDE_QR[0]/2, BASE_Z+1))
anello_q = lambda a, b: quadro(EST-2*a, CORNICE_RAGGIO-a).difference(quadro(EST-2*b, CORNICE_RAGGIO-b))     # fascia fra le distanze a e b dal bordo
SEDE_F = anello_q(FILETTO_BORDO, FILETTO_BORDO+FILETTO_L+2*GIOCO); FILETTO2 = anello_q(FILETTO_BORDO+GIOCO, FILETTO_BORDO+GIOCO+FILETTO_L)
C_MEDIO = C_FUORI.difference(quadro(FIN, 1.0)); C_FRONTE = C_MEDIO.difference(SEDE_F); C_RETRO = C_FUORI.difference(quadro(TASCA, 0))
def cornice(): return ex(C_MEDIO, CORNICE_SP) - ex(quadro(TASCA, 0), 5, CORNICE_SP-CORNICE_TASCA) - ex(SEDE_F, FILETTO_SEDE+1, -1)

# ---------- NOTE ----------
def nota2d():
    te = lambda x, y: A.rotate(A.scale(Point(x, y).buffer(1, quad_segs=32), 2.9, 2.2), 20)
    g = unary_union([te(-4.6, -7), te(5.0, -5.4), box(-3.6, -7, -1.8, 6.5), box(6.0, -5.4, 7.8, 8.1), Polygon([(-3.6, 4.4), (7.8, 6.3), (7.8, 10), (-3.6, 8.1)])])
    return A.scale(g, NOTA_SCALA, NOTA_SCALA, origin=(0, 0))
N2 = risana(nota2d(), 'nota'); _b = N2.bounds; N2 = A.translate(N2, -(_b[0]+_b[2])/2, -(_b[1]+_b[3])/2)
_xy = np.array(N2.exterior.coords)      # il piu' in basso possibile restando tutta sul disco, stessa altezza ai due lati
NOTA_Z = min(z for z in np.arange(-80, -40, .1) if all(np.hypot(_xy[:, 0]+s*NOTA_X, _xy[:, 1]+z).max() <= R-NOTA_BORDO for s in (1, -1)))
NOTE2 = {'nota_sx': A.translate(N2, -NOTA_X, NOTA_Z), 'nota_dx': A.translate(N2, NOTA_X, NOTA_Z)}

# ---------- ADESIVO (solo SVG, scala 1:1) ----------
def adesivo():
    par = []; x = 0; f = TTFont(FONT_ADESIVO); gs = f.getGlyphSet(); cm = f.getBestCmap(); u = f['head'].unitsPerEm
    for ch in 'Play our song ': par.append((cm[ord(ch)], x)); x += gs[cm[ord(ch)]].width/u
    t = np.linspace(0, 2*math.pi, 160); c = Polygon([(16*math.sin(a)**3, 13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)) for a in t]).buffer(0)
    c = A.scale(c, .68/29, .68/29, origin=(0, 0)); c = A.translate(c, x+.02-c.bounds[0], .36-(c.bounds[1]+c.bounds[3])/2)
    g = [A.translate(q, px, 0) for (q, _), (_, px) in zip(glifi(FONT_ADESIVO, 'Play our song', 1.0), par)]+[c]; b = unary_union(g).bounds; k = ADESIVO_LARGH/(b[2]-b[0]); w, h = ADESIVO_LARGH, (b[3]-b[1])*k
    d = []
    for n, px in par:
        p = SVGPathPen(gs, ntos=lambda v: f'{v:.4f}'.rstrip('0').rstrip('.')); gs[n].draw(TransformPen(p, (k/u, 0, 0, -k/u, (px-b[0])*k, b[3]*k))); d.append(p.getCommands())
    d.append('M'+' L'.join(f'{(X-b[0])*k:.3f},{(b[3]-Y)*k:.3f}' for X, Y in list(c.exterior.coords)[:-1])+' Z')
    open('adesivo_scritta.svg', 'w').write(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" viewBox="0 0 {w:.2f} {h:.2f}">\n<title>Play our song - adesivo, scala 1:1</title>\n<g fill="#1ebe54" stroke="none">\n'+'\n'.join(f'<path d="{q}"/>' for q in d if q)+'\n</g>\n</svg>\n')
    g = A.scale(A.translate(unary_union(g), -(b[0]+b[2])/2, -(b[1]+b[3])/2), k, k, origin=(0, 0)); l = glifi(FONT_ADESIVO, 'l', 1.0)[0][0]; return g, w, h, spessore_tratto(g), l.area/(l.bounds[3]-l.bounds[1])*k
def spessore_tratto(g):   # tratto piu' sottile (scansione a 0,02)
    w = .2
    while w < 2 and len(polys(g.buffer(-w/2))) <= len(polys(g)): w += .02
    return round(w, 2)
AD, AD_L, AD_H, AD_TRATTO, AD_ASTA = adesivo()

# ---------- costruzione e montaggio ----------
_sp = lambda g: A.scale(g, -1, 1, origin=(0, 0))      # la dima si stampa a faccia in giu': specchiata
def dima(): return ex(_sp(DIMA2), DIMA_SP) + ex(_sp(LABBRO2), DIMA_SP+DIMA_LABBRO[1]) - smusso(_sp(unary_union([Polygon(p.interiors[k]) for p in polys(DIMA2) for k in range(len(p.interiors))])))
P = {'base': base(), 'fondello': fondello(), 'cornice_qr': cornice(), 'dima_logo': dima(),
     'anello_verde': anello(), 'filetto_qr': ex(FILETTO2, FILETTO_SP), 'nota_sx': ex(N2, NOTA_SP), 'nota_dx': ex(N2, NOTA_SP)}
P.update({NOME[n]: ex(g, LOGO_SP) - smusso(g) for n, g in LP})
NERI = ('base', 'fondello', 'cornice_qr', 'dima_logo'); COLORE = {n: 'nero' if n in NERI else 'verde' for n in P}
ORIENT = {n: 'di piatto' for n in P}
ORIENT.update(base='fondo sul piatto', fondello='faccia inferiore sul piatto', cornice_qr="faccia frontale sul piatto (tasca del foglio verso l'alto)", dima_logo="faccia esterna sul piatto, bordino verso l'alto")
MONT = {'base': P['base'], 'fondello': P['fondello'], 'anello_verde': P['anello_verde'], 'cornice_qr': cornice_xz(P['cornice_qr'], CORNICE_Y), 'filetto_qr': cornice_xz(P['filetto_qr'], CORNICE_Y+FILETTO_SEDE-FILETTO_SP)}
SUL_DISCO = {n: su_xz(ex(g, NOTA_SP), YDF).translate((0, 0, ZC)) for n, g in NOTE2.items()}
SUL_DISCO.update({NOME[n]: su_xz(P[NOME[n]], YDF).translate((0, 0, ZC)) for n, _ in LP}); MONT.update(SUL_DISCO)
DIMA = cornice_xz(P['dima_logo'], YDF-DIMA_SP).translate((0, 0, ZC))
D2 = Point(0, ZC+0.005).buffer(R, quad_segs=180).difference(Point(0, ZC).buffer(DIAM_FORO_DISCO_MM/2, quad_segs=40))
DISCO = su_xz(ex(D2, SPESSORE_DISCO_MM), YDR)
FOGLIO = su_xz(ex(quadro(QR_STAMPATO_MM, 0), 0.3), CORNICE_Y+CORNICE_SP-CORNICE_TASCA+0.3)
P['dima_logo'] = P['dima_logo'].rotate((0, 0, 90))
for n, M in P.items(): P[n] = M.translate(tuple(-np.array(M.bounding_box())[:3]))
LAV = {'nero': [['base', 'cornice_qr'], ['fondello', 'dima_logo']], 'verde': [['anello_verde'], [NOME[n] for n, _ in LP], ['filetto_qr', 'nota_sx', 'nota_dx']]}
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
_rng = np.random.default_rng(7); MOD = _rng.random((25, 25)) < .5      # trama casuale: segnaposto dichiarato, NON un QR leggibile
for i, j in ((0, 0), (0, 18), (18, 0)):
    MOD[max(i-1, 0):i+8, max(j-1, 0):j+8] = False; q = np.maximum(*np.abs(np.mgrid[-3:4, -3:4])); MOD[i:i+7, j:j+7] = q != 2
def tinta_foglio(p):
    x, z = p[:, 0], p[:, 2]-BASE_Z-EST/2; c = np.full((len(p), 3), 250.); q = QR_CODICE_MM/2; d = (np.abs(x) < q) & (np.abs(z) < q); m = QR_CODICE_MM/25
    c[d] = np.where(MOD[((q-z[d])/m).astype(int).clip(0, 24), ((x[d]+q)/m).astype(int).clip(0, 24)], 25, 250)[:, None]; return c
def tinta_base(p):                                          # adesivo facoltativo, appoggiato sul fronte
    c = np.full((len(p), 3), 1.)*NERO; s = (p[:, 1] < -20) & (np.abs(p[:, 0]) < 30) & (p[:, 2] < BASE_Z-1); t = np.arcsin(p[s, 0]/(BASE_X/2-2))*(BASE_X/2-2)
    k = np.flatnonzero(s)[contains_xy(AD, t, p[s, 2]-ADESIVO_Z)]; c[k] = VERDE; return c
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
TM = {n: tm(M) for n, M in MONT.items()}; TAV = (tm(cubo(-150, 150, -95, 95, -3, -0.02)), (176, 138, 104))
scena = [(TM[n], tinta_base if n == 'base' else C(n)) for n in TM]+[(tm(DISCO), tinta_disco), (tm(FOGLIO), tinta_foglio)]
solo_disco = [(TM[n], C(n)) for n in SUL_DISCO]+[scena[-2]]
CZ = np.array([0, 0, 103.])
def ob_piatto(job): return [(tm(M.translate(t)), VERDE if job == 'verde' else (92, 92, 98)) for M, t in PIATTI[job].values()]+[(tm(cubo(0, 256, 0, 256, -2, -0.02)), (222, 217, 200))]
def esplosa():
    dz = {'fondello': -34, 'anello_verde': -17}; dy = {'cornice_qr': -30, 'filetto_qr': -48}
    return [(tm(MONT[n].translate((0, dy.get(n, 0), dz.get(n, 0)))), C(n)) for n in ('base', 'fondello', 'anello_verde', 'cornice_qr', 'filetto_qr')]
LAVORI = [(scena+[TAV], 28, 20, 1300, 1500, dict(scala=5.4, centro=CZ)), (scena, -35, 38, 900, 750, dict(scala=3.3, centro=np.array([0, 0, 97.]))), (esplosa(), 30, 24, 900, 750, dict(scala=4.4)),
          (scena+[TAV], 90, 4, 900, 1168, dict(scala=838/175, centro=np.array([0, 0, 97.]))), (scena+[TAV], 180, 9, 1096, 1168, dict(scala=838/175, centro=np.array([0, 0, 97.]))),
          (scena+[TAV], 0, 9, 1096, 1168, dict(scala=838/175, centro=np.array([-2.5, 0, ZC-23.5])))] \
    + [(ob_piatto(j), 0, 89.9, 1080, 1100, dict(scala=4.1, centro=np.array([128, 128, 0.]), sfondo=(255, 255, 255))) for j in LAV] \
    + [(solo_disco, 0, 0, 2000, 760, dict(scala=17, centro=np.array([0, 0, ZC+SIM_Z]))), (solo_disco+[(tm(DIMA), (225, 150, 40))], 0, 0, 1000, 620, dict(scala=8, centro=np.array([0, 0, ZC+SIM_Z-5]))),
       (solo_disco+[(tm(DIMA.translate((0, -35, 0))), (225, 150, 40))], 40, 30, 1000, 620, dict(scala=6, centro=np.array([0, -15, ZC+SIM_Z-8])))]
tempo('geometria')
def lavora(i): o, a, e, w, h, k = LAVORI[i]; return render(o, a, e, w, h, **k)
STRATI = {'cornice_qr': {'davanti': C_FRONTE, 'in mezzo': C_MEDIO, 'retro': C_RETRO}, 'filetto_qr': {'unico': FILETTO2}, 'nota_sx': {'unico': N2}, 'nota_dx': {'unico': N2}, 'dima_logo': {'piastra': DIMA2},
          'anello_verde': {'unico': ovale(Z_CORPO).difference(ovale(Z_CORPO, ANELLO_LARGH))}, **{NOME[n]: {'unico': g} for n, g in LP}}
def regole(n):   # la cornice davanti e' volutamente in due parti (dentro e fuori la sede del filetto)
    ss = STRATI[n]; return min((min(strozzatura(p) for p in polys(g)), k) for k, g in ss.items()), min(spessore_min(g) for g in ss.values()), [diam_inscritto(h) for k, g in ss.items() for h in fori(g)]
POOL = ProcessPoolExecutor(min(4, os.cpu_count() or 1), mp_context=multiprocessing.get_context('fork'))   # i render girano durante i controlli
REGOLE = {n: POOL.submit(regole, n) for n in STRATI}
FUT = {i: POOL.submit(lavora, i) for i in sorted(range(len(LAVORI)), key=lambda i: -LAVORI[i][3]*LAVORI[i][4])}
# ============================== CONTROLLI ==============================
err = []; esiti = []
def check(c, voce, valore=None, richiesto=None):   # registra tutto; una voce fallita rende l'esito NON CONFORME
    esiti.append({'controllo': voce, 'valore': valore, 'richiesto': richiesto, 'conforme': bool(c)})
    if not c: err.append(f'{voce}: {valore} (richiesto {richiesto})')
    return bool(c)
rd = lambda v, n=2: round(float(v), n)+0.0
rep = {'pezzi': {}}
for n, M in P.items():
    t = tm(M); t.export(f'{n}.stl'); s = trimesh.load(f'{n}.stl')          # verifica sul file riletto
    spig = np.unique(np.sort(s.edges, axis=1), axis=0, return_counts=True)[1]
    c = s.triangles_center; giu = (s.face_normals[:, 2] < -0.72) & (c[:, 2] > 0.05)
    pon = giu & (np.abs(c[:, 2]-FILETTO_SEDE) < .01) if n == 'cornice_qr' else np.zeros(len(giu), bool)     # cielo della sede del filetto: ponte appoggiato ai due lati
    d = {'colore': COLORE[n], 'orientazione': ORIENT[n], 'ingombro_mm': [rd(v) for v in s.extents], 'volume_cm3': rd(s.volume/1000), 'watertight': bool(s.is_watertight),
         'manifold': bool((spig == 2).all()), 'corpi': int(s.body_count), 'area_sbalzo_oltre_45_mm2': rd(s.area_faces[giu & ~pon].sum())}
    if n == 'cornice_qr': d['ponte_sede_filetto_mm'] = FILETTO_L+2*GIOCO
    guscio = min(s.volume, s.area*GUSCIO_MM*0.9); d['massa_stimata_g'] = rd((guscio+(s.volume-guscio)*RIEMPIMENTO if n in ('base', 'fondello') else s.volume)/1000*PLA_G_CM3, 1)
    check(d['watertight'] and d['manifold'] and d['corpi'] == 1, f'{n}: mesh chiusa, manifold, un corpo', d['corpi'], 1)
    check(max(s.extents[:2]) <= PIATTO, f'{n}: sta sul piatto', rd(max(s.extents[:2])), PIATTO)
    check(d['area_sbalzo_oltre_45_mm2'] < 0.5, f'{n}: sbalzi oltre 45 gradi (mm2)', d['area_sbalzo_oltre_45_mm2'], '< 0.5')
    rep['pezzi'][n] = d
for n in STRATI:   # regole 2D: ogni strato distinto dei pezzi piatti
    st_, pi_, fo_ = REGOLE[n].result()
    rep['pezzi'][n]['regole'] = {'ponte_min_mm': rd(st_[0]), 'dove': st_[1], 'pieno_min_mm': rd(pi_), 'foro_min_mm': rd(min(fo_)) if fo_ else None}
    pm = {'cornice_qr': PIENO_MIN, 'dima_logo': DIMA_PARETE_MIN}.get(n, PONTE_MIN)     # cornice: bordi del filetto sostenuti dal corpo, non ponti; dima: attrezzo
    pn = DIMA_PARETE_MIN if n == 'dima_logo' else PIENO_MIN
    check(st_[0] >= pm-1e-6, f'{n}: ponte minimo', rd(st_[0]), pm); check(pi_ >= pn-1e-6, f'{n}: pieno minimo', rd(pi_), pn)
    if fo_: check(min(fo_) >= FORO_MIN, f'{n}: foro minimo', rd(min(fo_)), FORO_MIN)
check(spessore_min(C_MEDIO) >= PONTE_MIN, 'cornice_qr: ponte minimo del corpo', rd(spessore_min(C_MEDIO)), PONTE_MIN)
tempo('.. logo, note e dima')
D0 = Point(0, 0).buffer(R, quad_segs=180); ET = Point(0, 0).buffer(DIAM_ETICHETTA_MM/2, quad_segs=90)
fess = {f'{a}-{b}': rd(ga.distance(gb)) for i, (a, ga) in enumerate(LP) for b, gb in LP[i+1:] if ga.distance(gb) < 6}; lw = LFRONTE.bounds[2]-LFRONTE.bounds[0]
check(len(LP) == 9 and min(fess.values()) > 1, 'logo: nove pezzi separati', len(LP), 9); check(abs(lw-100) <= 3, 'logo: larghezza', rd(lw), 'circa 100')
check(LOGO_MARG['bordo'] >= LOGO_BORDO_MIN, 'logo: distanza dal bordo del disco', LOGO_MARG['bordo'], LOGO_BORDO_MIN); check(LOGO_MARG['etichetta'] > 0, "logo: distanza dall'etichetta", LOGO_MARG['etichetta'], '> 0')
for n, M in SUL_DISCO.items():
    b = M.bounding_box(); check(abs(b[4]-YDF) < 1e-4, f'{n}: retro a contatto col disco (distanza)', rd(abs(b[4]-YDF), 4), 0)
nn2 = unary_union(list(NOTE2.values())); FR0 = A.translate(quadro(EST, CORNICE_RAGGIO), 0, -ZC); AL0 = A.translate(ALI, 0, -ZC)
qn = {'bordo_disco': rd(D0.exterior.distance(nn2)), 'etichetta': rd(ET.distance(nn2)), 'cornice_vista_frontale': rd(FR0.distance(nn2)), 'ali_vista_frontale': rd(AL0.distance(nn2))}
check(D0.contains(nn2), 'note tutte sul disco', qn['bordo_disco'], '> 0')
for k in ('etichetta', 'cornice_vista_frontale', 'ali_vista_frontale'): check(qn[k] > 0, f'note: distanza da {k}', qn[k], '> 0')
gd = {n: rd(pieno(g).distance(DIMA2)) for n, g in LP}; check(all(DIMA_GIOCO-.02 <= v <= DIMA_GIOCO+.02 for v in gd.values()), 'dima: gioco attorno a ogni pezzo', [min(gd.values()), max(gd.values())], DIMA_GIOCO)
giu_f = len(fori(DIMA2)); check(giu_f == 9, 'dima: una finestra chiusa per ogni pezzo', giu_f, 9)
fin2 = [Polygon(q) for p in polys(DIMA2) for q in p.interiors]; par = min(a.distance(b) for i, a in enumerate(fin2) for b in fin2[i+1:])
check(par >= DIMA_PARETE_MIN, 'dima: parete piu\' stretta fra due finestre', rd(par, 3), DIMA_PARETE_MIN)
vic = min(v for k, v in fess.items() if 'simbolo' not in k); check(vic >= 1.2, 'logo: distanza minima fra lettere vicine', vic, 1.2)
tolta, sfiora = 0.0, 9.0      # stesso percorso per infilare le lettere e per togliere la dima: perpendicolare alla faccia del disco
for h in np.arange(0, DIMA_SP+LOGO_SP+DIMA_LABBRO[1]+.4, .2):
    q = DIMA.translate((0, -h, 0)); tolta = max(tolta, (q ^ DISCO).volume())
    for n, M in SUL_DISCO.items():
        if n.startswith('logo'): tolta = max(tolta, (q ^ M).volume()); sfiora = min(sfiora, q.min_gap(M, 1))
check(tolta < 1e-3, 'dima: le lettere entrano e la dima si solleva senza interferenze (mm3)', rd(tolta, 4), 0)
check(sfiora >= DIMA_GIOCO-.02, 'dima: aria minima dalle lettere lungo tutto il percorso', rd(sfiora), DIMA_GIOCO)
rep['logo'] = {'larghezza_mm': rd(lw), 'altezza_S_mm': rd(ALT_S), 'corpo_font': rd(EM_L), 'distanze_fra_pezzi_mm': fess, 'margini_mm': LOGO_MARG, 'centro_simbolo_dal_centro_disco_mm': [rd(SIM_X), rd(SIM_Z)]}
rep['note'] = {'centro_dal_centro_disco_mm': [NOTA_X, rd(NOTA_Z)], 'distanze_mm': qn}; rep['dima'] = {'gioco_mm': gd, 'spessore_mm': DIMA_SP, 'bordino_mm': DIMA_LABBRO, 'parete_minima_fra_finestre_mm': rd(par), 'parete_minima_a_meta_primo_strato_mm': rd(par-2*(SMUSSO_PIATTO-.1)), 'aria_minima_in_estrazione_mm': rd(sfiora)}
rep['adesivo'] = {'larghezza_mm': rd(AD_L), 'altezza_mm': rd(AD_H), 'asta_mm': rd(AD_ASTA), 'tratto_minimo_nei_raccordi_mm': AD_TRATTO}

tempo('.. interferenze a riposo')
tutti = dict(MONT, disco=DISCO, foglio_qr=FOGLIO); nn = list(tutti); inter = {}
for i, a in enumerate(nn):
    for b in nn[i+1:]: inter[f'{a}|{b}'] = round((tutti[a] ^ tutti[b]).volume(), 4)+0.0
rep['interferenze_mm3'] = {'coppie_controllate': len(inter), 'massima': max(inter.values()), 'non_nulle': {k: v for k, v in inter.items() if v}}
check(max(inter.values()) < 1e-3, 'interferenza massima (mm3)', max(inter.values()), 0)
def corsa(n, v, m): return round(bisez(lambda s: (MONT[n].translate(tuple(np.array(v)*s)) ^ MONT[m]).volume() < 1e-5, 2.0), 2)
giochi = {f'{n} {k}{a}': corsa(n, tuple(s*x for x in v), m) for n, m, assi in (('cornice_qr', 'base', 'xy'), ('filetto_qr', 'cornice_qr', 'xz'), ('anello_verde', 'fondello', 'xy')) for a, v in zip('xyz', np.eye(3)) if a in assi for s, k in ((1, '+'), (-1, '-'))}
for k, v in giochi.items(): check(GIOCO-0.03 <= v <= GIOCO+0.08, f'gioco {k}', v, GIOCO)

tempo('.. disco: appoggio, inclinazione, estrazione')
pareti = unary_union([ALI, SELLA]).buffer(-RAGGIO_INGRESSO).intersection(Point(0, ZC).buffer(R, quad_segs=90)); zb = pareti.bounds
H_D, ZP_D = zb[3]-zb[1], (zb[1]+zb[3])/2
A_D = bisez(lambda a: SPESSORE_DISCO_MM/math.cos(math.radians(a))+H_D*math.tan(math.radians(a)) <= LARGH_SCANALATURA, 10.0)
def incl(M, a): return M.translate((0, -Y_DISCO, -ZP_D)).rotate((a, 0, 0)).translate((0, Y_DISCO, ZP_D))        # a > 0: la cima va in avanti (-Y)
FERMI = MONT['base']+MONT['cornice_qr']+MONT['filetto_qr']; CARICO = m3.Manifold.batch_boolean([DISCO]+list(SUL_DISCO.values()), m3.OpType.Add)
oltre = min((incl(DISCO, k*(A_D+.15)) ^ MONT['base']).volume() for k in (-1, 1)); dentro = max((incl(DISCO, k*A_D).translate((0, 0, .06)) ^ MONT['base']).volume() for k in (-1, 1))
check(dentro < 0.05 and oltre > 0, 'inclinazione disco confermata sulla mesh', [rd(dentro, 3), rd(oltre, 3)], 'libero al limite, contatto oltre')
check(A_D <= INCLINAZIONE_MAX, 'inclinazione massima disco (gradi per verso)', rd(A_D), INCLINAZIONE_MAX)
G_ = {n: M for n, M in SUL_DISCO.items()}; aria = {n: rd(min(incl(M, k*A_D).min_gap(FERMI, 12) for k in (-1, 0, 1))) for n, M in G_.items()}
check(min(aria.values()) > 0.5, 'aria minima di logo e note da base e cornice, disco inclinato', min(aria.values()), '> 0.5')
v2 = max((CARICO.translate((0, 0, h)) ^ FERMI).volume() for h in np.concatenate([np.arange(0, 15, .5), np.arange(15, 80, 2.5)]))
check(v2 < 1e-3, 'il disco con logo e note si sfila verso l\'alto (mm3)', rd(v2, 4), 0)
r_in = min(math.hypot(x, z-ZF) for g in (ALA, SELLA) for x, z in g.exterior.segmentize(.3).coords if z > BASE_Z+1); prof_r = RS-r_in
z_ala = ALA.bounds[3]-BASE_Z; check(40 <= z_ala <= 45.01, 'altezza ali sopra la base', rd(z_ala, 1), '40-45'); check(prof_r <= PROF_MAX, 'profondita radiale scanalatura', rd(prof_r), PROF_MAX)
cop = max(0, Z_CORNICE_TOP-(ZC-DIAM_ETICHETTA_MM/2)); check(cop == 0, 'cornice QR non copre l\'etichetta', cop, 0)
bianco = (FIN-QR_CODICE_MM)/2; check(bianco >= 5, 'bianco visibile attorno al codice', bianco, 5)
dietro = MONT['base'].bounding_box()[5]; check(dietro < ZC-DIAM_FORO_DISCO_MM/2, 'dal foro si vede lo sfondo: cima della base sotto il foro', rd(dietro), f'< {ZC-DIAM_FORO_DISCO_MM/2}')
sella_v = SELLA.bounds; check(sella_v[2] < EST/2 and sella_v[3] < Z_CORNICE_TOP, 'sella nascosta dal QR', [rd(sella_v[2]), rd(sella_v[3])], [EST/2, Z_CORNICE_TOP])
rep['montaggio'] = {'giochi_misurati_mm': giochi, 'gioco_radiale_fondo_mm': GIOCO_RADIALE, 'scanalatura_mm': LARGH_SCANALATURA, 'profondita_radiale_mm': rd(prof_r), 'altezza_ali_mm': rd(z_ala, 1), 'altezza_abbracciata_mm': rd(H_D),
    'inclinazione_disco_gradi': rd(A_D), 'spostamento_cima_disco_mm': rd((ZC+R-ZP_D)*math.sin(math.radians(A_D))), 'aria_logo_note_mm (misurata fino a 12)': aria, 'estrazione_disco': 'libera' if v2 < 1e-3 else 'BLOCCATA'}
rep['pareti_minime_mm'] = {k: rd(v) for k, v in {'ala davanti in cima (netto labbro)': ALA_PARETE_FRONTE-RAGGIO_INGRESSO, 'ala dietro (netto labbro)': ALA_PARETE_RETRO-RAGGIO_INGRESSO, 'fondo sotto piede QR': BASE_Z-PIEDE_QR[1]-GIOCO-Z_CORPO,
    'cornice attorno al foglio': CORNICE_PARETE, 'cornice nello spigolo': CORNICE_RAGGIO-(CORNICE_RAGGIO-CORNICE_PARETE)*math.sqrt(2), 'cornice fra sede filetto e tasca': CORNICE_SP-CORNICE_TASCA-FILETTO_SEDE, 'fondello': ANELLO_Z, 'anello': ANELLO_LARGH}.items()}
for k, v in rep['pareti_minime_mm'].items(): check(v >= PIENO_MIN, f'parete: {k}', v, PIENO_MIN)

tempo('.. stabilita')
def stabil(md, fatt=1.0):
    mt = md; c = np.array([0, Y_DISCO, ZC])*md
    for n, M in MONT.items(): m = rep['pezzi'][n]['massa_stimata_g']*(fatt if n in ('base', 'fondello') else 1); c = c+m*tm(M).center_mass; mt += m
    c /= mt; a, b = BASE_X/2-SMUSSO_SOTTO, BASE_Y/2-SMUSSO_SOTTO
    ang = [math.degrees(math.atan2(math.hypot(a*d[0], b*d[1])-c[:2]@d, c[2])) for d in (np.array([math.cos(math.radians(t)), math.sin(math.radians(t))]) for t in range(360))]
    return {'massa_totale_g': rd(mt, 1), 'baricentro_mm': [rd(v, 1) for v in c], 'minimo_gradi': rd(min(ang), 1), 'avanti': rd(ang[270], 1), 'indietro': rd(ang[90], 1)}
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
       'quote': {'centro_disco_z': ZC, 'cima_totale_z': rd(ZC+R, 1), 'cornice_lato': EST, 'finestra': FIN, 'tasca_foglio': TASCA, 'margine_bianco_visibile': bianco}, **rep, 'controlli': esiti}
json.dump(rep, open('report.json', 'w'), indent=1, ensure_ascii=False, default=float)

# ---------- composizione anteprime ----------
IM = [FUT[i].result() for i in range(len(LAVORI))]; POOL.shutdown(); SF = (232, 230, 226)
def foglio(nome, W, H, pose, sfondo=SF):
    f = Image.new('RGB', (W, H), sfondo)
    for im, x, y, t in pose: f.paste(im, (x, y+44)); scrivi(f, (x+20, y+8), t)
    f.save(nome)
def freccia(im, da, a, t, s=22): d = ImageDraw.Draw(im); d.line([da, a], fill=(150, 30, 30), width=2); d.text((da[0]+6, da[1]-6), t, font=FT(s), fill=(150, 30, 30))
rif = Image.open('riferimento.png').convert('RGB')
freccia(IM[5], (780, 1125), (655, 1020), 'adesivo facoltativo')
foglio('preview_confronto.png', 2212, 1212, [(rif, 0, 0, 'riferimento'), (IM[5], 1116, 0, 'modello (stessa scala e inquadratura; il QR è un segnaposto)')])
foglio('preview_lato_retro.png', 2016, 1212, [(IM[3], 0, 0, 'lato destro'), (IM[4], 920, 0, 'retro')])
freccia(IM[0], (760, 1410), (640, 1290), 'adesivo facoltativo')
foglio('preview_montaggio_3d.png', 2220, 1588, [(IM[0], 0, 0, 'montaggio con disco simulato (il QR è un segnaposto)'), (IM[1], 1320, 0, "dall'alto"), (IM[2], 1320, 794, 'base, anello verde, fondello, cornice e filetto')])
foglio('preview_logo.png', 2000, 1510, [(IM[8], 0, 0, f'logo: nove pezzi separati incollati sul disco, larghezza {lw:.0f} mm'), (IM[9], 0, 824, 'dima in posizione (arancio solo per chiarezza)'), (IM[10], 1000, 824, 'dima sollevata dopo l\'incollaggio')])
for i, job in ((6, 'nero'), (7, 'verde')):
    for n, (M, t) in PIATTI[job].items():
        e = dim(M); X = 540+(t[0]-128)*4.1; Y = 550-(t[1]-128)*4.1+4; piccolo = n.startswith('logo') or n.startswith('nota')
        scrivi(IM[i], (X, Y), n.replace('logo_', '') if piccolo else f'{n}  {e[0]:.1f}×{e[1]:.1f}×{e[2]:.1f}', 13 if piccolo else 16, (150, 30, 30))
foglio('preview_pezzi.png', 2200, 1150, [(IM[6], 0, 0, 'nero_A1.3mf: piatto A1 256×256 mm'), (IM[7], 1100, 0, 'verde_A1.3mf: piatto A1 256×256 mm')], (255, 255, 255))

# ============================== DOCUMENTI ==============================
mo, sb, pz = rep['montaggio'], rep['stabilita'], rep['pezzi']
def it(v, n=2): return f'{v:.{n}f}'.rstrip('0').rstrip('.').replace('.', ',')
tab = '\n'.join(f"| `{n}` | {d['colore']} | {' × '.join(it(v, 1) for v in d['ingombro_mm'])} | {d['orientazione']} | {it(d['massa_stimata_g'], 1)} |" for n, d in pz.items())
nc = '\n'.join(f'- {e}' for e in err) or '- nessuna'; corr = '\n'.join(f'- {c.replace("mm2", "mm²")}' for c in correzioni) or '- nessuna'
mis = 'misurate' if DISCO_MISURATO else '**DA MISURARE** (usati i valori standard)'
open('README_copisteria.md', 'w').write(f"""# Istruzioni per la copisteria

## 1. QR Spotify

| Voce | Misura |
|---|---|
| Foglietto finito (taglio) | **{it(QR_STAMPATO_MM)} × {it(QR_STAMPATO_MM)} mm**, tolleranza ±0,2 mm, angoli vivi |
| Codice QR (solo i moduli) | **{it(QR_CODICE_MM)} × {it(QR_CODICE_MM)} mm**, centrato |
| Margine bianco | **{it((QR_STAMPATO_MM-QR_CODICE_MM)/2)} mm** su ogni lato, già compreso nei {it(QR_STAMPATO_MM)} mm |
| Colore | nero pieno su bianco, nessuno sfondo e nessuna cornice stampata |
| Scala di stampa | **100%**, senza "adatta alla pagina" |

**Supporto:** cartoncino bianco **opaco** da 160-200 g/m². Niente lucido né plastificazione lucida: i riflessi disturbano la lettura. Spessore massimo, colla compresa: **{it(CORNICE_TASCA-0.1)} mm**.

**File da portare:** PDF o SVG vettoriale; se è un PNG, almeno 1200 × 1200 px. Chiedere 2-3 copie.

Come prepararlo:
1. In Spotify: brano → Condividi → Copia link. Togliere tutto ciò che segue `?` (compreso `?si=...`).
2. Creare un QR **statico** da quel link, correzione errori **M**, senza logo al centro. Serve un QR normale (quadrato), non lo "Spotify Code" a barre.
3. **Provarlo con il telefono** prima di stampare e di nuovo sul foglietto.

La finestra della cornice è {it(FIN)} × {it(FIN)} mm: restano visibili {it(bianco)} mm di bianco attorno al codice. Il foglietto si inserisce da dietro.

## 2. Adesivo "Play our song ♥" (facoltativo)

| Voce | Valore |
|---|---|
| File | `adesivo_scritta.svg`, scala **1:1**, testo già convertito in tracciati |
| Misura della scritta | **{it(AD_L, 1)} × {it(AD_H, 1)} mm** |
| Tratti | aste circa {it(AD_ASTA, 1)} mm; {it(AD_TRATTO, 1)} mm nei raccordi più sottili |
| Colore | verde #1EBE54, da accostare al verde del filamento |

Due modi, a scelta:
- **Stampa su vinile trasparente:** il verde deve essere **coprente** (con fondo bianco sotto), altrimenti sul nero sparisce. Taglio a rettangolo o sagomato con 2 mm di margine. È la scelta consigliata per tratti così sottili.
- **Intaglio in vinile verde** opaco, con pellicola di trasferimento: chiedere prima se il plotter regge questi tratti.

Va al centro del frontale della base, sopra la riga verde. La superficie è curva e mostra gli strati di stampa: pulire e premere bene.
""")
sx, sz = rep['logo']['centro_simbolo_dal_centro_disco_mm']
open('CONTESTO.md', 'w').write(f"""# Portadisco 45 giri + QR Spotify: contesto

_Generato da `genera.py`: i numeri vengono dal modello. Tutti i controlli sono in `report.json`._

**Esito controlli: {ESITO}** ({sum(e['conforme'] for e in esiti)} voci conformi su {len(esiti)})

## Misure del disco: {mis}
- Diametro {it(DIAMETRO_DISCO_MM)} mm, spessore massimo al bordo {it(SPESSORE_DISCO_MM)} mm.
- Misurare con un calibro, scrivere i valori in testa a `genera.py`, mettere `DISCO_MISURATO = True` e rilanciare: si adeguano scanalatura (spessore + 0,6 mm), posizione del logo e dima.

## Obiettivo
Portadisco per un 45 giri vero (Loretta Goggi, *Dispari*, WEA T 18098), nero + verde, che somigli a `riferimento.png`. Bambu Lab A1, ugello 0,4, **senza AMS**: ogni pezzo ha un solo colore. Il disco non si stampa. QR e adesivo si fanno in copisteria (`README_copisteria.md`).

## Regole
Pieno ≥ {it(PIENO_MIN)} mm, foro ≥ {it(FORO_MIN)} mm, ponti ≥ {it(PONTE_MIN)} mm (dima: pareti ≥ {it(DIMA_PARETE_MIN)} mm, gioco {it(DIMA_GIOCO)} mm), gioco {it(GIOCO)} mm per lato, nessun supporto, ribaltamento ≥ {it(RIBALTAMENTO_MIN)}°, interferenza 0, scanalatura profonda al massimo {it(PROF_MAX)} mm. Se una voce non è rispettata l'esito diventa NON CONFORME. Dietro il disco solo ali e sella: non aggiungere steli, blocchi o altri pezzi.

## Pezzi e orientazione
| Pezzo | Colore | Ingombro sul piatto (mm) | Orientazione | Massa stimata (g) |
|---|---|---|---|---|
{tab}

STL e 3MF sono già orientati così. La dima è un attrezzo: qualunque colore va bene.

## Come funziona
- **Disco:** appoggia in una scanalatura da {it(LARGH_SCANALATURA)} mm, profonda al massimo {it(mo['profondita_radiale_mm'])} mm, fra due ali alte {it(mo['altezza_ali_mm'], 1)} mm e una sella bassa nascosta dal QR. Oscilla al massimo di {it(mo['inclinazione_disco_gradi'])}° per verso. Si sfila verso l'alto con logo e note incollati.
- **Base:** fondello nero, anello verde da {it(ANELLO_H)} mm e corpo ovale, impilati e incollati. Altezza totale {it(BASE_Z)} mm.
- **Cornice QR:** nera, {it(EST)} mm di lato, con filetto verde da {it(FILETTO_L)} mm incollato in una sede frontale da {it(FILETTO_SEDE)} mm.
- **Stabilità:** ribaltamento minimo {it(sb['nominale']['minimo_gradi'], 1)}°, {it(sb['sfavorevole']['minimo_gradi'], 1)}° nel caso sfavorevole ({sb['ipotesi']}).

## Montaggio
**Attenzione: logo e note si incollano sul vinile vero.** La colla può rovinare il disco **in modo permanente**, e la cianoacrilato può lasciare aloni bianchi anche lontano dal punto incollato. Quella facciata non si potrà più ascoltare. Provare prima su un disco senza valore.

1. **Prova a secco** di tutto, disco compreso, senza colla.
2. **Base:** incollare l'anello verde e il corpo sul fondello, allineando i bordi. Poca colla, lontana dal bordo esterno.
3. **Cornice:** incollare il filetto nella sede davanti e il foglio QR nella tasca dietro; infilare il piede nella base.
4. **Dima:** togliere il disco dalla base e appoggiarlo in piano su un panno pulito. È delicata: maneggiarla dal bordo. Posare `dima_logo` con il bordino contro il bordo del disco e la tacca in basso sull'asse verticale dell'etichetta (il centro della scritta "wea").
5. **Logo:** provare i nove pezzi nelle finestre. Il simbolo è tondo e può ruotare: le due tacche della sua finestra indicano gli estremi dell'arco più lungo.
6. **Fissaggio:** meglio **biadesivo sottile** ritagliato più piccolo del pezzo; in alternativa colla in **quantità minima**, una goccia al centro, che non deve arrivare alla dima.
7. Sollevare la dima **dalla faccia del disco** (non farla scorrere di lato) prima che un'eventuale sbavatura asciughi.
8. **Note:** centro a {it(NOTA_X, 1)} mm a sinistra e a destra dell'asse e {it(-NOTA_Z, 1)} mm sotto il centro del disco. Il punto più basso resta a {it(qn['bordo_disco'], 1)} mm dal bordo. Non hanno una dima.
9. Rimettere il disco sulla base solo a colla del tutto asciutta.
10. Facoltativo: adesivo "Play our song ♥" sul frontale.

## Non conformità
{nc}

## Scelte da conoscere
- Le lettere del logo distano almeno {it(vic, 1)} mm e la "S" è alta {it(ALT_S, 1)} mm: fra due finestre della dima restano {it(par, 1)} mm.
- La dima è un attrezzo provvisorio: per le sue pareti il minimo è {it(DIMA_PARETE_MIN)} mm. Finestre della dima e retro delle lettere hanno uno smusso di {it(SMUSSO_PIATTO)} mm verso il piatto, contro il primo strato schiacciato; nei punti più stretti il primo strato della dima è quindi largo circa {it(par-2*(SMUSSO_PIATTO-.1), 1)} mm.
- Il simbolo è a {it(-sx, 1)} mm a sinistra e {it(sz, 1)} mm sopra il centro: poco più in basso che nella foto, per stare a {it(LOGO_MARG['bordo'], 1)} mm dal bordo del disco.
- Le note sono qualche millimetro più in alto che nella foto, dove escono dal bordo del disco.
- La sede del filetto si stampa verso il piatto: il suo cielo è un ponte di {it(FILETTO_L+2*GIOCO)} mm appoggiato ai due lati. Tenere i supporti **disattivati**.
- La riga verde non è luminosa.

## Correzioni automatiche dello script
{corr}

## Stampa (punto di partenza, da confermare nello slicer)
| | Nero | Verde |
|---|---|---|
| Materiale | PLA nero | PLA verde |
| Strato | 0,20 mm | 0,16-0,20 mm |
| Pareti | 3 | 4 |
| Riempimento | {it(RIEMPIMENTO*100)}% gyroid | 100% |
| Supporti | no | no |
| Brim | no (dima: 3 mm se si solleva) | 2-3 mm solo su "i" e puntino, se si staccano |
| Piatto | PEI, 60-65 °C | PEI, 60-65 °C |

I 3MF contengono geometria, posizione e colore, **non** il profilo di stampa: in Bambu Studio scegliere A1 0,4 e il filamento. Non attivare "disponi automaticamente".

## Punti aperti
- Disco: {mis}.
- Non provato nello slicer né stampato.
- Link del brano da scegliere e QR da creare: quello nelle anteprime è un segnaposto illeggibile.
- Nome e logo Spotify sono marchi registrati: per uso personale o regalo, non per la vendita.
""")
tempo('fine')
print(ESITO); print('\n'.join(err))
sys.exit(0 if ESITO == 'OK' else 1)
