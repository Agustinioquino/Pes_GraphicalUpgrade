# (02/01/2027 vcc50i, Agustin: "deberias revisar a fondo" / "revisa uniones y problemas con la luz") AUDITORIA DE LOS DATOS POR VERTICE
# que la DLL enlaza a cada malla por su cantidad de indices (src/manos.cpp: kLimbs -> t126, kVars / kLegVars -> t127).
# Por cada renglon de esas tablas busca la malla viva con esa cantidad de indices y comprueba:
#   t127 (fisico): que el reposo guardado sea el de la malla (si no, el shader no lo usa y ese pedazo no cambia con el fisico);
#                  normales de robusto / atletico del mismo lado que el del modelo (si no, luz al reves); desplazamientos sin NaN;
#                  izquierda y derecha parecidas.
#   t126 (musculo): tipo, cantidad de vertices, huesos de la cabecera dentro de la paleta y con el nombre esperado, caja y suma de control
#                  de las prendas, pesos entre 0 y 1.
#   UNIONES: en los puntos soldados entre dos mallas, el fisico mueve igual a los dos lados? (si no, la costura se abre o hace escalon)
# Uso: python3 -I auditar_datos.py <src/manos.cpp> <carpeta textures> <carpeta fmdl> [<carpeta fmdl> ...]
import sys, os, re, struct, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(AQUI)]
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
from auditar_modelos import crudo

def rd(p):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12)
    return np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4)

def tablas(cpp):
    s = open(cpp, encoding='latin-1').read(); T = {}
    for nom in ('kLimbs', 'kVars', 'kLegVars'):
        m = re.search(r'static const \w+ %s\[\] = \{(.*?)\n\};' % nom, s, re.S)
        T[nom] = [(int(a), b, c) for a, b, c in re.findall(r'\{\s*(\d+),\s*"file:textures\\\\([^"]+)"([^}]*)\}', m.group(1))]
    return T

def vivas(dirs):
    V = {}
    for d in dirs:
        for fn in sorted(os.listdir(d)):
            if not fn.endswith('.fmdl'): continue
            try: f = Fmdl(os.path.join(d, fn)); MS = meshes(f); CR = crudo(f)
            except Exception: continue
            for k, M in enumerate(MS):
                if M['pos'] is None or M['faces'] is None: continue
                V.setdefault(3 * len(M['faces'].reshape(-1, 3)), []).append((fn, k, M, f, CR[k]))
    return V

def usados(M):
    F = M['faces'].reshape(-1, 3); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    u = np.zeros(M['nvert'], bool); u[F.ravel()] = True; return u

def var(D, M, et):
    """devuelve (lineas, dA, dC por vertice o None)"""
    out = []; h, w = D.shape[:2]; R = 10 if h % 10 == 0 else 7; nv = M['nvert']; P = M['pos'].astype(np.float64); us = usados(M)
    if w < nv: return ['      ANCHO: el archivo trae %d vertices y la malla %d' % (w, nv)], None, None
    if not np.isfinite(D).all(): out.append('      NaN en los datos')
    nver = min(h // R, 8); best = np.full(nv, 1e9); bk = np.zeros(nv, int)
    for k in range(nver):
        d = np.linalg.norm(D[R * k, :nv, :3] - P, axis=1); m = d < best; best[m] = d[m]; bk[m] = k
    ok = best < 1e-3
    if (~ok & us).any():
        out.append('      REPOSO: %d de %d vertices en uso (%.1f %%) no coinciden con el archivo (a mas de 1 mm; mediana %.0f mm): en ellos el fisico NO se aplica' % (
            int((~ok & us).sum()), int(us.sum()), 100 * (~ok & us).sum() / max(us.sum(), 1), 1000 * np.median(best[~ok & us])))
    ii = np.arange(nv); dA = D[R * bk + 1, ii, :3].astype(np.float64); dC = D[R * bk + 4, ii, :3].astype(np.float64)
    dA[~ok] = 0; dC[~ok] = 0
    if R == 10:
        nb = D[R * bk + 8, ii, :3].astype(np.float64); m = ok & us
        for r, nm in ((2, 'robusto'), (5, 'atletico')):
            n = D[R * bk + r, ii, :3].astype(np.float64); c = (n * nb).sum(1); ln = np.linalg.norm(n, axis=1)
            for lado, ml in (('izq', m & (P[:, 0] > 0)), ('der', m & (P[:, 0] <= 0))):
                if ml.sum() and (c[ml] < 0).mean() > 0.002: out.append('      LUZ: normal de %s dado vuelta en %.0f %% de la %s' % (nm, 100 * (c[ml] < 0).mean(), 'izquierda' if lado == 'izq' else 'derecha'))
            if m.sum() and ((ln[m] < 0.9) | (ln[m] > 1.1)).mean() > 0.002: out.append('      LUZ: normal de %s con largo distinto de 1 en %d vertices' % (nm, int(((ln[m] < 0.9) | (ln[m] > 1.1)).sum())))
        if M['nrm'] is not None and m.sum():
            c = (nb * M['nrm'][:, :3]).sum(1) / (np.linalg.norm(nb, axis=1) + 1e-9)
            if (c[m] < 0.94).mean() > 0.01: out.append('      LUZ: el normal "base" del archivo difiere del modelo en mas de 20 grados en %.0f %% (con la base esculpida prendida, x289)' % (100 * (c[m] < 0.94).mean()))
    la, lc = np.linalg.norm(dA, axis=1), np.linalg.norm(dC, axis=1)
    iz, de = us & ok & (P[:, 0] > 0.01), us & ok & (P[:, 0] < -0.01)
    s = '      fisico: robusto hasta %.1f mm, atletico hasta %.1f mm' % (1000 * la[us].max(), 1000 * lc[us].max())
    if iz.sum() > 50 and de.sum() > 50:
        a1, a2 = np.percentile(la[iz], 95), np.percentile(la[de], 95); c1, c2 = np.percentile(lc[iz], 95), np.percentile(lc[de], 95)
        s += ' | p95 izq / der: robusto %.1f / %.1f mm, atletico %.1f / %.1f mm' % (1000 * a1, 1000 * a2, 1000 * c1, 1000 * c2)
        if max(abs(a1 - a2), abs(c1 - c2)) > 0.0015: out.append('      ESPEJO: el fisico mueve distinto la izquierda que la derecha')
    if max(la[us].max(), lc[us].max()) > 0.04: out.append('      desplazamiento de mas de 4 cm (raro)')
    return [s] + out, dA, dC

def limb(D, M, f, cr, fn):
    out = []; h, w = D.shape[:2]; nv = M['nvert']; H = D[0]; typ = int(round(float(H[0, 0])))
    pal = [f.bones[b]['name'] for b in (f.groups[cr[2]] if cr[2] < len(f.groups) else [])]
    s = '      musculo: tipo %d, %d filas, ancho %d (malla %d vertices)' % (typ, h, w, nv)
    if not np.isfinite(D).all(): out.append('      NaN en los datos')
    if h >= 2 and w < nv and typ >= 4: out.append('      ANCHO: el archivo trae %d columnas y la malla %d vertices' % (w, nv))
    if typ in (4, 5, 6) and h >= 2:
        if h > 7: out.append('      FILAS: mas de 7 (pes_hands lo toma por una mano)')
        for lado, t in (('izq', 1), ('der', 2)):
            a, b = int(round(float(H[t, 0]))), int(round(float(H[t, 1])))
            na = pal[a] if 0 <= a < len(pal) else 'FUERA'; nb_ = pal[b] if 0 <= b < len(pal) else 'FUERA'
            esp = 'l' if lado == 'izq' else 'r'
            if typ != 5 and not ('thigh' in na and 'leg' in nb_ and na.endswith('_' + esp) and nb_.endswith('_' + esp)):
                out.append('      HUESOS: la cabecera de la %s apunta a "%s" y "%s" (lugares %d y %d de una paleta de %d)' % (lado, na, nb_, a, b, len(pal)))
            s += ' | %s: %s, %s' % (lado, na, nb_)
        W = D[1, :nv]
        if (W.min() < -0.01) or (W.max() > 1.01): out.append('      pesos fuera de 0 a 1 (%.2f a %.2f)' % (W.min(), W.max()))
        if typ == 6 or float(H[9, 3]) > 0.5:
            P = M['pos']; mn, mx = H[9, :3], H[10, :3]
            if ((P < mn - 1e-4) | (P > mx + 1e-4)).any(): out.append('      CAJA: %d vertices de la prenda caen fuera de la caja de la cabecera (el shader no mueve la prenda)' % int(((P < mn - 1e-4) | (P > mx + 1e-4)).any(1).sum()))
            if h >= 7:
                chk = P[:, 0] + 3 * P[:, 1] + 7 * P[:, 2]; e = np.abs(D[6, :nv, 3] - chk)
                if (e > 1e-3).any(): out.append('      CONTROL: %d vertices no pasan la suma de control del reposo (ahi el musculo no mueve la prenda)' % int((e > 1e-3).sum()))
    return [s] + out

def main(cpp, dt, dirs):
    T = tablas(cpp); V = vivas(dirs); out = []; DA = {}
    for tab in ('kLegVars', 'kVars', 'kLimbs'):
        out.append('== %s (%s)' % (tab, 't126 musculo' if tab == 'kLimbs' else 't127 fisico'))
        for ni, fn, resto in T[tab]:
            p = os.path.join(dt, fn)
            if not os.path.exists(p): out.append('   %6d %-40s FALTA EL ARCHIVO' % (ni, fn)); continue
            if ni not in V: continue                                    # renglon viejo: ninguna malla viva tiene esa cantidad
            D = rd(p)
            vistos = {}
            for (mf, k, M, f, cr) in V[ni]:
                if tab == 'kLimbs': L = limb(D, M, f, cr, fn)
                else:
                    L, dA, dC = var(D, M, '%s[%d]' % (mf, k))
                    if dA is not None: DA[(mf, k)] = (dA, dC)
                vistos.setdefault('\n'.join(L), []).append('%s malla %d' % (mf, k))
            for txt, quien in vistos.items():
                out.append('   %6d %-40s -> %s%s' % (ni, fn, quien[0], (' (y %d mas con el mismo resultado: %s)' % (len(quien) - 1, ', '.join(q.split('.fmdl')[0] for q in quien[1:]))) if len(quien) > 1 else ''))
                out.append(txt)
    # uniones: puntos soldados entre mallas distintas, fisico a cada lado
    out.append('== UNIONES: fisico a cada lado de los puntos soldados entre mallas')
    # (puntos en EXACTAMENTE la misma posicion; las mallas colapsadas en un punto, escondidas a proposito, no cuentan; de los cuerpo_u
    #  solo el primero: los seis traen las mismas mallas)
    ent = []; lugar = {}
    for ni, L in V.items():
        for (mf, k, M, f, cr) in L:
            if mf.startswith('cuerpo_u_') and mf != 'cuerpo_u_1.fmdl': continue
            u = np.where(usados(M))[0]
            if not len(u): continue
            P32 = np.ascontiguousarray(M['pos'][u], np.float32); keys = [x.tobytes() for x in P32]
            cnt = {}
            for q in keys: cnt[q] = cnt.get(q, 0) + 1
            e = len(ent); ent.append((mf, k))
            for q, v in zip(keys, u):
                if cnt[q] > 8: continue                                 # racimo colapsado
                lugar.setdefault(q, {}).setdefault(e, int(v))
    z = np.zeros(3); por = {}
    for q, d in lugar.items():
        if len(d) < 2: continue
        es = sorted(d)
        for x in range(len(es)):
            for y in range(x + 1, len(es)): por.setdefault((es[x], es[y]), []).append((d[es[x]], d[es[y]]))
    def dd(e, v, c):
        d = DA.get(ent[e]); return d[c][v] if d is not None else z
    n = 0
    for (ei, ej), L in sorted(por.items()):
        i, j = ent[ei], ent[ej]
        ea = max(np.linalg.norm(dd(ei, x, 0) - dd(ej, y, 0)) for x, y in L); ec = max(np.linalg.norm(dd(ei, x, 1) - dd(ej, y, 1)) for x, y in L)
        tiene = (i in DA, j in DA)
        if max(ea, ec) > 2e-4:
            n += 1; out.append('   ESCALON: %s[%d] (%s) con %s[%d] (%s): %d puntos soldados; con fisico robusto se separan hasta %.1f mm, con atletico hasta %.1f mm' % (
                i[0], i[1], 'con fisico' if tiene[0] else 'SIN fisico', j[0], j[1], 'con fisico' if tiene[1] else 'SIN fisico', len(L), 1000 * ea, 1000 * ec))
        else: out.append('   bien: %s[%d] con %s[%d], %d puntos soldados, el fisico los mueve igual (dif. max %.2f mm)' % (i[0], i[1], j[0], j[1], len(L), 1000 * max(ea, ec)))
    if not n: out.append('   ninguna costura se separa con el fisico')
    print('\n'.join(out)); return out

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
