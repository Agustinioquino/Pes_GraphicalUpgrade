"""Que mueve la pieza que se cruza en el cuello y que lava el pelo de la nuca (24/12). Un cambio por foto, siempre con la misma camara.

  python cuello_causa.py <carpeta> [id del jugador]

Repeticion en pausa, menu cerrado. No guarda nada. Sale hoja_cuello.jpg, hoja_nuca.jpg, las fotos sueltas y causa.csv
(dif = cuanto cambio la zona contra el mod; al_original = distancia al juego original, menos es mas parecido)."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

CUELLO = [("mod", ""), ("original", "bypass"), ("sin musculatura", "x164=0"), ("sin variantes", "x285=0"), ("sin esculpido", "x289=0"), ("torso 20 mm adentro", "w320=1,y320=0,x320=20"), ("torso traslucido", "x519=1"),
          ("colores por pieza", "z519=1"), ("sin teselacion", "x357=0"), ("sin tesela ni musculatura", "x357=0,x164=0"), ("sin expresiones", "x340=0"), ("franja apagada", "x322=0"), ("sin piel cuerpo", "w43=0"),
          ("sin piel v5", "x616=0"), ("tono cuerpo", "x327=0"), ("sin tono torso", "x324=0"), ("inflar cara", "x360=1"), ("mod otra vez", "")]
NUCA = [("mod", ""), ("original", "bypass"), ("sin piel v5", "x616=0"), ("sin luz de cielo", "w47=0"), ("sin color en la sombra", "z109=0"), ("sin luz global", "w56=0"), ("sin cielo como luz", "x525=0"),
        ("sin luz de rayos", "x808=0"), ("sin calibrar", "x126=0"), ("sombra color cielo 0", "x127=0"), ("sin bruma", "w11=0"), ("sin borde", "w46=0"), ("sin rebotes", "w553=0,w9=0"),
        ("sin curva propia", "w620=0"), ("sin oclusion nueva", "x568=0,x132=0"), ("exposicion", "x129=0"), ("sin SSS pantalla", "w95=0"), ("mod otra vez", "")]


def main():
    from PIL import Image, ImageChops, ImageDraw, ImageStat
    sal, id_ = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    tocadas = {f[:2] for _, t in CUELLO + NUCA for f in filas(t)}
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in tocadas)
    marca, tabla = time.strftime("%H%M%S"), []
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for q, (tema, giro, half, lift, pr) in enumerate((("cuello", 45, 0.10, -0.15, CUELLO), ("nuca", 180, 0.13, -0.06, NUCA))):
            for alto in (5, 20, 35):
                e = json.loads(mandar("/api/cara", yaw=giro, pitch=alto, half=half, lift=lift, **({"jugador": id_} if id_ else {})))
                esperar(50)
                y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
                if not e.get("ok") or y > 0.25:
                    break
            print(tema, "altura %.2f sigue=%s" % (y, datos()["sigue_cara"]), flush=True)
            ims = []
            for j, (n, t) in enumerate(pr):
                if t == "bypass":
                    mandar("/api/bypass", on=1)
                elif t:
                    mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in filas(t)))
                esperar(30)
                im = Image.open(io.BytesIO(foto("%s_n%d_%d" % (marca, q, j)))).convert("RGB")
                mandar("/api/bypass", on=0)
                mandar("/api/set", volver)
                esperar(6)
                im.save(os.path.join(sal, "%s_%02d.jpg" % (tema, j)), quality=94)
                w, h = im.size
                ims.append((n, im.crop((w // 2 - h // 2, 0, w // 2 + h // 2, h))))
            hoja = Image.new("RGB", (6 * 400, 3 * 400), (20, 20, 20))
            dib = ImageDraw.Draw(hoja)

            def dif(a, b):
                return ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
            for j, (n, c) in enumerate(ims):
                a, b = dif(c, ims[0][1]), dif(c, ims[1][1])
                tabla.append([tema, j, n, "%.2f" % a, "%.2f" % b] + ["%.0f" % x for x in ImageStat.Stat(c).mean])
                hoja.paste(c.resize((398, 398)), (j % 6 * 400, j // 6 * 400))
                dib.text((j % 6 * 400 + 5, j // 6 * 400 + 5), "%d %s  dif %.1f orig %.1f" % (j, n, a, b), fill="yellow", stroke_width=2, stroke_fill="black")
                print("  %2d %-28s dif %.2f  al original %.2f" % (j, n, a, b), flush=True)
            hoja.save(os.path.join(sal, "hoja_%s.jpg" % tema), quality=90)
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
    with open(os.path.join(sal, "causa.csv"), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows([["tema", "n", "prueba", "dif", "al_original", "r", "g", "b"]] + tabla)
    print("LISTO")


if __name__ == "__main__":
    main()
