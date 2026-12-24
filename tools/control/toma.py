"""Pruebas del mod desde tomas elegidas por el guion: pone la camara libre, saca una foto por prueba y deja todo como estaba.

  python toma.py <lista.txt> <carpeta> [--solo-camara]

La lista es la de control.py ("cuadros", "siempre" y "nombre | | x1=2, ...") mas lineas "toma":
  toma | nombre | x y z | hacia x y z | campo de vision vertical en radianes
Cada toma vale para las pruebas que siguen. Repeticion en pausa y menu del mod cerrado.
--solo-camara: una foto por toma, sin las demas pruebas, para ver el encuadre."""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir, resumen  # noqa: E402

FOV = (3, 345)   # campo de vision que aplica la camara libre
ZOOM_MIN, ZOOM_MAX = 0.05, 3.0
TOCADAS = set()  # (componente, fila) que se escribieron, para comprobar al final que volvieron


def poner(fs):
    TOCADAS.update((c, i) for c, i, _ in fs)
    mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in fs))


def vivos():
    return json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]


def camara():
    return json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]


def leer(ruta):
    cuadros, siempre, tomas = 30, [], []
    for l in open(ruta, encoding="utf-8"):
        l = l.strip()
        if not l or l[0] in "#;":
            continue
        p = [x.strip() for x in l.split("|")] + [""] * 4
        if p[0] == "cuadros":
            cuadros = int(p[1])
        elif p[0] == "siempre":
            siempre = filas(p[2])
        elif p[0] == "toma":
            pos, hacia = [float(v) for v in p[2].split()], [float(v) for v in p[3].split()]
            tomas.append({"nombre": p[1], "pos": pos, "hacia": hacia, "fov": float(p[4]), "pruebas": []})
        else:
            if not tomas:
                sys.exit("Falta una linea 'toma' antes de la prueba " + p[0])
            tomas[-1]["pruebas"].append((p[0], filas(p[2])))
    return cuadros, siempre, tomas


def prender(zoom, modo):
    """El zoom solo se toma al prender la camara libre: se apaga, se escribe y se prende."""
    poner([(0, 344, 0.0)])
    esperar(3)
    poner([(2, 344, zoom), (0, 346, 0.0)])
    poner([(0, 344, modo)])
    esperar(4)


def encuadrar(t):
    d = [b - a for a, b in zip(t["pos"], t["hacia"])]
    yaw, pitch = math.degrees(math.atan2(d[0], d[2])), math.degrees(math.asin(d[1] / math.sqrt(sum(v * v for v in d))))
    prender(1.0, 2.0)
    base = float(vivos()[FOV[1]][FOV[0]] or 0)
    if not 0.01 < base < 3.0:
        sys.exit("la camara libre no se prendio (campo de vision %s)" % base)
    prender(min(max(t["fov"] / base, ZOOM_MIN), ZOOM_MAX), 2.0)
    mandar("/api/cam", x=t["pos"][0], y=t["pos"][1], z=t["pos"][2], yaw=yaw, pitch=pitch)
    esperar(20)
    c, fov = camara(), float(vivos()[FOV[1]][FOV[0]])
    print("toma %s: camara %s, giro %.1f, subida %.1f, campo de vision %.4f (pedido %.4f)" % (t["nombre"], c["pos"], c["yaw"], c["pitch"], fov, t["fov"]), flush=True)
    if max(abs(a - b) for a, b in zip(c["pos"], t["pos"])) > 0.05:
        sys.exit("la camara no quedo donde se pidio")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    (cuadros, siempre, tomas), salida = leer(sys.argv[1]), sys.argv[2]
    os.makedirs(salida, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    antes, pose, marca, n = vivos(), camara(), time.strftime("%H%M%S"), 0
    print("antes: camara libre %s, zoom %s, mira %s, pose %s" % (antes[344][0], antes[344][2], antes[346][0], pose), flush=True)
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    try:
        for t in tomas:
            encuadrar(t)
            for nombre, fs in t["pruebas"][:1] if "--solo-camara" in sys.argv else t["pruebas"]:
                fs = [(0, 375, 1.0)] + siempre + fs          # x375: medidor de la placa
                poner(fs)
                esperar(cuadros)
                a = datos()
                esperar(20)
                b, n = datos(), n + 1
                ruta = os.path.join(salida, "%02d_%s_%s" % (n, t["nombre"], nombre))
                with open(ruta + ".jpg", "wb") as f:
                    f.write(foto("%s_%02d_%s" % (marca, n, nombre)))
                with open(ruta + ".txt", "w", encoding="utf-8") as f:
                    f.write("\n".join(["prueba: " + nombre, "toma: " + t["nombre"], "filas: " + ", ".join("%s%d=%g" % ("xyzw"[c], i, v) for c, i, v in fs), ""] + resumen(a, b)))
                poner([(c, i, float(antes[i][c] or 0)) for c, i, _ in fs])
                print("%d %s" % (n, nombre), flush=True)
                if b["error_shader"]:
                    print("ERROR DE SHADER", b["error_shader"][:3], flush=True)
    finally:
        prender(float(antes[344][2] or 1), float(antes[344][0] or 0))
        mandar("/api/prueba", on=0)                          # devuelve todos los valores
        if pose["on"] and float(antes[346][0] or 0) < 0.5:
            mandar("/api/cam", x=pose["pos"][0], y=pose["pos"][1], z=pose["pos"][2], yaw=pose["yaw"], pitch=pose["pitch"])
        esperar(6)
        ahora = vivos()
        mal = ["%s%d: %s, era %s" % ("xyzw"[c], i, ahora[i][c], antes[i][c]) for i in range(len(antes)) for c in range(4)
               if i not in (344, 345, 346) and abs(float(ahora[i][c] or 0) - float(antes[i][c] or 0)) > 1e-4 and (c, i) in TOCADAS]
        print("valores devueltos: " + ("todos" if not mal else "; ".join(mal)), flush=True)
        print("camara al final: %s, modo %s" % (camara(), ahora[344][0]), flush=True)


if __name__ == "__main__":
    main()
