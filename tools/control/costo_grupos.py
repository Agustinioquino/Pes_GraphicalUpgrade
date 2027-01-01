"""Busca donde estan los ms que ninguna opcion suelta explica (31/12): apaga JUNTAS todas las opciones que lee cada familia de shaders
y, si el grupo ahorra de verdad, lo parte al medio hasta dar con la opcion. No pasa por la vista original, no recarga shaders, no guarda nada.

  python costo_grupos.py <carpeta> <carpeta de shaders> [--tope 60] [--solo composicion,sol]

Por que: de a una, casi todas dan menos que el ruido (3 a 5 ms) aunque sumen mucho. Cada grupo se mide dos veces, siempre entre dos bases.
Una opcion apagada no saca todo su codigo del shader: lo que no baja ni con todas apagadas es costo fijo. Hace falta lo mismo que en costo.py
(repeticion en pausa, menu cerrado). Frena solo si el cuadro pasa de 170 ms (menos de 6 FPS); la temperatura la mira quien lo corre."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, mandar, poner  # noqa: E402
from costo import medir, opciones  # noqa: E402

FAMILIAS = {
    "composicion": ["619b86cb5691cdce"],
    "sol": ["e9c13241d7bc9625", "b8a29991599380d3", "a748f426e9b978cc", "d51409f5f8d54cbd", "de643fcb8d6a6bea"],
    "piel": ["5ce3ed8702271bc1", "aa7d1833f6a11481"],
    "ropa": ["7e647d9c43b453f9", "c7ae89b63e889007", "a41e7343f874154f", "55297925e0c66085"],
    "post": ["5f32caac5c76ab76", "1a7534929602c747", "0f5c2b9995c3a601", "24943e559ce781b9"],
    "pasto": ["18afff0f79d9aaa5", "498b30bad256e8ed", "5e92f2343848915a", "c9564b9b155f0a49"],
}
YA = {(3, 95), (0, 132), (0, 800), (0, 808), (0, 309)}   # medidas aparte el 31/12: (componente, fila)
UTIL = 3.0                                              # ms: menos que esto no se distingue del ruido


def filas_de(shaders, carpeta):
    vistos, cola, filas = set(), [], set()
    for s in shaders:
        cola += [f for f in os.listdir(carpeta) if f.lower().startswith(s) and f.endswith("_replace.txt")]
    while cola:
        f = cola.pop()
        if f.lower() in vistos or not os.path.exists(os.path.join(carpeta, f)):
            continue
        vistos.add(f.lower())
        t = re.sub(r"//.*", "", open(os.path.join(carpeta, f), encoding="latin-1").read())
        filas |= {int(x) for x in re.findall(r"int2\(\s*(\d+)\s*,\s*0\s*\)", t)}
        cola += re.findall(r'#include\s+"([^"]+)"', t)
    return filas


def main():
    a = sys.argv[1:]
    sal, sh = a[0], a[1]
    tope = int(a[a.index("--tope") + 1]) if "--tope" in a else 60
    solo = a[a.index("--solo") + 1].split(",") if "--solo" in a else list(FAMILIAS)
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de medir.")
    ops = [(t, i, c) for _, t, i, c in opciones() if (c, i) not in YA]
    hechas, lineas, bases = [0], [], []

    def decir(s):
        lineas.append(s)
        print(s, flush=True)
        open(os.path.join(sal, "grupos.txt"), "w", encoding="utf-8").write("\n".join(lineas) + "\n")

    def una(g):
        mandar("/api/prueba", on=0)
        mandar("/api/prueba", on=1)
        poner([(0, 375, 1.0)] + [(c, i, 0.0) for _, i, c in g])
        esperar(25)
        m = medir()[0]
        hechas[0] += 1
        if m > 170:
            raise RuntimeError("menos de 6 FPS (%.0f ms): freno" % m)
        if not g:
            bases.append(m)
        return m

    def ahorro(g):
        b0 = una([])
        x = una(g)
        b1 = una([])
        y = una(g)
        b2 = una([])
        return (b0 + b1) / 2 - x, (b1 + b2) / 2 - y

    def partir(nombre, g, nivel):
        if hechas[0] + 5 > tope:
            decir("%s%s: sin medir (tope de %d mediciones)" % ("  " * nivel, nombre, tope))
            return
        r = ahorro(g)
        det = ", ".join("%s%d %s" % ("xyzw"[c], i, t[:40]) for t, i, c in g) if len(g) <= 6 else "%d opciones" % len(g)
        decir("%s%-14s ahorra %+6.2f / %+6.2f ms   %s" % ("  " * nivel, nombre, r[0], r[1], det))
        if len(g) > 1 and min(r) >= UTIL:
            m = len(g) // 2
            partir(nombre + ".1", g[:m], nivel + 1)
            partir(nombre + ".2", g[m:], nivel + 1)

    try:
        decir("todas las opciones de los shaders juntas, y despues por familia (positivo = ms por cuadro que ahorra apagarlas)")
        fam = {n: [o for o in ops if o[1] in filas_de(FAMILIAS[n], sh)] for n in solo}
        r = ahorro(sorted({o for g in fam.values() for o in g}, key=lambda o: o[1]))
        decir("TODAS          ahorra %+6.2f / %+6.2f ms   (lo que no baja aca es costo fijo de los shaders y del motor)" % r)
        for n, g in fam.items():
            if g:
                partir(n, g, 0)
    finally:
        mandar("/api/prueba", on=0)
        if bases:
            decir("base: %.1f a %.1f ms en %d veces; %d mediciones" % (min(bases), max(bases), len(bases), hechas[0]))


if __name__ == "__main__":
    main() if len(sys.argv) > 2 else print(__doc__)
