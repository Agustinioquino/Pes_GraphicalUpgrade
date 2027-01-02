"""Cuanto cuesta cada cosa prendida del mod, en milisegundos por cuadro (24/12, para encontrar el tramo de 30 ms de la placa).
Apaga de a una cada opcion del menu Insert que este prendida, mide y la vuelve a prender. No saca fotos ni guarda nada en el ini.

  python costo.py <carpeta> [--cara <nombre o id>] [--jugar] [--sin-original] [--presets <carpeta de presets>]

--sin-original: no pasa por la vista original (30/12: no alternar con la placa al tope). --presets: en vez de opcion por opcion mide
cada calidad_*.ini de esa carpeta (con los valores de hoy en todo lo demas). Si "placa" es casi igual a "cuadro", limita la placa; si es mucho menor, el procesador.

--jugar: no espera la repeticion en pausa. Hace falta: juego en primer plano, menu del mod cerrado, escena quieta (repeticion en pausa).
Sale costo.csv (ordenado por lo que ahorra) y costo.txt. La base se repite cada 6 opciones: lo que cambie menos que el ruido de la base no cuenta."""
import csv
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, mandar, pedir, poner  # noqa: E402

NO = re.compile(r"tecla|panel|captura|foto|idioma|camara libre|diagn|prueba|cloth|ropa del editar", re.I)
ULTIMO = re.compile(r"pasto|grass|c[eé]sped|pelo|hebra", re.I)          # al volver a prenderse rehacen datos: van al final


def medir(n=45):
    a = datos()
    esperar(n)
    b = datos()
    k = max(1, int(b["cuadro"]) - int(a["cuadro"]))
    g = max(1, int(b["gpu_cuadros"]) - int(a["gpu_cuadros"]))
    zonas = {q[9:-1]: (float(b[q]) - float(a.get(q, 0))) / k for q in b if q.startswith("gpu_zona[")}
    return 1000 * (float(b["hora"]) - float(a["hora"])) / k, (float(b["gpu_total_ms"]) - float(a["gpu_total_ms"])) / g, zonas


def opciones():
    """Las opciones del menu Insert que estan prendidas: [(va al final, titulo, fila, componente)]."""
    menu = json.loads(pedir("/api/menu").decode("utf-8", "replace"))["groups"]
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    ops, ya = [], set()
    for g in menu:
        i, c = g["t"]
        if i < 0 or (i, c) in ya or i in (375, 344, 346, 595, 879) or float(live[i][c] or 0) <= 0.5 or NO.search(g["title"]):
            continue
        ya.add((i, c))
        ops.append((bool(ULTIMO.search(g["title"])), g["title"], i, c))
    ops.sort(key=lambda o: o[0])
    return ops


def main():
    a = sys.argv[1:]
    sal = a[0]
    jug = a[a.index("--cara") + 1] if "--cara" in a else ""
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de medir.")
    ops = opciones()
    if "--presets" in a:
        ops, d = [], a[a.index("--presets") + 1]
        for f in sorted(x for x in os.listdir(d) if x.startswith("calidad_") and x.endswith(".ini")):
            t = open(os.path.join(d, f), encoding="latin-1").read().split("[Constants]")[1]
            ops.append((f[:-4], [("xyzw".index(c), int(i), float(v)) for c, i, v in re.findall(r"^([xyzw])(\d+)\s*=\s*([-\d.]+)", t, re.M)]))
    else:
        ops = [("rayos y Lumen juntos", [(0, 800, 0.0), (0, 808, 0.0)])] + [(t, [(c, i, 0.0)]) for _, t, i, c in ops]
    print(len(ops), "mediciones")

    def una(fs, orig=False):
        mandar("/api/prueba", on=1)
        poner([(0, 375, 1.0)] + ([(0, 344, 1.0), (0, 346, 1.0)] if jug else []) + fs)
        if jug:
            esperar(4)
            mandar("/api/cara", yaw=25, pitch=5, half=0.35, lift=-0.1, jugador=jug)
        if orig:
            mandar("/api/bypass", on=1)
        esperar(25)
        m = medir()
        if orig:
            mandar("/api/bypass", on=0)
        return m

    filas, base = [], []
    try:
        base.append(una([]))
        o = una([], True) if "--sin-original" not in a else (float("nan"), float("nan"), {})
        for n, (t, fs) in enumerate(ops):
            if n % 6 == 0 and n:
                mandar("/api/prueba", on=0)
                base.append(una([]))
            mandar("/api/prueba", on=0)
            m = una(fs)
            filas.append([t, " ".join("%s%d" % ("xyzw"[c], i) for c, i, _ in fs), m, base[-1]])
            print("%3d/%d %-50s cuadro %6.2f (%+6.2f)  placa %6.2f (%+6.2f)" % (n + 1, len(ops), t[:50], m[0], m[0] - base[-1][0], m[1], m[1] - base[-1][1]), flush=True)
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/prueba", on=0)
    base.append(una([]))
    mandar("/api/prueba", on=0)
    ru = [max(b[k] for b in base) - min(b[k] for b in base) for k in (0, 1)]
    filas.sort(key=lambda f: f[2][0] - f[3][0])
    with open(os.path.join(sal, "costo.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["opcion apagada", "fila", "ms por cuadro", "cambio", "ms placa", "cambio placa"])
        for t, i, m, b in filas:
            w.writerow([t, i] + ["%.2f" % x for x in (m[0], m[0] - b[0], m[1], m[1] - b[1])])
    txt = ["con el mod: %s" % "  ".join("%.1f ms (placa %.1f)" % b[:2] for b in base), "original del juego (bypass): %.1f ms (placa %.1f)" % o[:2],
           "ruido de la base: %.2f ms por cuadro, %.2f ms de placa" % tuple(ru), "", "por efecto, con el mod (ms por cuadro):"]
    txt += ["  %-28s %.2f" % (k, v) for k, v in sorted(base[0][2].items(), key=lambda q: -q[1]) if v > 0.02]
    txt += ["", "lo que mas ahorra al apagarlo:"] + ["  %+7.2f ms  placa %+7.2f  %-6s %s" % (m[0] - b[0], m[1] - b[1], i, t) for t, i, m, b in filas[:25]]
    open(os.path.join(sal, "costo.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print("\n".join(txt))


if __name__ == "__main__":
    main() if len(sys.argv) > 1 else print(__doc__)
