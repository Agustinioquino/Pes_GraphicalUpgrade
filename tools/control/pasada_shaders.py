"""Una pasada por CADA shader del mod: lo apaga, mide y lo vuelve a poner (27/12, Agustin: "hace una pasada por cada shadder, mira que cambia mas la
imagen, mas el rendimiento, quien tiene mas problemas con la camara, la distancia").

  python pasada_shaders.py <carpeta> --juego "D:\\...\\eFootball PES 2021" [--mover] [--solo 619b,18af] [--seguir]

Usa SIEMPRE la camara que este puesta; no toca la libre. Hace falta: repeticion en pausa, juego adelante y menu del mod cerrado.
Con la DLL que tiene /api/shader el cambio es al instante. Con una anterior esconde el archivo (<hash>-ps_replace.txt a .apagado) y el mod recarga solo;
lo escondido queda anotado en <carpeta>\\escondidos.json y vuelve al terminar. Si algo se corta: python pasada_shaders.py <carpeta> --juego ... --devolver
--mover (pide /api/repcam, DLL nueva): repite cada shader girando la camara real y a tres distancias.
--seguir: saltea los que ya estan en tabla.csv.

tabla.csv, una linea por shader:
  cambio        cuanto cambia la imagen sin el (0 a 255, medio) y pct_cambia los puntos que cambian mas de 10
  ruido         lo mismo entre dos fotos con todo puesto: menos que eso no cuenta
  ms / placa    lo que ahorra apagarlo (positivo = cuesta)
  titila        puntos que cambian entre 6 fotos seguidas CON el menos los que cambian SIN el (positivo = el shader hace titilar)
  arrastre      (--mover) recien girada la camara contra 60 cuadros despues, con menos sin: positivo = tarda en acomodarse
  dist_*        (--mover) su efecto de cerca, medio y lejos: un salto grande = aparece o se va con la distancia"""
import csv
import io
import json
import os
import re
import sys
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, foto, mandar, poner, repcam  # noqa: E402
from PIL import Image, ImageChops, ImageStat  # noqa: E402

BOCA = re.compile(r"boca|mouth|diente|lengua|encia|oral", re.I)
JUNTOS = [{"498b30bad256e8ed", "18afff0f79d9aaa5"}]          # el VS y el PS de las hojas comparten la salida: solos dan basura
CAMPOS = ["shader", "tipo", "titulo", "cambio", "pct_cambia", "ruido", "ms", "placa", "titila", "arrastre", "dist_cerca", "dist_medio", "dist_lejos", "nota"]


CAPT, NFOTO = "", [0]


def img(nombre):
    """Foto con nombre nuevo cada vez (repetir uno trae la foto vieja) y que no queda en el disco."""
    NFOTO[0] += 1
    n = "%s_%d_%d" % (nombre, os.getpid(), NFOTO[0])
    im = Image.open(io.BytesIO(foto(n))).convert("RGB")
    try:
        os.remove(os.path.join(CAPT, n + ".jpg"))
    except OSError:
        pass
    return im


def dif(a, b):
    d = ImageChops.difference(a, b)
    r, g, z = d.split()
    m = ImageChops.lighter(ImageChops.lighter(r, g), z)
    h = m.histogram()
    return sum(ImageStat.Stat(d).mean) / 3, 100.0 * sum(h[11:]) / max(1, sum(h))


def rafaga(nombre, n=6):
    """n fotos seguidas: la primera, y el % de puntos que cambian mas de 10 entre ellas."""
    a = lo = hi = img(nombre)
    for _ in range(n - 1):
        x = img(nombre + "_r")
        lo, hi = ImageChops.darker(lo, x), ImageChops.lighter(hi, x)
    return a, dif(lo, hi)[1]


def tiempo(n=30):
    a = datos()
    esperar(n)
    b = datos()
    k = max(1, int(b["cuadro"]) - int(a["cuadro"]))
    g = max(1, int(b["gpu_cuadros"]) - int(a["gpu_cuadros"]))
    return 1000 * (float(b["hora"]) - float(a["hora"])) / k, (float(b["gpu_total_ms"]) - float(a["gpu_total_ms"])) / g


class Llave:
    """Apaga y prende un grupo de shaders."""

    def __init__(self, sal, juego):
        self.dir = os.path.join(juego, "PES21FX", "shaders")
        self.nota = os.path.join(sal, "escondidos.json")
        self.rapido = True
        mandar("/api/prueba", on=1)
        try:
            mandar("/api/shader", off="0")
        except urllib.error.HTTPError:
            self.rapido = False

    def archivos(self):
        out = {}
        for f in sorted(os.listdir(self.dir)):
            m = re.match(r"([0-9a-f]{16})-(ps|vs|cs)_replace\.txt$", f)
            if m:
                t = open(os.path.join(self.dir, f), encoding="latin-1").read(1500)
                ls = [x.strip("/ \r") for x in t.split("\n") if x.startswith("//") and not x.startswith("// ----") and len(x) > 6]
                out[f] = (m.group(1), m.group(2), (ls[0] if ls else "")[:110], " ".join(ls[:4]))
        return out

    def _listo(self):
        """Espera a que termine la recarga: el mod mira la carpeta cada 1 s y cambia todo junto."""
        time.sleep(1.6)
        ant, igual, tope = None, 0, time.time() + 40
        while igual < 4:
            d = datos()
            v = (d["shaders_activos"], d["shaders_fallidos"])
            igual, ant = (igual + 1 if v == ant else 0), v
            time.sleep(0.4)
            if time.time() > tope:
                raise RuntimeError("la recarga no termina")

    def apagar(self, fs):
        if self.rapido and len(fs) == 1 and "-cs_" not in fs[0]:
            mandar("/api/shader", off=fs[0][:16])
            return
        json.dump(fs, open(self.nota, "w"))
        for f in fs:
            os.rename(os.path.join(self.dir, f), os.path.join(self.dir, f + ".apagado"))
        self._listo()

    def prender(self):
        if self.rapido:
            mandar("/api/shader", off="0")
        if self.devolver():
            self._listo()

    def devolver(self):
        if not os.path.exists(self.nota):
            return False
        for f in json.load(open(self.nota)):
            p = os.path.join(self.dir, f)
            if os.path.exists(p + ".apagado") and not os.path.exists(p):
                os.rename(p + ".apagado", p)
            if not os.path.exists(p):
                raise RuntimeError("FALTA " + p + ": reponerlo de la copia")
        os.remove(self.nota)
        return True


def girar(g):
    repcam(sumar=g)


def movil(k, fs):
    """Con la camara real: cuanto tarda en acomodarse al girar, y cuanto pesa el shader a tres distancias."""
    r = repcam()
    zooms = [3.2, 5.0, 7.5] if r["modo"] == 0 else [400.0, 200.0, 80.0]
    fuera, tomas = [], [[], []]
    try:
        for con in (1, 0):
            if not con:
                k.apagar(fs)
            for z in zooms:
                repcam(zoom=z)
                esperar(40)
                tomas[con].append(img("ps_z"))
            repcam(zoom=r["zoom"])
            girar(12)
            esperar(60)
            girar(-12)
            esperar(3)
            a = img("ps_g")
            esperar(60)
            fuera.append(dif(a, img("ps_g2"))[1])
    finally:
        k.prender()
        girar(r["giro"] - repcam()["giro"])
        repcam(zoom=r["zoom"])
    return [fuera[0] - fuera[1]] + [dif(a, b)[0] for a, b in zip(tomas[1], tomas[0])]


def main():
    a = sys.argv[1:]
    sal, juego = a[0], a[a.index("--juego") + 1]
    global CAPT
    CAPT = os.path.join(juego, "PES21FX", "capturas", "panel")
    os.makedirs(sal, exist_ok=True)
    if "--devolver" in a:
        k = Llave.__new__(Llave)
        k.dir, k.nota = os.path.join(juego, "PES21FX", "shaders"), os.path.join(sal, "escondidos.json")
        print("devueltos" if k.devolver() else "no habia nada escondido")
        return
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de medir.")
    k = Llave(sal, juego)
    k.devolver()                                              # una corrida anterior cortada
    todos = k.archivos()
    solo = a[a.index("--solo") + 1].split(",") if "--solo" in a else []
    tabla = os.path.join(sal, "tabla.csv")
    hechos = {r["shader"][:16] for r in csv.DictReader(open(tabla, encoding="utf-8"))} if "--seguir" in a and os.path.exists(tabla) else set()
    grupos, ya = [], set()
    for f, (h, t, ti, lar) in todos.items():
        if h in ya or h in hechos or (solo and not any(h.startswith(s) for s in solo)):
            continue
        if BOCA.search(lar):
            print("no se toca (boca):", h, ti)
            continue
        fs = [x for x, v in todos.items() if any(h in j and v[0] in j for j in JUNTOS)] or [f]
        ya.update(todos[x][0] for x in fs)
        grupos.append(fs)
    print(len(grupos), "pruebas,", "al instante" if k.rapido else "escondiendo archivos", flush=True)
    nuevo = not hechos
    fh = open(tabla, "w" if nuevo else "a", newline="", encoding="utf-8")
    w = csv.writer(fh)
    if nuevo:
        w.writerow(CAMPOS)
    base = None
    try:
        poner([(0, 375, 1.0)])
        esperar(20)
        for n, fs in enumerate(grupos):
            mandar("/api/prueba", on=1)
            poner([(0, 375, 1.0)])
            h, t, ti, _ = todos[fs[0]]
            if n % 4 == 0 or base is None:                    # la base se rehace seguido: si la escena cambio, se nota
                im, tit = rafaga("ps_base")
                im2 = img("ps_base2")
                base = (im, tit, tiempo(), dif(im, im2)[0])
            b, nota, mov = base, "", [0.0] * 4
            try:
                k.apagar(fs)
                esperar(20)
                s, tit = rafaga("ps_sin")
                ms = tiempo()
                d = datos()
                if int(d["shaders_fallidos"]):
                    nota = "shaders fallidos: " + d["shaders_fallidos"]
            finally:
                k.prender()
            esperar(12)
            vuelve = dif(b[0], img("ps_vuelve"))[0]
            if vuelve > 3 * b[3] + 1.0:
                nota += " LA IMAGEN NO VOLVIO IGUAL (%.1f): repetir" % vuelve
                base = None
            c, p = dif(b[0], s)
            if c > 2 * b[3] + 0.3:
                nom = h[:8]
                b[0].save(os.path.join(sal, nom + "_con.jpg"), quality=90)
                s.save(os.path.join(sal, nom + "_sin.jpg"), quality=90)
                if "--mover" in a:
                    mov = movil(k, fs)
            fila = ["+".join(todos[x][0] for x in fs), t, ti] + ["%.2f" % x for x in [c, p, b[3], b[2][0] - ms[0], b[2][1] - ms[1], b[1] - tit] + mov] + [nota.strip()]
            w.writerow(fila)
            fh.flush()
            print("%d/%d %s cambio %.2f  placa %+.2f ms  titila %+.1f  %s %s" % (n + 1, len(grupos), h[:8], c, b[2][1] - ms[1], b[1] - tit, ti[:50], nota), flush=True)
    finally:
        fh.close()
        k.prender()
        mandar("/api/prueba", on=0)
    fs = list(csv.DictReader(open(tabla, encoding="utf-8")))
    txt = []
    for titulo, c in (("LO QUE MAS CAMBIA LA IMAGEN", "cambio"), ("LO QUE MAS CUESTA (ms de placa)", "placa"), ("LO QUE MAS TITILA", "titila"), ("LO QUE MAS TARDA AL GIRAR", "arrastre")):
        txt += ["", titulo] + ["  %7s  %s  %s" % (r[c], r["shader"][:8], r["titulo"][:80]) for r in sorted(fs, key=lambda r: -float(r[c]))[:12]]
    nada = [r["shader"][:8] + " " + r["titulo"][:60] for r in fs if float(r["cambio"]) < 2 * float(r["ruido"]) + 0.3]
    txt += ["", "NO CAMBIAN NADA CON ESTA CAMARA (%d; puede que no se dibujen aca)" % len(nada)] + ["  " + x for x in nada]
    open(os.path.join(sal, "resumen.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print("\n".join(txt))


if __name__ == "__main__":
    main() if len(sys.argv) > 1 else print(__doc__)
