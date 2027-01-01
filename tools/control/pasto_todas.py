"""Todas las opciones del pasto en la camara que Agustin deje quieta (repeticion en pausa): foto y ms de cada una. No guarda nada.

  python pasto_todas.py <carpeta> <vista> <parte>      parte: aspecto | luz | sombra
  python pasto_todas.py --cortes <carpeta con fotos>   (sin juego) mide el corte y las franjas de cada foto

aspecto = calidades, mallas y arreglos de los cortes (cuadricula de matas, corte oscuro). luz = el sol gira con la camara quieta, con sus valores y con
los arreglos. sombra = que parte pone cada sombra. Un minuto y pico cada parte. Pitido agudo: no mover; dos graves: termino.
Entre opciones vuelve todo a sus valores; si se corta, el panel los devuelve solo a los 30 s."""
import csv
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ARR = "x904=1, w904=1"                                    # matas sin cuadricula + tarjetas igualadas a las hojas 3D
SOL = "x101=1, x450=1, y450=1, w450=0, "                  # sol libre con sombras que lo siguen; giro medido desde el del partido
SIN3D = "w58=0, x123=0, x139=0"


def series():
    from pasto_vistas import FAB, MED
    return {
        "aspecto": [("tus_valores", ""), ("x61_liviana", "x61=0"), ("x61_media", "x61=1"), ("x61_alta", "x61=2"), ("x61_maxima", "x61=3"),
                    ("intermedio", MED), ("fabrica", FAB), ("sin_3d", "w58=0"), ("sin_3d_simple", SIN3D), ("hojas_tapadas", "x915=1"),
                    ("sin_cuadricula", "x904=1"), ("corte_igualado", "w904=1"), ("arreglos", ARR), ("arreglos_intermedio", MED + ", " + ARR),
                    ("arreglos_fabrica", FAB + ", " + ARR), ("arreglos_angostas", ARR + ", x432=2"), ("tus_valores_2", "")],
        "luz": [("tus_valores", "")] + [(n + "_" + k, SOL + "y101=%d, z101=%d" % (g, h) + e) for n, g, h in
                (("sol_0", 0, 45), ("sol_90", 90, 45), ("sol_180", 180, 45), ("sol_270", 270, 45), ("sol_bajo", 0, 15))
                for k, e in (("igual", ""), ("arreglos", ", z57=1, " + ARR))] + [("luz_unica", "w444=1, w81=0, w413=0"), ("tus_valores_2", "")],
        "sombra": [("tus_valores", ""), ("sin_contacto_hojas", "y513=0"), ("sin_sombra_hojas", "y106=0, y10=0, z413=0, x513=0, z328=0, z334=0"),
                   ("sin_rayos", "x800=0"), ("solo_rayos", "z800=1"), ("sin_ambiente_rayos", "x808=0"), ("sin_oclusion_juego", "z48=0"),
                   ("sol_falso_queda", "w890=0"), ("sombra_motor_original", "y20=0"), ("primer_tramo_15", "x914=15"), ("quien_dibuja", "w107=9"),
                   ("tus_valores_2", "")]}


def correr(carpeta, vista, parte):
    from control import filas, foto, mandar, pedir
    from pasto_vistas import datos, esperar_juego, pitar            # este datos() espera si el juego deja de dibujar un momento
    ops = [(n, filas(f)) for n, f in series()[parte]]
    esperar_juego(False)
    sal = os.path.join(carpeta, time.strftime("%H%M%S_") + re.sub(r"[^A-Za-z0-9_-]", "_", vista) + "_" + parte)
    os.makedirs(sal)
    def esperar(n):
        d, tope = datos(), time.time() + 40
        fin = int(d["cuadro"]) + n
        while int(datos()["cuadro"]) < fin:
            if time.time() > tope:
                raise RuntimeError("el juego casi no avanza")
            time.sleep(0.05)

    vivo = lambda: json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    v0, fijas = vivo(), [(0, 375, 1.0), (3, 129, 0.0)]     # medidor de la placa; camara automatica quieta
    suyas = {(c, f): float(v0[f][c] or 0) for c, f in sorted({(c, f) for _, fs in ops for c, f, _ in fs})}
    todas = {**suyas, **{(c, f): float(v0[f][c] or 0) for c, f, _ in fijas}}
    res, t0 = [], time.time()
    pitar(1600)
    try:
        for i, (n, fs) in enumerate(ops):
            mandar("/api/prueba", on=1)
            pon = dict(suyas)
            pon.update({(c, f): x for c, f, x in fs + fijas})
            mandar("/api/set", "\n".join("%d %d %g" % (f, c, x) for (c, f), x in pon.items()))
            esperar(30 if parte != "aspecto" else 12)      # sol y sombras se rehacen en varios cuadros; el TAA se asienta
            a = datos()
            esperar(12)
            b = datos()
            if b["escena"] != "repeticion":
                raise RuntimeError("cambio la escena")
            g = max(1, int(b["gpu_cuadros"]) - int(a["gpu_cuadros"]))
            ms = (float(b["gpu_total_ms"]) - float(a["gpu_total_ms"])) / g
            with open(os.path.join(sal, "%02d_%s.jpg" % (i, n)), "wb") as h:
                h.write(foto("%s_%s" % (vista, n)))
            res.append((n, "%.1f" % ms))
            print("  %-24s placa %6.1f ms" % (n, ms), flush=True)
    except (KeyboardInterrupt, OSError, RuntimeError) as e:
        print("  cortada: %r" % e, flush=True)
    finally:
        mandar("/api/prueba", on=0)
        pitar(500, 400)
    ahora = vivo()
    mal = ["%s%d" % ("xyzw"[c], f) for (c, f), x in todas.items() if abs(float(ahora[f][c] or 0) - x) > 1e-4]
    print("valores: " + ("SIN DEVOLVER " + " ".join(mal) if mal else "todos volvieron") + "  (%.0f s)" % (time.time() - t0))
    with open(os.path.join(sal, "tabla.csv"), "w", newline="", encoding="utf-8") as h:
        csv.writer(h).writerows([("opcion", "placa_ms")] + res)
    print("guardado en " + sal)


def cortes(carpeta):
    """cortes = los dos mayores escalones de luz entre dos franjas de 30 filas vecinas de pasto (en %; el contacto de un pie o la pelota tambien cuenta). franjas = fuerza de lo que se repite en filas (en %)."""
    import numpy as np
    from PIL import Image
    for r in sorted(glob.glob(os.path.join(carpeta, "*.jpg"))):
        im = np.asarray(Image.open(r).convert("RGB")).astype(np.float32)
        y = im @ np.array([.2126, .7152, .0722], np.float32)
        pasto = (im[..., 1] > im[..., 0] * 1.04) & (im[..., 1] > im[..., 2] * 1.5)
        n = pasto.sum(1)
        ok = n > im.shape[1] * .35
        p = np.where(ok, (y * pasto).sum(1) / np.maximum(n, 1), np.nan)
        med = lambda a: np.nanmean(a) if np.isfinite(a).sum() > 20 else np.nan
        esc = [(abs(med(p[k:k + 30]) / med(p[k - 30:k]) - 1) * 100, k) for k in range(30, len(p) - 30, 3)]
        esc = [e for e in esc if e[0] == e[0]]
        if not esc:
            print("%-32s sin pasto suficiente" % os.path.basename(r))
            continue
        q = p[ok][: ok.sum() // 2 * 2]
        q = q / np.convolve(np.pad(q, 40, "edge"), np.ones(81) / 81, "valid") - 1
        f = np.abs(np.fft.rfft(q * np.hanning(len(q)))) * 4 / len(q)
        uno = max(esc)
        dos = max([e for e in esc if abs(e[1] - uno[1]) > 120] or [(0, 0)])
        print("%-32s luz %5.1f  cortes %5.1f %% (fila %4d) y %5.1f %% (fila %4d)  franjas %5.2f %%" % (os.path.basename(r), np.nanmean(p), *uno, *dos, 100 * f[len(q) // 80:len(q) // 6].max()))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--cortes":
        cortes(a[1])
    elif len(a) == 3 and a[2] in ("aspecto", "luz", "sombra"):
        correr(*a)
    else:
        sys.exit(__doc__)
