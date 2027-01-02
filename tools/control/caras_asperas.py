"""Piel aspera, cara por cara (24/12, Agustin: "haces la prueba de los jugadores con piel aspera tambien?"): las mismas fotos en cada jugador y el grano medido.

  python caras_asperas.py <carpeta> <id> [<id> ...]        todas las opciones
  python caras_asperas.py <carpeta> --sss <id> [<id> ...]  solo el SSS de las caras sin marca (y637 / z637)

Repeticion en pausa, menu cerrado. No guarda nada. Sale: hoja_<id>.jpg, inventario_<id>.txt (que shaders dibujan esa cara) y grano.csv."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

PRUEBAS = [("mod", ""), ("original", "bypass"), ("sin SSS de pantalla w95=0", "w95=0"), ("sin piel v5", "x616=0"), ("sin poros", "w94=0"), ("normal suave y32=1.7", "y32=1.7"),
           ("sin mapa nitido", "w32=0"), ("sin relieve teselado", "x423=0,x359=0"), ("sin teselacion", "x357=0"), ("sin arreglo de caras", "x860=0"), ("sin micro sombras", "w88=0"),
           ("sin oclusion", "w54=0"), ("sin luz de rayos", "x808=0"), ("sin nitidez", "w440=0,w454=0"), ("sin SSS ni poros, normal suave", "w95=0,w94=0,y32=1.7"),
           ("vista materiales", "x615=9"), ("vista cuadricula", "x94=2"), ("mod otra vez", "")]


SSS = [("SSS del mod y637=0", "y637=0"), ("como antes y637=1", "y637=1"), ("SSS del juego y637=2", "y637=2"), ("original", "bypass"), ("vista piel z637=1", "z637=1"),
       ("vista piel, SSS del juego", "z637=1,y637=2"), ("SSS del mod otra vez", "y637=0")]


def main():
    global PRUEBAS
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat
    sal, quien = sys.argv[1], sys.argv[2:]
    if quien[0] == "--sss":
        PRUEBAS, quien = SSS, quien[1:]
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    tocadas = {f[:2] for _, t in PRUEBAS for f in filas(t)}
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in tocadas)
    marca, tabla = time.strftime("%H%M%S"), []

    def grano(im):
        g = im.convert("L")
        return 100 * ImageStat.Stat(ImageChops.difference(g, g.filter(ImageFilter.GaussianBlur(4)))).mean[0] / max(ImageStat.Stat(g).mean[0], 1)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for q, id_ in enumerate(quien):
            for alto in (0, 15, 30, 45):
                e = json.loads(mandar("/api/cara", yaw=25, pitch=alto, half=0.13, lift=0, jugador=id_))
                esperar(60)
                y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
                if not e.get("ok") or y > 0.25:
                    break
            if not e.get("ok"):
                print("no esta", id_, flush=True)
                continue
            d = datos()
            print("jugador %s altura %.2f sigue=%s" % (id_, y, d["sigue_cara"]), flush=True)
            with open(os.path.join(sal, "inventario_%s.txt" % id_), "wb") as f:
                f.write(pedir("/api/inventario"))
            hoja = Image.new("RGB", (6 * 330, 3 * 330), (20, 20, 20))
            dib = ImageDraw.Draw(hoja)
            for j, (n, t) in enumerate(PRUEBAS):
                if t == "bypass":
                    mandar("/api/bypass", on=1)
                elif t:
                    mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in filas(t)))
                esperar(30)
                im = Image.open(io.BytesIO(foto("%s_a%d_%d" % (marca, q, j)))).convert("RGB")
                mandar("/api/bypass", on=0)
                mandar("/api/set", volver)
                im.save(os.path.join(sal, "%s_%02d.jpg" % (id_, j)), quality=94)
                w, h = im.size
                c = im.crop((w // 2 - h // 2, 0, w // 2 + h // 2, h))
                g = grano(im.crop((w // 2 - int(h * .22), int(h * .42), w // 2 + int(h * .22), int(h * .70))))
                tabla.append([id_, n, "%.2f" % g] + ["%.0f" % x for x in ImageStat.Stat(c).mean])
                x, yy = j % 6 * 330, j // 6 * 330
                hoja.paste(c.resize((328, 328)), (x, yy))
                dib.text((x + 5, yy + 5), "%s  grano %.1f" % (n, g), fill="yellow")
                print("  %-34s grano %.2f" % (n, g), flush=True)
            hoja.save(os.path.join(sal, "hoja_%s.jpg" % id_), quality=90)
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
    with open(os.path.join(sal, "grano.csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows([["jugador", "prueba", "grano_%", "r", "g", "b"]] + tabla)
    print("LISTO")


if __name__ == "__main__":
    main()
