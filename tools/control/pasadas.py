"""Las pasadas del propio motor (DLL con /api/pasadas, 31/12): lista, cuanto cuesta cada una, y cuanto se ahorra apagando las que el juego sabe apagar.

  python pasadas.py <carpeta>                 lista + medida de 60 cuadros (no cambia nada en el juego)
  python pasadas.py <carpeta> --apagar        ademas apaga de a una las permitidas, mide y las devuelve (dentro de una prueba, sin guardar nada)

Sale pasadas_lista.tsv, pasadas_medida.tsv y pasadas_apagar.tsv. "propio" = sin las pasadas hijas. Jugando o en pausa, juego adelante."""
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import BASE, mandar, pedir  # noqa: E402

PERMITIDAS = ["AMBIENTOBSCURANCE_SSAO", "GLOBAL_VOLUMETRIC_FOG", "SUBSURFACE_SCATTER", "HAIR_RECONSTRUCTION_MODEL", "DEPTH_OF_FIELD", "MOTION_BLUR",
              "LOCALREFLECTION_TRACE", "LOCALREFLECTION_RESOLVE"]


def texto(r):
    return r.decode("cp1252", "replace") if isinstance(r, (bytes, bytearray)) else str(r)


def medir(n=60):
    with urllib.request.urlopen(BASE + "/api/pasadas?medir=%d" % n, timeout=60) as r:   # a pocos cuadros por segundo tarda mas de los 8 s de pedir()
        return texto(r.read())


def guardar(carpeta, nombre, t):
    with open(os.path.join(carpeta, nombre), "w", encoding="utf-8") as f:
        f.write(t)


def main():
    carpeta = sys.argv[1]
    os.makedirs(carpeta, exist_ok=True)
    lista = texto(pedir("/api/pasadas"))
    guardar(carpeta, "pasadas_lista.tsv", lista)
    base = medir()
    guardar(carpeta, "pasadas_medida.tsv", base)
    print(base)
    if "--apagar" not in sys.argv:
        return
    prendidas = {x.split("\t")[0] for x in lista.splitlines()[1:] if x.split("\t")[4:5] == ["1"]}
    sal = ["pasada\t" + base.splitlines()[0]]
    mandar("/api/prueba", on=1)
    try:
        for p in PERMITIDAS:
            if p not in prendidas:
                sal.append(p + "\tya estaba apagada")
                continue
            print(p, texto(mandar("/api/pasadas", off=p)))
            time.sleep(1.5)
            sal.append(p + "\t" + medir().splitlines()[0])
            mandar("/api/pasadas", off="")
            time.sleep(1.0)
        sal.append("base otra vez\t" + medir().splitlines()[0])
    finally:
        mandar("/api/pasadas", off="")
        mandar("/api/prueba", on=0)
    guardar(carpeta, "pasadas_apagar.tsv", "\n".join(sal))
    print("\n".join(sal))


if __name__ == "__main__":
    main()
