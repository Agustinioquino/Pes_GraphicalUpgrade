"""Como trabaja la luz en la piel (24/12, Agustin: "como funciona el sss y la contraluz, el blur de la luz en la cara, y las sombras"; "podes hacer pruebas").
Cada efecto apagado / como esta / exagerado, en el mismo jugador y la misma foto. La contraluz busca sola el giro con el sol atras.
Los dientes solo se MIDEN: que parte de lo oscuro pone cada oclusion (la sombra que sigue al sol le gusta: no se toca).

  python efectos_piel.py <carpeta> <id> [id...]

Repeticion en pausa, menu del mod cerrado y Pillow. Solo valores en memoria: vuelven al terminar cada foto y todos al final."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

CARA = [("SSS", [("sin SSS en caras sin marca", "y637=1"), ("SSS del juego", "w95=0"), ("como esta", ""), ("SSS x3", "x95=3.7")]),
        ("Vistas del SSS", [("que toma como piel", "z637=1"), ("alcance por zona", "x615=16"), ("cuanto cambia la luz", "x615=17"), ("capas que se ven", "x615=18")]),
        ("Borde de la sombra", [("como antes del 24/12", "w894=1"), ("como esta", ""), ("sol 3 veces mas grande", "x894=3"), ("borde ancho en la cara", "x34=4")]),
        ("Que sombra pone cada una", [("sin la propia de la cabeza", "x309=0"), ("sin sombra por personaje", "x559=0"), ("sin rayos RTX", "x800=0"), ("sin contacto", "w387=0,w52=0")]),
        ("Piel en el borde", [("sin normal difusa por color", "x805=0"), ("sin piel v5", "x616=0"), ("sin caras auto", "x860=0"), ("original", "bypass")]),
        ("Cejas", [("sin hebras de las cartas", "x640=0"), ("sin vello de cerca", "w611=0"), ("sin las dos", "x640=0,w611=0"), ("sin brillo de hebra", "w33=0,w36=0")])]
CONTRA = [("sin contraluz", "z64=0"), ("como esta", ""), ("contraluz al maximo", "z64=2.5"), ("original", "bypass")]
DIENTES = [("como esta", ""), ("original", "bypass"), ("vista materiales", "x615=9"), ("sin sombra de labios (sol)", "w387=0"), ("sin cavidad fija", "x17=0"), ("sin sombra por la forma", "x388=0"),
           ("sin fondo de boca", "w388=0"), ("sin sombra del labio", "w96=0"), ("sin linea de encia", "y97=0"), ("sin garganta", "z98=0"), ("sin sombra entre dientes", "y98=0"),
           ("sin boca v2", "z97=0"), ("sin oclusion por horizonte", "x132=0"), ("sin rayos de ambiente", "x808=0"), ("sin las fijas juntas", "x17=0,w96=0,y97=0,z98=0,y98=0,x388=0"), ("como esta otra vez", "")]


def main():
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat
    sal, ids = sys.argv[1], sys.argv[2:]
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    pruebas = [p for _, l in CARA for p in l] + CONTRA + DIENTES
    tocadas = {f[:2] for _, t in pruebas if t != "bypass" for f in filas(t)}
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in tocadas)
    marca, n, tabla = time.strftime("%H%M%S"), 0, []

    def saca():
        nonlocal n
        for intento in (0, 1, 2):   # a veces la foto llega cortada
            n += 1
            try:
                return Image.open(io.BytesIO(foto("%s_e%03d" % (marca, n)))).convert("RGB")
            except OSError:
                if intento == 2:
                    raise

    def con(t, cuadros=30):
        if t == "bypass":
            mandar("/api/bypass", on=1)
        elif t:
            mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in filas(t)))
        esperar(cuadros)
        im = saca()
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver)
        esperar(8)
        return im

    def camara(id_, giro, half, lift, altos=(5, 20, 35)):
        for alto in altos:   # si cae debajo del pasto se sube
            e = json.loads(mandar("/api/cara", yaw=giro, pitch=alto, half=half, lift=lift, jugador=id_))
            esperar(45)
            y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
            if not e.get("ok") or y > 0.25:
                break
        return bool(e.get("ok")) and datos()["sigue_cara"] == "1"

    def centro(im):
        w, h = im.size
        return im.crop((w // 2 - h // 2, 0, w // 2 + h // 2, h))

    def dif(a, b):
        return ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]

    def grano(im):
        w, h = im.size
        g = im.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4)).convert("L")
        return 100 * ImageStat.Stat(ImageChops.difference(g, g.filter(ImageFilter.GaussianBlur(3)))).mean[0] / max(ImageStat.Stat(g).mean[0], 1)

    def hoja(nombre, filas_):
        L = 480
        H = Image.new("RGB", (L * max(len(f) for _, f in filas_), (L + 26) * len(filas_)), (20, 20, 20))
        d = ImageDraw.Draw(H)
        for r, (tit, f) in enumerate(filas_):
            for c, (t, im) in enumerate(f):
                H.paste(im.resize((L - 2, L - 2)), (c * L, r * (L + 26) + 26))
                d.text((c * L + 4, r * (L + 26) + 7), "%s: %s" % (tit, t), fill="yellow")
        H.save(os.path.join(sal, nombre), quality=92)
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for id_ in ids:
            # 1) la cara
            if not camara(id_, 40, 0.15, 0):
                print(id_, "NO ENCONTRO LA CARA", flush=True)
                continue
            base, fs = centro(con("")), []
            for tit, l in CARA:
                f = []
                for t, v in l:
                    im = con(v)
                    im.save(os.path.join(sal, "%s_cara_%02d.jpg" % (id_, sum(len(x[1]) for x in fs) + len(f))), quality=94)
                    im = centro(im)
                    f.append((t, im))
                    tabla.append([id_, tit, t, "%.2f" % dif(im, base), "%.2f" % grano(im)])
                    print("  %s %-26s %-30s cambia %5.2f grano %5.2f" % tuple(tabla[-1][:3] + [dif(im, base), grano(im)]), flush=True)
                fs.append((tit, f))
            hoja("%s_cara.jpg" % id_, fs)
            # 2) contraluz: el giro donde mas cambia al apagarla
            mejor = (-1.0, 0)
            for giro in range(0, 360, 45):
                if camara(id_, giro, 0.15, 0, (5, 20)):
                    k = dif(centro(con("z64=0", 16)), centro(con("z64=2.5", 16)))
                    print("  %s giro %3d: la contraluz cambia %.2f" % (id_, giro, k), flush=True)
                    mejor = max(mejor, (k, giro))
            camara(id_, mejor[1], 0.15, 0, (5, 20))
            f = []
            for j, (t, v) in enumerate(CONTRA):
                im = con(v)
                im.save(os.path.join(sal, "%s_contraluz_%d.jpg" % (id_, j)), quality=94)
                f.append((t, centro(im)))
            hoja("%s_contraluz.jpg" % id_, [("giro %d" % mejor[1], f)])
            # 3) dientes: de frente. Zona = interior de la boca en la vista de materiales (rojo pleno); diente = lo claro del original ahi
            camara(id_, 0, 0.07, -0.045)
            F = []
            for j, (t, v) in enumerate(DIENTES):
                im = con(v)
                im.save(os.path.join(sal, "%s_dientes_%02d.jpg" % (id_, j)), quality=94)
                F.append((t, im))
            r, g, b = F[2][1].split()
            boca = ImageChops.darker(ImageChops.darker(r.point(lambda p: 255 if p > 150 else 0), g.point(lambda p: 255 if p < 90 else 0)), b.point(lambda p: 255 if p < 90 else 0))
            R, G, _ = F[1][1].split()
            diente = ImageChops.darker(boca, ImageChops.darker(F[1][1].convert("L").point(lambda p: 255 if p > 70 else 0), ImageChops.subtract(R, G).point(lambda p: 255 if p < 28 else 0)))
            nb, nd = (ImageStat.Stat(m).sum[0] / 255 for m in (boca, diente))
            print("  %s boca %d px, dientes %d px" % (id_, nb, nd), flush=True)
            if nd > 50:
                lut = [((v / 255 + 0.055) / 1.055) ** 2.4 for v in range(256)]
                for t, im in F:
                    h = im.convert("L").histogram(diente)
                    luz = 100 * sum(a * q for a, q in zip(lut, h)) / max(sum(h), 1)
                    tabla.append([id_, "dientes", t, "%.2f" % luz, ""])
                    print("  %s dientes %-32s luz %.2f %%" % (id_, t, luz), flush=True)
            hoja("%s_dientes.jpg" % id_, [("dientes", [(t, centro(im)) for t, im in F[k:k + 4]]) for k in range(0, len(F), 4)])
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
        with open(os.path.join(sal, "efectos.csv"), "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f, delimiter=";").writerows([["jugador", "tema", "prueba", "cambia / luz", "grano"]] + tabla)
    print("LISTO")


if __name__ == "__main__":
    main()
