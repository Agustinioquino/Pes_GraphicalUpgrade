"""Que quema la piel al sol, y que cambian de verdad los rayos (24/12, Agustin: "mira a messi ... comparamos"; "los rayos y la sombras lumen hacen un cambio real?").
Quemado: % de la cara con el rojo al tope (>= 250) y brillo de la parte al sol, con cada pieza de la luz apagada, contra el juego original.
Rayos: la misma foto con rayos y sin rayos en cara, cuerpo y pies; al lado, la diferencia x4 y cuanto cambia frente a repetir la foto.

  python quemado_y_rayos.py <carpeta> <id> [id...]

Repeticion en pausa, menu del mod cerrado y Pillow. Solo valores en memoria: vuelven despues de cada foto y todos al final."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

LUZ = [("como esta", ""), ("original", "bypass"), ("curva propia apagada", "w620=0"), ("exposicion -0.3 mas", "z620=-0.86"), ("sin exposicion de la cara", "x651=1"),
       ("codo de luces mas blando", "w651=2"), ("sin color de TV", "z633=1"), ("sin color del estadio", "y633=0"), ("blanco neutro 6500", "y620=6500"), ("sin gradacion", "w1=0"),
       ("sol como el original", "w4=1"), ("sin contraste de dia", "x109=0"), ("sol 1 y sin contraste", "w4=1,x109=0"), ("sin luz calibrada", "x126=0"), ("sin exposicion estable", "x129=0"),
       ("sin vibrancia", "x133=0"), ("sin SSS", "w95=0"), ("sin piel v5", "x616=0"), ("sin rayos de ambiente", "x808=0"), ("sin oclusion horneada (sombra vieja del pelo)", "y645=-0.01"), ("sin color, sol 1, neutro", "z633=1,y633=0,w4=1,x109=0"), ("como esta otra vez", "")]
RAYOS = [("con rayos", ""), ("con rayos, otra vez", ""), ("sin sombra RTX", "x800=0"), ("sin luz RTX", "x808=0"), ("sin nada de rayos", "x800=0,x808=0")]
TOMAS = [("cara", 0.15, 0.0), ("cuerpo", 0.95, -0.75), ("pies", 0.35, -1.55)]


def main():
    from PIL import Image, ImageChops, ImageDraw, ImageStat
    sal, ids = sys.argv[1], sys.argv[2:]
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    tocadas = {f[:2] for _, t in LUZ + RAYOS if t != "bypass" for f in filas(t)}
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in tocadas)
    marca, n, tabla = time.strftime("%H%M%S"), 0, []

    def saca():
        nonlocal n
        for intento in (0, 1, 2):   # a veces la foto llega cortada
            n += 1
            try:
                return Image.open(io.BytesIO(foto("%s_q%03d" % (marca, n)))).convert("RGB")
            except OSError:
                if intento == 2:
                    raise

    def con(t, cuadros=40):
        if t == "bypass":
            mandar("/api/bypass", on=1)
        elif t:
            mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in filas(t)))
        esperar(cuadros)
        im = saca()
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver)
        esperar(16)
        return im

    def camara(id_, giro, half, lift):
        for alto in (5, 20, 35):   # si cae debajo del pasto se sube
            e = json.loads(mandar("/api/cara", yaw=giro, pitch=alto, half=half, lift=lift, jugador=id_))
            esperar(45)
            y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
            if not e.get("ok") or y > 0.25:
                break
        return bool(e.get("ok"))

    def centro(im):
        w, h = im.size
        return im.crop((w // 2 - h // 2, 0, w // 2 + h // 2, h))

    def hoja(nombre, fotos, col):
        L = 480
        H = Image.new("RGB", (L * col, (L + 26) * ((len(fotos) + col - 1) // col)), (20, 20, 20))
        d = ImageDraw.Draw(H)
        for k, (t, im) in enumerate(fotos):
            x, y = k % col * L, k // col * (L + 26)
            H.paste(im.resize((L - 2, L - 2)), (x, y + 26))
            d.text((x + 4, y + 7), t, fill="yellow")
        H.save(os.path.join(sal, nombre), quality=92)

    def quemado(im):
        w, h = im.size
        z = im.crop((w // 2 - h // 4, h // 6, w // 2 + h // 4, 5 * h // 6))   # la cara, casi sin fondo
        r = z.split()[0].histogram()
        t = sum(r)
        q, k = 0, 255
        while q < t * 0.1 and k:   # valor de rojo que pasa el 10 % mas claro
            q, k = q + r[k], k - 1
        g = z.convert("L").histogram()
        return 100 * sum(r[250:]) / t, k + 1, sum(i * v for i, v in enumerate(g)) / t

    def guardar(id_, tema, t, im):
        im.save(os.path.join(sal, "%s_%s_%s.jpg" % (id_, tema, "".join(ch if ch.isalnum() else "_" for ch in t))), quality=94)
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for id_ in ids:
            if not camara(id_, 40, 0.15, 0):
                print(id_, "NO ENCONTRO LA CARA", flush=True)
                continue
            f = []
            for t, v in LUZ:
                im = con(v, 90 if v in ("x129=0", "x126=0", "x651=1", "w651=2") else 40)   # la exposicion tarda en acomodarse
                q = quemado(im)
                guardar(id_, "luz", t, im)
                f.append(("%s: %.1f %%" % (t, q[0]), centro(im)))
                tabla.append([id_, "luz", t] + ["%.1f" % x for x in q])
                print("  %s %-28s quemado %5.1f %%  rojo del 10 %% mas claro %3d  brillo medio %5.1f" % ((id_, t) + q), flush=True)
            hoja("%s_luz.jpg" % id_, f, 7)
            g = []
            for toma, half, lift in TOMAS:
                camara(id_, 40, half, lift)
                ims = [(t, con(v)) for t, v in RAYOS]
                for t, im in ims:
                    guardar(id_, "rayos_" + toma, t, im)
                base = ims[0][1]
                g.append((toma + ": con rayos", centro(base)))
                for t, im in ims[1:]:
                    d = ImageChops.difference(base, im)
                    m = ImageStat.Stat(centro(d).convert("L")).mean[0]
                    h = centro(d).convert("L").histogram()
                    p = 100 * sum(h[12:]) / sum(h)
                    tabla.append([id_, "rayos " + toma, t, "%.2f" % m, "%.1f" % p, ""])
                    print("  %s rayos %-7s %-20s cambia %.2f, se nota en el %.1f %% de la foto" % (id_, toma, t, m, p), flush=True)
                g += [(toma + ": " + ims[4][0], centro(ims[4][1])), (toma + ": diferencia x4", centro(ImageChops.difference(base, ims[4][1])).point(lambda p: min(255, p * 4)))]
            hoja("%s_rayos.jpg" % id_, g, 3)
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
        with open(os.path.join(sal, "quemado_y_rayos.csv"), "w", newline="", encoding="utf-8-sig") as a:
            csv.writer(a, delimiter=";").writerows([["jugador", "tema", "prueba", "quemado % / cambia", "rojo alto / % de la foto", "brillo"]] + tabla)
    print("LISTO")


if __name__ == "__main__":
    main()
