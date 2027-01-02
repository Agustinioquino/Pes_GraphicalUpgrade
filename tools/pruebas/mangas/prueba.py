# Prueba sin juego del "brazo bajo la manga larga" (fila 879): repite en Python las dos cuentas nuevas con los modelos de verdad.
#   1) cuerpo.cpp KitClsPresent: que malla del kit es una manga larga (3), una manga sobre camiseta interior larga (4) o no (1 / 2).
#      El buffer de posiciones se arma como en el juego: todas las mallas del fmdl seguidas; la cuenta vieja lee indices / 3 vertices.
#   2) pes_skintone.hlsli PesArmSleeveHide: que vertices de la piel dejan de dibujarse (brazo de cuerpo_u, torso, pedacito de la muneca).
# Uso: python3 prueba.py <carpeta uniform/nocloth/#Win> <cuerpo_u_1.fmdl>      (los modelos no van al repo)
import sys, os, glob, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "fox"))
import fmdl
cA = np.array([0.2631, 1.3704, 0.0195]); nA = np.array([0.7611, -0.6432, -0.0839])
def sr(p):
    q = np.c_[np.abs(p[:, 0]), p[:, 1], p[:, 2]] - cA; s = q @ nA
    return s, np.linalg.norm(q - s[:, None] * nA, axis=1)
def cuenta(p):
    s, r = sr(p); return int(((s > 0.20) & (s < 0.50) & (r < 0.13)).sum()), int((s < 0.12).sum())
def clasificar(path):
    ms = [m for m in fmdl.meshes(fmdl.Fmdl(path)) if m["pos"] is not None and m["faces"] is not None and len(m["pos"])]
    vb = np.concatenate([m["pos"] for m in ms]); allA = cuenta(vb)[0]; out = []; base = 0
    for m in ms:
        nidx = len(m["faces"]) * 3; f = m["faces"]; ilo, ihi = int(f.min()), int(f.max())
        nold = min(nidx // 3, len(vb) - base)
        y1 = vb[base:base + nold, 1].max(); st = 1 if y1 > 1.25 else 2
        a, b = cuenta(vb[base + ilo:base + ihi + 1])
        if st == 1 and b >= 8: st = 3 if a >= 24 else (4 if allA >= 24 else 1)
        out.append((nidx, st, a, b)); base += len(m["pos"])
    return out
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def oculto(p):
    s, r = sr(p); return ss(0.008, 0.016, s) * (1 - ss(0.385, 0.395, s)) * (1 - ss(0.11, 0.13, r))
ESPERADO = {"sleeve_long": 3, "sleeve_glove": 3, "s_inner": 4, "sleeve_short": 1, "sleeve_half": 1, "pants": 2}
mal = 0
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.fmdl"))):
    n = os.path.basename(f); r = clasificar(f); mx = max(st for _, st, _, _ in r)
    esp = next((v for k, v in ESPERADO.items() if n.startswith(k)), None)
    if n.startswith("s_inner"):   # las mangas cortas de afuera dan 4 y la interior (9990 / 9714 / 8640) da 3
        ok = all((st == 3) == (i in (9990, 9714, 8640)) for i, st, _, _ in r if st in (3, 4)) and any(st == 4 for _, st, _, _ in r)
    else: ok = esp is None or mx == esp
    mal += not ok
    print("%-28s %s  %s" % (n, "bien" if ok else "MAL ", " ".join("%d:%d(a%d b%d)" % x for x in r)))
ms = [m for m in fmdl.meshes(fmdl.Fmdl(sys.argv[2])) if m["pos"] is not None and m["faces"] is not None and len(m["pos"])]
for m in ms:
    nidx = len(m["faces"]) * 3; h = oculto(m["pos"]); s, r = sr(m["pos"])
    # triangulos que el PS descarta enteros (los tres vertices ocultos) y los que quedan a medias
    f = m["faces"]; hv = h[f]; ent = int((hv.min(1) > 0.75).sum()); med = int(((hv.max(1) > 0.0) & (hv.min(1) <= 0.75)).sum())
    print("cuerpo_u malla de %5d indices: %4d de %4d vertices ocultos (%.0f %%), triangulos enteros %d, a medias %d, intactos %d; tramo oculto %.3f..%.3f m" % (
        nidx, int((h > 0.75).sum()), len(h), 100.0 * (h > 0.75).mean(), ent, med, len(f) - ent - med, s[h > 0.75].min() if (h > 0.75).any() else 0, s[h > 0.75].max() if (h > 0.75).any() else 0))
    if nidx == 37752: mal += (h > 0.75).mean() < 0.80          # el brazo: casi todo
    elif nidx in (26634, 27201, 34683): mal += (h > 0.0).sum() > 0   # el torso: nada
for f in sorted(glob.glob(os.path.join(sys.argv[1], "s*.fmdl"))):   # el pedacito de piel de la muneca (534 / 1326 / 153 indices) no se toca mas alla de lo que tapa la manga
    ms = [m for m in fmdl.meshes(fmdl.Fmdl(f)) if m["pos"] is not None and m["faces"] is not None and len(m["pos"])]
    fin = max(sr(m["pos"])[0].max() for m in ms if len(m["faces"]) * 3 > 2000)
    for m in ms:
        s, r = sr(m["pos"])
        if s.min() > 0.3:
            h = oculto(m["pos"]); vis = s[h < 0.75]
            ok = (h > 0.75).sum() == 0 or s[h > 0.75].max() < fin
            mal += not ok
            print("%-28s muneca de %4d indices (%.3f..%.3f m): %3d de %3d vertices ocultos, todos antes del fin de la manga (%.3f m): %s" % (os.path.basename(f), len(m["faces"]) * 3, s.min(), s.max(), int((h > 0.75).sum()), len(h), fin, "si" if ok else "NO"))
print("TODO BIEN" if not mal else "FALLAS: %d" % mal); sys.exit(1 if mal else 0)
