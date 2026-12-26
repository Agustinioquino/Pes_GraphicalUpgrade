"""Pruebas del mod mientras Agustin mueve la camara: cada vez que la deja quieta corre una serie de fotos y devuelve los valores.

  python acompanar.py <lista.txt> <carpeta> [--minutos 9] [--serie nombre]

La lista es la de control.py ("nombre | | x1=2, ...") mas lineas "serie | nombre": las series se turnan, una por camara quieta.
Dentro de una serie, "bypass=1" es la imagen original del juego y "espera=60" suma cuadros antes de la foto.
Con la camara en movimiento saca una foto cada 0.7 s sin cambiar nada (carpeta mov). Pitido agudo: camara quieta, no mover.
Dos graves: listo, mover. Si la camara se mueve antes, la serie se corta y todo vuelve a su valor. Menu del mod cerrado."""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir, resumen  # noqa: E402

QUIETA_S = 1.5
CAMBIO = 0.012      # dos fotos de la misma camara pesan casi lo mismo; el zoom de la repeticion solo se nota aca


def pitar(*tonos):
    try:
        import winsound
        for f in tonos:
            winsound.Beep(f, 160)
    except (ImportError, RuntimeError):
        print("\a", end="", flush=True)


def camara():
    c = json.loads(pedir("/api/cam").decode("utf-8", "replace"))
    j, l = c["game"], c["free"]
    return (l["pos"] + [l["yaw"], l["pitch"], l["fov"]]) if l["on"] else (j["pos"] + j["tgt"])


def movida(a, b):
    return len(a) != len(b) or max(abs(float(x or 0) - float(y or 0)) for x, y in zip(a, b)) > 0.004


def distinta(a, b):
    return abs(len(a) - len(b)) > CAMBIO * max(len(a), len(b))


def vivos():
    return json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]


def leer(ruta):
    cuadros, siempre, series = 15, [], []
    for l in open(ruta, encoding="utf-8"):
        l = l.strip()
        if not l or l[0] in "#;":
            continue
        p = [x.strip() for x in l.split("|")] + ["", ""]
        if p[0] == "cuadros":
            cuadros = int(p[1])
        elif p[0] == "siempre":
            siempre = filas(p[2])
        elif p[0] == "serie":
            series.append((p[1], []))
        elif not series:
            sys.exit("Falta una linea 'serie' antes de " + p[0])
        else:
            m = re.search(r"espera=(\d+)", p[2])            # cuadros de mas antes de la foto (el sol libre rehace sombras)
            series[-1][1].append((p[0], filas(p[2]), "bypass=1" in p[2], int(m.group(1)) if m else 0))
    return cuadros, siempre, series


def guardar(ruta, jpg, lineas):
    with open(ruta + ".jpg", "wb") as f:
        f.write(jpg)
    with open(ruta + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))


def correr(nombre, pruebas, siempre, cuadros, carpeta, marca, fin):
    """Una serie con la camara quieta. Devuelve False si la camara se movio."""
    os.makedirs(carpeta, exist_ok=True)
    pose, antes = camara(), vivos()
    for i, (prueba, fs, original, extra) in enumerate(pruebas):
        if time.time() > fin:
            return True
        fs = [(0, 375, 1.0)] + siempre + fs                  # x375: medidor de la placa
        mandar("/api/prueba", on=1)
        try:
            mandar("/api/set", "\n".join("%d %d %g" % (f, c, v) for c, f, v in fs))
            if original:
                mandar("/api/bypass", on=1)
            for _ in range(0, cuadros + extra, 30):          # de a tramos: esperar() corta a los 25 s
                esperar(min(30, cuadros + extra))
            a = datos()
            esperar(8)
            b, jpg = datos(), foto("%s_%02d_%s" % (marca, i, prueba))
        finally:
            if original:
                mandar("/api/bypass", on=0)
            mandar("/api/prueba", on=0)                      # devuelve todos los valores
        ahora = vivos()
        mal = ["%s%d" % ("xyzw"[c], f) for c, f, _ in fs if abs(float(ahora[f][c] or 0) - float(antes[f][c] or 0)) > 1e-4]
        if movida(pose, camara()):
            print("  la camara se movio en %s: serie cortada" % prueba, flush=True)
            return False
        guardar(os.path.join(carpeta, "%02d_%s" % (i, prueba)), jpg,
                ["prueba: " + prueba, "serie: " + nombre, "camara: " + json.dumps(pose), "filas: " + ", ".join("%s%d=%g" % ("xyzw"[c], f, v) for c, f, v in fs), ""] + resumen(a, b))
        print("  %d %s%s" % (i, prueba, " SIN DEVOLVER: " + " ".join(mal) if mal else ""), flush=True)
    return True


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    (cuadros, siempre, series), salida = leer(a[0]), a[1]
    if "--serie" in a:
        series = [s for s in series if s[0] == a[a.index("--serie") + 1]] or sys.exit("no esta esa serie")
    fin = time.time() + 60 * (float(a[a.index("--minutos") + 1]) if "--minutos" in a else 9)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    mov = os.path.join(salida, "mov")
    os.makedirs(mov, exist_ok=True)
    sesion, hecha, previa, quieta, n, tomas = time.strftime("%H%M%S"), None, None, 0.0, 0, 0
    pitar(900, 1200)
    while time.time() < fin:
        n += 1
        cam, jpg = camara(), foto("%s_mov_%04d" % (sesion, n))   # nombre unico: foto() devuelve la vieja si el nombre se repite
        ahora = time.time()
        if previa is None or movida(previa[0], cam) or distinta(previa[1], jpg):
            quieta = ahora
            guardar(os.path.join(mov, "%s_%04d" % (sesion, n)), jpg, ["hora: " + time.strftime("%H:%M:%S"), "camara: " + json.dumps(cam)])
        previa = (cam, jpg)
        nueva = hecha is None or movida(hecha[0], cam) or distinta(hecha[1], jpg)
        if nueva and ahora - quieta >= QUIETA_S:
            nombre, pruebas = series[tomas % len(series)]
            print("%s camara quieta: serie %s" % (time.strftime("%H:%M:%S"), nombre), flush=True)
            pitar(1600)
            if correr(nombre, pruebas, siempre, cuadros, os.path.join(salida, "%s_%02d_%s" % (sesion, tomas + 1, nombre)), "%s_t%02d" % (sesion, tomas + 1), fin):
                tomas, hecha = tomas + 1, (cam, jpg)
                pitar(500, 400)
            previa = None
        time.sleep(0.5)
    pitar(700, 500, 300)
    print("fin: %d series" % tomas, flush=True)


if __name__ == "__main__":
    main()
