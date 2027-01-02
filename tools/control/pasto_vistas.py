"""Cuanto cuesta el pasto en la vista que Agustin tenga puesta, en pausa o jugando. El mueve la camara; esto solo cambia opciones del pasto
de a una, mide la placa y lee del registro los ms del pasto. No guarda nada: los valores vuelven al terminar (o a los 30 s si se corta).

  python pasto_vistas.py <carpeta> <vista> [--jugando] [--vueltas N] [--seg S]

En pausa: 8 opciones (las importantes primero), un minuto y algo, una foto de cada una. --jugando: 6 opciones en dos vueltas (ida y vuelta), sin fotos, porque la
escena cambia sola; vale el promedio y se mira si las dos vueltas coinciden. Un pitido agudo al empezar, dos graves al terminar.
Con parcelas = 0 el pasto del mod no se esta dibujando y la medida no sirve."""
import csv
import json
import os
import re
import statistics as st
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import BASE, datos as datos_1, filas, foto, mandar, pedir  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

FAB = "x61=1, x887=1.5, w887=0, z887=0.35, z408=1, w410=1200, w325=1"
MED = "x61=2, x887=2.5, w887=4, z887=0.5, z408=1.4, w410=800, w325=1"
# con w58=0 el pasto del juego sigue saliendo con la malla densa del mod (DensePick, x123 o x139): SIMPLE la apaga y deja las tarjetas del juego
SIMPLE = "w58=0, x123=0, x139=0"
PAUSA = [("tus_valores", ""), ("sin_pasto_mod", "w58=0"), ("intermedio", MED), ("fabrica", FAB), ("tus_valores_2", ""), ("sin_pasto_simple", SIMPLE),
         ("hojas_tapadas", "x915=1"), ("tus_valores_3", "")]
JUEGO = [("tus_valores", ""), ("sin_pasto_mod", "w58=0"), ("intermedio", MED), ("fabrica", FAB), ("sin_pasto_simple", SIMPLE), ("hojas_tapadas", "x915=1")]
R_GPU = re.compile(r"pasto GPU \(3 s\): (\d+) emisiones.*?total ([\d.]+) ms")
R_PAR = re.compile(r"pasto v3: llamadas.*?\| parcelas (\d+)")


def datos(tope=20):
    """El panel contesta 500 mientras el juego no dibuja (Agustin cambio de ventana, o una pausa larga): se espera."""
    fin = time.time() + tope
    while True:
        try:
            return datos_1()
        except urllib.error.HTTPError as e:
            if e.code != 500 or time.time() > fin:
                raise
            time.sleep(0.4)


def esperar_juego(jug, tope=90):
    """Espera a que Agustin vuelva al juego: dibujando seguido 4 s, con el menu cerrado y en la escena pedida."""
    fin, bien, a = time.time() + tope, 0, datos(tope)
    while bien < 4:
        if time.time() > fin:
            sys.exit("El juego no quedo listo (escena %s, menu %s): no se midio nada." % (a["escena"], a["menu"]))
        time.sleep(1.0)
        b = datos(tope)
        ok = int(b["cuadro"]) - int(a["cuadro"]) >= 3 and b["menu"] == "0" and b["escena"] == ("partido" if jug else "repeticion")
        bien, a = (bien + 1 if ok else 0), b


def pitar(*t):
    try:
        import winsound
        for f in t:
            winsound.Beep(f, 180)
    except (ImportError, RuntimeError):
        pass


def registro(desde):
    with urllib.request.urlopen(BASE + "/api/log?from=%d" % desde, timeout=8) as r:
        return r.read().decode("cp1252", "replace"), int(r.headers.get("X-Log-Size", desde))


def bloque(seg):
    """Deja asentar 1.5 s y mide 'seg' segundos: ms por cuadro, ms de placa, ms del pasto y parcelas."""
    time.sleep(1.5)
    a = datos()
    _, desde = registro(1 << 60)
    t0 = time.time()
    while time.time() - t0 < seg:
        time.sleep(1.0)
        datos()                                             # cada pedido mantiene viva la prueba
    b = datos()
    txt, _ = registro(desde)
    n, g = max(1, int(b["cuadro"]) - int(a["cuadro"])), max(1, int(b["gpu_cuadros"]) - int(a["gpu_cuadros"]))
    # el registro resume los 3 s anteriores: el primer resumen puede traer cuadros de la opcion de antes, se descarta si hay otro
    pasto = [float(m.group(2)) for m in R_GPU.finditer(txt) if int(m.group(1)) > 0]
    pasto = pasto[1:] or pasto
    par = [int(m) for m in R_PAR.findall(txt)]
    return {"cuadro_ms": 1000 * (float(b["hora"]) - float(a["hora"])) / n, "placa_ms": (float(b["gpu_total_ms"]) - float(a["gpu_total_ms"])) / g,
            "pasto_ms": st.mean(pasto) if pasto else float("nan"), "parcelas": max(par) if par else -1, "vram_mb": float(b["vram_mb"]), "escena": b["escena"]}


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    jug = "--jugando" in a
    val = lambda k, d: float(a[a.index(k) + 1]) if k in a else d
    seg, vueltas = val("--seg", 6.5), int(val("--vueltas", 2 if jug else 1))
    sal = os.path.join(a[0], time.strftime("%H%M%S_") + re.sub(r"[^A-Za-z0-9_-]", "_", a[1]))
    ops = [(n, filas(f)) for n, f in (JUEGO if jug else PAUSA)]
    esperar_juego(jug)
    os.makedirs(sal)
    vivo = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    tocadas = sorted({(c, f) for _, fs in ops for c, f, _ in fs})
    suyas = {(c, f): float(vivo[f][c] or 0) for c, f in tocadas}
    fijas = [(0, 375, 1.0)] + ([] if jug else [(3, 129, 0.0)])   # medidor de la placa; en pausa la camara automatica quieta
    antes = {(c, f): float(vivo[f][c] or 0) for c, f, _ in fijas}
    res = []
    pitar(1600)
    try:
        for v in range(vueltas):
            for n, fs in (ops if v % 2 == 0 else ops[::-1]):
                mandar("/api/prueba", on=1)
                pon = dict(suyas)
                pon.update({(c, f): x for c, f, x in fs})
                mandar("/api/set", "\n".join("%d %d %g" % (f, c, x) for (c, f), x in list(pon.items()) + [((c, f), x) for c, f, x in fijas]))
                m = bloque(seg)
                res.append((n, v + 1, m))
                if not jug:
                    with open(os.path.join(sal, "%02d_%s.jpg" % (len(res) - 1, n)), "wb") as h:
                        h.write(foto("%s_%s" % (a[1], n)))
                print("  %-18s vuelta %d  cuadro %6.1f ms  placa %6.1f  pasto %6.1f  parcelas %d  %s" % (n, v + 1, m["cuadro_ms"], m["placa_ms"], m["pasto_ms"], m["parcelas"], m["escena"]), flush=True)
                if m["escena"] != ("partido" if jug else "repeticion"):
                    print("  cambio la escena: se corta aca", flush=True)
                    raise KeyboardInterrupt
    except (KeyboardInterrupt, OSError, RuntimeError) as e:
        print("  cortada: %r (la tabla queda con lo medido)" % e, flush=True)
    finally:
        mandar("/api/prueba", on=0)
        pitar(500, 400)
    if not res:
        sys.exit("No se midio nada.")
    ahora = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    mal = ["%s%d" % ("xyzw"[c], f) for (c, f), x in list(suyas.items()) + list(antes.items()) if abs(float(ahora[f][c] or 0) - x) > 1e-4]
    print("valores: " + ("SIN DEVOLVER " + " ".join(mal) if mal else "todos volvieron"))
    with open(os.path.join(sal, "tabla.csv"), "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["opcion", "vuelta"] + list(res[0][2]))
        for n, v, m in res:
            w.writerow([n, v] + [("%.2f" % x if isinstance(x, float) else x) for x in m.values()])
    print("guardado en " + sal)


if __name__ == "__main__":
    main()
