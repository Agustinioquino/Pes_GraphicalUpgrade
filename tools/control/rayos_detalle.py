"""Los rayos RTX con la malla fina del jugador en primer plano (24/12, Agustin: "en el cuerpo de los jugadores, y en el pasto o en las caras no deberia hacer mas ?").
Sus valores (w800 = 117, y800 = 0.64, x810 = 0.38) contra malla fina y fuerza entera: cara, cuerpo y pies, con el costo de la placa.

  python rayos_detalle.py <carpeta> <id> [id...]

Repeticion en pausa, menu del mod cerrado y Pillow. Solo valores en memoria: vuelven despues de cada foto y todos al final."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

OPC = [("como esta", ""), ("malla fina", "w800=300"), ("malla fina, sombra entera", "w800=300,y800=1,x810=0"), ("malla sin simplificar", "w800=300,y800=1,x810=0,x881=1"),
       ("malla fina, sombra y luz fuertes", "w800=300,y800=1,x810=0,y808=2,z808=3,z810=2"), ("sin rayos", "x800=0,x808=0"), ("como esta, otra vez", "")]
TOMAS = [("cara", 0.15, 0.0), ("cuerpo", 0.95, -0.75), ("pies", 0.35, -1.55)]


def vivas():
    return json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]


def main():
    from PIL import Image, ImageChops, ImageDraw, ImageStat
    sal, ids = sys.argv[1], sys.argv[2:]
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live, marca, n, tabla = vivas(), time.strftime("%H%M%S"), 0, []
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in {f[:2] for _, t in OPC for f in filas(t)})

    def saca():
        nonlocal n
        for intento in (0, 1, 2):   # a veces la foto llega cortada
            n += 1
            try:
                return Image.open(io.BytesIO(foto("%s_r%03d" % (marca, n)))).convert("RGB")
            except OSError:
                if intento == 2:
                    raise

    def centro(im):
        w, h = im.size
        return im.crop((w // 2 - h // 2, 0, w // 2 + h // 2, h))
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for num, id_ in enumerate(ids):
            hoja = []
            for toma, half, lift in TOMAS:
                for alto in (5, 20, 35):   # si cae debajo del pasto se sube
                    e = json.loads(mandar("/api/cara", yaw=40, pitch=alto, half=half, lift=lift, jugador=id_))
                    esperar(45)
                    if not e.get("ok") or json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1] > 0.25:
                        break
                if not e.get("ok"):
                    print(id_, "NO LO ENCONTRO", flush=True)
                    break
                base = None
                for t, v in OPC:
                    mandar("/api/set", "\n".join([volver] + ["%d %d %g" % (i, c, x) for c, i, x in filas(v)]))
                    esperar(50)
                    ms = ""
                    if num == 0 and toma == "cara":   # el mod promedia el costo cada 10 s
                        time.sleep(21)
                        r = vivas()
                        ms = "sombra %.2f ms, luz %.2f ms, %.0f mil triangulos" % (float(r[801][2] or 0), float(r[809][2] or 0), float(r[801][3] or 0))
                    im = saca()
                    im.save(os.path.join(sal, "%s_%s_%s.jpg" % (id_, toma, "".join(ch if ch.isalnum() else "_" for ch in t))), quality=94)
                    base = base or im
                    d = centro(ImageChops.difference(base, im)).convert("L")
                    h = d.histogram()
                    tabla.append([id_, toma, t, "%.2f" % ImageStat.Stat(d).mean[0], "%.1f" % (100 * sum(h[12:]) / sum(h)), ms])
                    print("  %s %-7s %-34s cambia %s, se nota en el %s %%  %s" % tuple(tabla[-1]), flush=True)
                    hoja.append((toma + ": " + t, centro(im)))
            if hoja:
                L, col = 480, len(OPC)
                H = Image.new("RGB", (L * col, (L + 26) * (len(hoja) // col + (len(hoja) % col > 0))), (20, 20, 20))
                d = ImageDraw.Draw(H)
                for k, (t, im) in enumerate(hoja):
                    x, y = k % col * L, k // col * (L + 26)
                    H.paste(im.resize((L - 2, L - 2)), (x, y + 26))
                    d.text((x + 4, y + 7), t, fill="yellow")
                H.save(os.path.join(sal, "%s_rayos.jpg" % id_), quality=92)
    finally:
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
        with open(os.path.join(sal, "rayos_detalle.csv"), "w", newline="", encoding="utf-8-sig") as a:
            csv.writer(a, delimiter=";").writerows([["jugador", "toma", "prueba", "cambia", "% de la foto", "costo"]] + tabla)
    print("LISTO")


if __name__ == "__main__":
    main()
