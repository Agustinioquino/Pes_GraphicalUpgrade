#!/usr/bin/env python3
"""Mide la luz de un cuadro redibujado (los .npy de redibujar: float32 RGBA, lineal, HDR, sin la curva de color) y arma la imagen para mirar.

  medir_luz.py base_redibujo0.npy [opcion_redibujo0.npy ...] [--recorte x0,y0,x1,y1] [--salida hoja.png]

Por cada archivo: piel al sol rojo/verde y verde/azul, sol contra sombra, color de la sombra y piel contra el blanco de la camiseta, todo en
luz lineal de verdad (en una foto JPG la curva de color aprieta lo claro y la relacion sol / sombra sale mas chica de lo que es).
Real (estudios, ver piel_veredicto.py): rojo/verde 1.54 a 1.89, verde/azul 1.31 a 1.50, sol/sombra 3 a 8 con sombra mas azul, piel/blanco 0.46 0.27 0.20.
La hoja pone todos con la MISMA exposicion (la del primero) y una curva sRGB simple: sirve para comparar entre si, no es la imagen del juego.
"""
import sys

import numpy as np

LW = np.array([0.2126, 0.7152, 0.0722], np.float32)


def suavizar(a, r):
    k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2).astype(np.float32)
    k /= k.sum()
    p = len(k) // 2
    a = np.pad(a, p, mode="edge")
    a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 1, a)


def medir(img):
    rgb = np.nan_to_num(img[..., :3].astype(np.float32), posinf=0.0, neginf=0.0).clip(0, None)
    lum = rgb @ LW
    ref = max(float(np.percentile(lum, 99)), 1e-6)
    n, l = rgb / ref, lum / ref
    paso = max(1, max(l.shape) // 480)                      # la mascara se arma en chico
    ns, ls = n[::paso, ::paso], l[::paso, ::paso]
    sv = suavizar(ls, 2)
    r, g, b = ns[..., 0], ns[..., 1], ns[..., 2]
    piel = (r > g) & (g > b) & (r / np.maximum(g, 1e-5) > 1.08) & (r / np.maximum(g, 1e-5) < 4.5) & (g > 0.002) & (np.abs(ls - sv) < 0.10 * sv + 0.004)
    if piel.sum() < 0.01 * piel.size:
        return None
    v, c = ls[piel], ns[piel]
    o = np.argsort(v)
    k = len(o)
    sol, som = c[o[int(.60 * k):int(.95 * k)]].mean(0), c[o[int(.05 * k):max(int(.30 * k), int(.05 * k) + 1)]].mean(0)
    m = dict(rg=sol[0] / sol[1], gb=sol[1] / sol[2], ss=float(sol @ LW) / max(float(som @ LW), 1e-6), rg_sombra=som[0] / som[1], gb_sombra=som[1] / som[2],
             piel_pct=100.0 * piel.mean(), ref=ref, blanco=None)
    # pasto: si la piel a la sombra se aclara y el pasto de al lado no, el jugador queda "pegado" encima. Solo vale si en el cuadro hay pasto
    # al sol Y a la sombra (dos grupos separados); si no, queda en None.
    pa = (g > r * 1.15) & (g > b * 1.4) & (g > 0.004)
    m["pasto"] = None
    if pa.sum() > 0.03 * pa.size:
        lp = np.sort(np.log(ls[pa]))
        hi, lo = lp[int(.90 * len(lp))], lp[int(.10 * len(lp))]
        medio = ((lp > lo + 0.35 * (hi - lo)) & (lp < lo + 0.65 * (hi - lo))).mean()
        if hi - lo > np.log(2.0) and medio < 0.15:
            m["pasto"] = float(np.exp(lp[lp > (hi + lo) / 2].mean() - lp[lp <= (hi + lo) / 2].mean()))
    mx, mn = ns.max(-1), ns.min(-1)
    bl = (mx > 0.25) & ((mx - mn) / np.maximum(mx, 1e-5) < 0.14)
    if bl.sum() > 0.004 * bl.size:
        w = ns[bl]
        w = w[np.argsort(w @ LW)[len(w) // 2:]].mean(0)
        m["blanco"] = tuple(float(x) for x in sol / w)
    return m


def a_srgb(rgb, ref):
    a = np.clip(rgb[..., :3] / ref * 0.9, 0, 1)
    return (np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    rec = [int(x) for x in a[a.index("--recorte") + 1].split(",")] if "--recorte" in a else None
    salida = a[a.index("--salida") + 1] if "--salida" in a else None
    arch = [x for i, x in enumerate(a) if x.endswith(".npy")]
    ref0, tiras = None, []
    print("%-34s %6s %6s %7s %9s %9s  %s" % ("archivo", "R/V", "V/A", "sol/som", "R/V somb", "V/A somb", "piel / blanco"))
    for f in arch:
        im = np.load(f)
        if rec:
            im = im[rec[1]:rec[3], rec[0]:rec[2]]
        m = medir(im)
        if not m:
            print("%-34s sin piel a la vista" % f[-34:])
            continue
        ref0 = ref0 or m["ref"]
        bl = "%.2f %.2f %.2f" % m["blanco"] if m["blanco"] else "sin blanco en cuadro"
        print("%-34s %6.2f %6.2f %7.1f %9.2f %9.2f  %s" % (f[-34:], m["rg"], m["gb"], m["ss"], m["rg_sombra"], m["gb_sombra"], bl))
        if m["pasto"]:
            print("%-34s pasto al sol / pasto a la sombra %.1f (si la piel queda muy por debajo de esto, el jugador a la sombra se despega del piso)" % ("", m["pasto"]))
        tiras.append(a_srgb(np.nan_to_num(im).clip(0, None), ref0))
    if salida and tiras:
        from PIL import Image
        Image.fromarray(np.concatenate(tiras, 1)).save(salida)
        print("hoja:", salida)


if __name__ == "__main__":
    main()
