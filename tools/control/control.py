"""Control remoto del mod: prueba en el juego abierto (Editar, partido o repeticion) y trae la foto real.

El juego tiene que estar abierto con el mod; habla con el panel del mod (src/panel.cpp) en 127.0.0.1:21021, solo esta PC.
Todo lo que cambia vuelve a su valor al terminar (y a los 30 s si este programa se corta). No guarda nada en el ini.

  python control.py estado                 que ve el mod ahora (escena, cuadros, VRAM, errores)
  python control.py fotos lista.txt [dir]  una foto + un .txt de datos por linea de la lista, y hoja.jpg con todas
  python control.py shaders                recargar los shaders sin cerrar el juego
  python control.py movimiento [jugador] [solo] [partes]   corre la prueba en movimiento y espera: el juego cambia solo de jugador, camara y sol
                                           jugador = parte del nombre o id de la cara; partes: 1 recorrido + 2 por tema + 4 comparar

lista.txt, una prueba por linea (lo que falte queda como esta):
  nombre | cara giro altura media_altura_m subir_m | y297=3, x381=0
  'baja giro distancia' y 'alta giro lente' = la CAMARA REAL de la repeticion (Baja = cuerpo, 3 a 7.5 m; Alta = rostro, 40 a 600 mm) con el jugador que
  tiene elegido Agustin, o el de --jugador. giro 0 = de frente. Al terminar vuelve a la suya. Es la forma preferida; 'cara' y 'cuerpo' usan la libre.
  'cuerpo 45 12 0.35 -0.7' = igual pero apuntando al medio del cuerpo (0.9 m) y con el giro medido en la cancha: para pies y manos.
  'cara 0 0 0.16 0' = de frente; giro y altura en grados; media altura = metros visibles del centro al borde.
  'bypass=1' = la imagen original del juego. 'fotos lista.txt carpeta --jugador <nombre o id>' fija la cara de ese jugador.
  La linea 'siempre | ... | ...' se aplica a todas. 'cuadros | 40' = cuadros de espera antes de cada foto.
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = os.environ.get("PES_PANEL", "http://127.0.0.1:21021")


def pedir(ruta, cuerpo=None, **q):
    url = BASE + ruta + ("?" + urllib.parse.urlencode(q) if q else "")
    with urllib.request.urlopen(urllib.request.Request(url, data=cuerpo), timeout=8) as r:
        return r.read()


def mandar(ruta, texto="", **q):
    return pedir(ruta, texto.encode(), **q)


def datos():
    d = {"error_shader": []}
    for l in pedir("/api/datos").decode("cp1252", "replace").splitlines():
        k, _, v = l.partition("=")
        if k == "error_shader":
            d[k].append(v)
        else:
            d[k] = v
    return d


def esperar(n):
    """Deja pasar n cuadros del juego."""
    fin, tope = int(datos()["cuadro"]) + n, time.time() + 25
    while int(datos()["cuadro"]) < fin:
        if time.time() > tope:
            raise RuntimeError("el juego casi no avanza: ventana minimizada?")
        time.sleep(0.05)


def filas(txt):
    return [("xyzw".index(c), int(i), float(v)) for c, i, v in re.findall(r"([xyzw])(\d+)\s*=\s*(-?[\d.]+)", txt)]


def poner(fs):
    if fs:
        mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in fs))


def leer_lista(ruta):
    siempre, cuadros, pruebas = ("", ""), 40, []
    for l in open(ruta, encoding="utf-8-sig"):
        l = l.strip()
        if not l or l[0] in "#;":
            continue
        p = [x.strip() for x in l.split("|")] + ["", ""]
        if p[0] == "cuadros":
            cuadros = int(p[1])
        elif p[0] == "siempre":
            siempre = (p[1], p[2])
        else:
            pruebas.append((re.sub(r"[^A-Za-z0-9_-]", "_", p[0]), p[1] or siempre[0], filas(siempre[1]) + filas(p[2]), "bypass=1" in p[2]))
    return cuadros, pruebas


_nfoto = 0


def foto(nombre):
    # nombre unico siempre (27/12): si se repetia, el panel devolvia la foto VIEJA antes de escribir la nueva y arruino varias medidas
    global _nfoto
    _nfoto += 1
    nombre = "%s_%s_%d" % (nombre, time.strftime("%H%M%S"), _nfoto)
    mandar("/api/shot", name=nombre)
    for _ in range(100):
        time.sleep(0.08)
        try:
            j = pedir("/capturas/" + nombre + ".jpg")
            if j[-2:] == b"\xff\xd9":
                return j
        except OSError:
            pass
    raise RuntimeError("la foto %s no llego" % nombre)


def resumen(a, b):
    """Contadores por cuadro entre dos lecturas."""
    n, t = max(1, int(b["cuadro"]) - int(a["cuadro"])), max(1e-3, float(b["hora"]) - float(a["hora"]))
    o = ["escena: " + b["escena"], "cuadros por segundo: %.1f" % (n / t), "VRAM: %s de %s MB" % (b["vram_mb"], b["vram_tope_mb"]),
         "sigue la cara: " + ("si" if b["sigue_cara"] == "1" else "NO (la foto no esta encuadrada)"),
         "shaders activos %s, fallidos %s" % (b["shaders_activos"], b["shaders_fallidos"]), "", "por cuadro:"]
    o += ["  %-22s %.2f" % (k[2:], (int(b[k]) - int(a[k])) / n) for k in b if k.startswith("n_")]
    g = int(b["gpu_cuadros"]) - int(a["gpu_cuadros"])
    if g > 0:
        o += ["", "placa: %.2f ms por cuadro" % ((float(b["gpu_total_ms"]) - float(a["gpu_total_ms"])) / g)]
        for k in b:
            if k.startswith("gpu_zona[") and float(b[k]) - float(a[k]) > 0.01 * n:
                o.append("  %-26s %.2f ms" % (k[9:-1], (float(b[k]) - float(a[k])) / n))
    return o + ["ERROR DE SHADER: " + e for e in b["error_shader"]]


def medir(jpg):
    """Color medio en 8 x 8 zonas del cuadro (R G B), para comparar sin mirar la foto."""
    try:
        from PIL import Image
    except ImportError:
        return None, ["(sin Pillow: no hay medidas ni hoja)"]
    im = Image.open(io.BytesIO(jpg)).convert("RGB")
    ch = im.resize((8, 8), Image.BOX)
    return im, ["", "color medio por zona (8 x 8, R G B):"] + ["  " + "  ".join("%3d %3d %3d" % ch.getpixel((x, y)) for x in range(8)) for y in range(8)]


def repcam(**q):
    r = json.loads(mandar("/api/repcam", **q) if q else pedir("/api/repcam").decode("utf-8", "replace"))
    if not r.get("ok"):
        raise RuntimeError("camara de la repeticion: " + r.get("error", "?"))
    return r


def camara_real(cam, jugador):
    """Pone la Baja o la Alta real sobre el jugador y la deja de frente + giro. Devuelve a quien quedo mirando."""
    p = cam.split()
    modo = {"baja": 0, "alta": 1}[p[0]]
    giro = float(p[1]) if len(p) > 1 else 0.0
    zoom = float(p[2]) if len(p) > 2 else (4.0 if modo == 0 else 130.0)
    q = {"jugador": jugador} if jugador else {}
    r = repcam()
    if not jugador and r["objetivo"] == 0:
        raise RuntimeError("la camara esta en la pelota: elegir un jugador o pasar --jugador")
    pedido = repcam(modo=modo, **q)["objetivo"]
    esperar(8)                                           # el juego arma la camara nueva en 1 o 2 cuadros
    r = repcam()
    if r["modo"] != modo or r["objetivo"] != pedido or not r["angulo_ok"]:
        raise RuntimeError("la camara no quedo como se pidio: %s" % r)
    repcam(sumar=(r["frente"] if r["frente_ok"] else 0.0) + giro, zoom=zoom)
    esperar(4)
    f = repcam()
    if f["objetivo"] != pedido:
        raise RuntimeError("la camara cambio de jugador: %s" % f)
    return "%s, %s, giro %.0f, zoom %.1f, %s" % (p[0], f["jugador"] or "jugador %d" % pedido, f["giro"], f["zoom"], "de frente" if r["frente_ok"] else "SIN dato de hacia donde mira")


def fotos(lista, salida, jugador=""):
    cuadros, pruebas = leer_lista(lista)
    os.makedirs(salida, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    marca, chicas, quien = time.strftime("%H%M%S"), [], ""
    suya = repcam() if any(p[1].startswith(("baja", "alta")) for p in pruebas) else None
    try:
        for i, (nombre, cam, fs, orig) in enumerate(pruebas):
            mandar("/api/prueba", on=1)
            fs = [(0, 375, 1.0)] + fs                        # medidor de la placa
            if cam.startswith(("cara", "cuerpo")):
                v = [float(x) for x in cam.split()[1:]] + [0, 0, 0.16, 0][len(cam.split()) - 1:]
                fs += [(0, 344, 1.0), (0, 346, 3.0 if cam.startswith("cuerpo") else 1.0)]   # camara libre pegada a la cara o al medio del cuerpo
            poner(fs)
            if cam.startswith(("cara", "cuerpo")):           # despues de prenderla: al empezar a seguir la cara el angulo arranca de frente
                esperar(6)
                q = {"jugador": jugador} if jugador else {}
                e = json.loads(mandar("/api/cara", yaw=v[0], pitch=v[1], half=v[2], lift=v[3], **q))
                if not e.get("ok"):
                    sys.exit(e.get("error"))
            if cam.startswith(("baja", "alta")):
                quien = camara_real(cam, jugador)
            if orig:
                mandar("/api/bypass", on=1)
            esperar(cuadros)
            a = datos()
            esperar(20)
            b = datos()
            jpg = foto("%s_%02d_%s" % (marca, i + 1, nombre))
            if orig:
                mandar("/api/bypass", on=0)
            mandar("/api/prueba", on=0)                      # cada prueba parte de los valores de siempre
            im, med = medir(jpg)
            ruta = os.path.join(salida, "%02d_%s" % (i + 1, nombre))
            open(ruta + ".jpg", "wb").write(jpg)
            txt = ["prueba: " + nombre, "camara: " + (cam or "la del juego") + (" (%s)" % quien if quien else ""), "filas: " + ", ".join("%s%d=%g" % ("xyzw"[c], n, x) for c, n, x in fs), ""]
            open(ruta + ".txt", "w", encoding="utf-8").write("\n".join(txt + resumen(a, b) + med))
            if im:
                chicas.append((nombre, im.resize((480, 480 * im.height // im.width))))
            print("%d/%d %s" % (i + 1, len(pruebas), nombre))
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/prueba", on=0)
        if suya:                                         # la camara, el jugador, el giro y la distancia que tenia el
            repcam(modo=suya["modo"], objetivo=suya["objetivo"])
            esperar(8)
            if suya["angulo_ok"]:
                repcam(giro=suya["giro"], zoom=suya["zoom"])
    if chicas:
        from PIL import Image, ImageDraw
        w, h, col = 480, chicas[0][1].height + 18, 4
        hoja = Image.new("RGB", (w * col, h * -(-len(chicas) // col)))
        d = ImageDraw.Draw(hoja)
        for k, (n, im) in enumerate(chicas):
            hoja.paste(im, (k % col * w, k // col * h + 18))
            d.text((k % col * w + 4, k // col * h + 3), n, fill="white")
        hoja.save(os.path.join(salida, "hoja.jpg"), quality=90)


def movimiento(jugador="", solo=False, partes=7):
    mandar("/api/movimiento", jugador=jugador, solo=int(solo), partes=partes)
    antes, corrio, tope = "", False, time.time() + 20
    while True:
        time.sleep(1)
        e = json.loads(pedir("/api/movimiento").decode("utf-8", "replace"))["estado"]
        if e != antes:
            print(e, flush=True)
            antes = e
        if e.startswith("corriendo"):
            corrio = True
        elif corrio:
            return
        elif time.time() > tope:
            sys.exit("la prueba no arranco (hace falta un partido o una repeticion en pausa, sin otra prueba corriendo)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["estado"]:
        x = datos()
        time.sleep(1)
        print("\n".join(resumen(x, datos())))
    elif a[:1] == ["shaders"]:
        mandar("/api/shaders")
        esperar(5)
        x = datos()
        print("activos %s, fallidos %s" % (x["shaders_activos"], x["shaders_fallidos"]), *x["error_shader"], sep="\n")
    elif a[:1] == ["movimiento"]:
        n = [x for x in a[1:] if x.isdigit()]
        t = [x for x in a[1:] if not x.isdigit() and x != "solo"]
        movimiento(" ".join(t), "solo" in a[1:], int(n[0]) if n else 7)
    elif a[:1] == ["fotos"] and len(a) > 1:
        jug = a[a.index("--jugador") + 1] if "--jugador" in a else ""
        fotos(a[1], a[2] if len(a) > 2 and a[2] != "--jugador" else time.strftime("fotos_%Y%m%d_%H%M%S"), jug)
    else:
        print(__doc__)
