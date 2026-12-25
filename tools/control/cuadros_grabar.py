#!/usr/bin/env python3
"""Sesion de grabacion para el entorno de pruebas (tools/pruebas/cuadro). Corre en la PC, con el juego abierto.

Partido DE DIA CON SOL, repeticion en PAUSA con un jugador en cuadro, menu del mod cerrado:

    python cuadros_grabar.py <carpeta de salida> [--jugador Messi] [--lista cuadros_dia.txt]

Por cada toma de la lista pone la camara, saca una foto comun (para saber que se grabo) y le pide al mod el dibujo de cada shader
(POST /api/cuadro). Los .pesdraw quedan en PES21FX\\capturas\\cuadros y se copian a la carpeta de salida. No guarda nada en el ini.
Despues: python tools/pruebas/cuadro/empaquetar.py achicar <carpeta de salida>   (para pasarlos a la nube)

Lista: nombre | camara | shader[:indices minimos[:saltar]] [, otro ...] | filas opcionales (x901=1)
"""
import json
import os
import shutil
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import control as c

POR_DEFECTO = """
# la composicion (619b) trae la luz, las sombras y la piel ya compuestas; 5ce3 es el material de la cara (con min para saltear ojos y dientes)
cara_frente    | cara 0 0 0.16 0     | 619b86cb5691cdce, 5ce3ed8702271bc1:3000
cara_perfil_a  | cara 90 0 0.16 0    | 619b86cb5691cdce
cara_perfil_b  | cara 270 0 0.16 0   | 619b86cb5691cdce
cara_nuca      | cara 180 0 0.16 0   | 619b86cb5691cdce
cuerpo         | cara 30 5 1.0 -0.7  | 619b86cb5691cdce
camara_juego   |                     | 619b86cb5691cdce
"""


def grabar(shader, nombre, nota):
    h, _, r = shader.partition(":")
    mn, _, sa = r.partition(":")
    q = {"ps": h, "nombre": nombre, "nota": nota}
    if mn:
        q["min"] = mn
    if sa:
        q["saltar"] = sa
    url = c.BASE + "/api/cuadro?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=b""), timeout=30) as resp:
            t = resp.read().decode("cp1252", "replace")
    except OSError as e:
        return "error: %s" % e
    for _ in range(100):                                   # un dibujo de pantalla completa tarda en escribirse
        if not t.startswith("esperando"):
            break
        time.sleep(0.2)
        t = c.pedir("/api/cuadro").decode("cp1252", "replace")
    return t


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    salida = a[0]
    jugador = a[a.index("--jugador") + 1] if "--jugador" in a else ""
    texto = open(a[a.index("--lista") + 1], encoding="utf-8").read() if "--lista" in a else POR_DEFECTO
    tomas = []
    for l in texto.splitlines():
        l = l.strip()
        if l and l[0] not in "#;":
            p = [x.strip() for x in l.split("|")] + ["", "", ""]
            tomas.append((p[0], p[1], [s.strip() for s in p[2].split(",") if s.strip()], c.filas(p[3])))
    os.makedirs(salida, exist_ok=True)
    d = c.datos()
    if d.get("menu") == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de grabar.")
    marca, informe = time.strftime("%Y%m%d_%H%M%S"), []
    try:
        for nombre, cam, shaders, fs in tomas:
            c.mandar("/api/prueba", on=1)
            if cam.startswith("cara"):
                v = [float(x) for x in cam.split()[1:]] + [0, 0, 0.16, 0][len(cam.split()) - 1:]
                fs = fs + [(0, 344, 1.0), (0, 346, 1.0)]
            c.poner(fs)
            if cam.startswith("cara"):
                c.esperar(6)
                e = json.loads(c.mandar("/api/cara", yaw=v[0], pitch=v[1], half=v[2], lift=v[3], **({"jugador": jugador} if jugador else {})))
                if not e.get("ok"):
                    sys.exit(e.get("error"))
            c.esperar(60)
            open(os.path.join(salida, nombre + ".jpg"), "wb").write(c.foto("%s_%s" % (marca, nombre)))
            for s in shaders:
                n = "%s_%s_%s" % (marca, nombre, s.split(":")[0][:4])
                t = grabar(s, n, "%s %s %s" % (nombre, jugador, cam))
                informe.append("%s | %s | %s" % (nombre, s, t))
                print(informe[-1])
                c.mandar("/api/prueba", on=1)               # la prueba sigue viva (30 s sin pedidos la corta)
            c.mandar("/api/prueba", on=0)
    finally:
        c.mandar("/api/prueba", on=0)
    origen = None
    for l in informe:                                       # "listo: <ruta> (x MB)"
        if "listo: " in l:
            ruta = l.split("listo: ", 1)[1].rsplit(" (", 1)[0]
            origen = os.path.dirname(ruta)
            if os.path.exists(ruta):
                shutil.copy2(ruta, salida)
    open(os.path.join(salida, "informe.txt"), "w", encoding="utf-8").write("\n".join(informe) + "\n")
    print("copiados a %s (origen %s)" % (salida, origen))


if __name__ == "__main__":
    main()
