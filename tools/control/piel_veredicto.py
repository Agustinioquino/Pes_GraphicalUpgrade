"""Que opcion ACERCA la piel de la cara a la piel real y cual la aleja (25/12, Agustin: "tenemos muchas cosas en la piel no estoy seguro de que
todo lo que tenemos sume"; "tus comparaciones deberias hacerla ademas de pixel por pixel observar las sombras. detalles visuales. hacer zoom").

Lee las fotos que deja 'control.py fotos lista.txt carpeta' (o barrido.py) y, por cada una, saca en luz lineal:

  color al sol     rojo / verde y verde / azul de la piel iluminada (sin los brillos)
  contra blanco    la piel dividida por el blanco de la camiseta de la MISMA foto (anula camara, exposicion y color de la luz). Es la medida firme
  sol / sombra     cuantas veces mas luz tiene la piel al sol que la piel a la sombra
  color de sombra  si la sombra sale mas roja o mas azul que el sol (la real la llena el cielo: sale mas azul, nunca mas roja)
  borde de sombra  ancho de la penumbra sobre la piel (en % del alto de la cara) y cuanto mas rojo es ese borde (la luz que viaja bajo la piel)
  detalle          relieve fino (poros, arrugas) respecto de la luz media

y ademas arma, por foto, una hoja 'zoom_<foto>.jpg' con la base al lado de la opcion a 3 aumentos en: los tres lugares donde mas cambia,
y el borde de la sombra. Esas hojas son para MIRAR (los numeros no ven un parche, un borde duro o una mancha).

  python piel_veredicto.py <carpeta> [--base juego_mod] [--sin-zoom]

DE DONDE SALEN LOS VALORES REALES (no de fotos reveladas):
  Xiao y otros 2017, "Characterising the variations in ethnic skin colours: a new calibrated data base for human skin", Skin Research and
  Technology: 960 personas, espectrofotometro, luz D65. Frente y mejilla, promedio y 1 desvio pasados de CIELAB a RGB lineal:
  rojo / verde 1.54 a 1.89 (media 1.71), verde / azul 1.31 a 1.50, refleja 0.22 a 0.33 de la luz (media 0.27).
  Contra un blanco que refleja 0.90: piel / blanco = R 0.46, G 0.27, B 0.20 (mas o menos 20 %).
  Sol contra sombra en dia despejado: 111000 lux al sol y 20000 a la sombra del cielo (tabla de 'Daylight'), 1 a 5; con atmosfera limpia 1 a 10
  (S. Hillaire, Epic, foro de Unreal). En una cara de pie suma el rebote del pasto: 1 a 4 medido en fotos de mediodia. Se toma 3 a 8.
El ruido es la diferencia entre dos bases si la lista trae la base dos veces (juego_mod y juego_mod_2). Sale veredicto.csv. Solo Pillow."""
import csv
import glob
import os
import re
import sys

REAL = dict(rg=(1.54, 1.89), gb=(1.31, 1.50), ss=(3.0, 8.0))
REAL_BLANCO = ((0.37, 0.55), (0.22, 0.33), (0.16, 0.25))   # piel / blanco por canal (0.46, 0.27, 0.20 mas o menos 20 %)
NOMBRE = dict(rg="rojo/verde", gb="verde/azul", ss="sol/sombra")


def lineal(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


LUT = [lineal(float(i)) for i in range(256)]


def cara_de(im):
    """El recorte de la cara, el mismo que usa barrido.py."""
    w, h = im.size
    return im.crop((w // 2 - int(h * .30), int(h * .14), w // 2 + int(h * .30), int(h * .86)))


def medir(ruta):
    """Devuelve (medidas, datos para el zoom) de una foto, o (None, None) si no encuentra piel."""
    from PIL import Image, ImageFilter
    im = Image.open(ruta).convert("RGB")
    cara = cara_de(im)
    chica = cara.copy()
    chica.thumbnail((240, 288))
    W, H = chica.size
    px = [(LUT[r], LUT[g], LUT[b]) for r, g, b in chica.getdata()]
    lum = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in px]
    gris = chica.convert("L")
    suave = list(gris.filter(ImageFilter.GaussianBlur(2.0)).getdata())
    gd = list(gris.getdata())
    # piel: mas rojo que verde y que azul, y LISA (el pelo, la barba y las cejas tienen mucho contraste fino: quedan afuera)
    es = [r > g > b and 1.08 < r / max(g, 1e-4) < 4.5 and g > 0.004 and abs(gd[i] - suave[i]) < 0.10 * suave[i] + 2.0
          for i, (r, g, b) in enumerate(px)]
    piel = sorted((lum[i], i) for i in range(len(px)) if es[i])
    n = len(piel)
    if n < 0.05 * len(px):
        return None, None

    def tramo(a, b):
        t = [px[i] for _, i in piel[int(a * n):max(int(b * n), int(a * n) + 1)]]
        r, g, bb = (sum(p[k] for p in t) / len(t) for k in range(3))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bb, r, g, bb
    sol, som = tramo(0.60, 0.95), tramo(0.05, 0.30)   # sin el 5 % mas claro (brillos) ni el 5 % mas oscuro (huecos)
    m = dict(rg=sol[1] / max(sol[2], 1e-5), gb=sol[2] / max(sol[3], 1e-5), ss=sol[0] / max(som[0], 1e-5), luz=sol[0],
             rg_sombra=som[1] / max(som[2], 1e-5), gb_sombra=som[2] / max(som[3], 1e-5),
             detalle=sum(abs(gd[i] - suave[i]) for _, i in piel) / max(sum(suave[i] for _, i in piel), 1))
    # borde de la sombra: piel con luz entre el 30 % y el 70 % del camino de la sombra al sol. Ancho = salto de luz / pendiente tipica
    ancha = list(gris.filter(ImageFilter.GaussianBlur(3.0)).getdata())
    lo, hi = som[0] + 0.30 * (sol[0] - som[0]), som[0] + 0.70 * (sol[0] - som[0])
    borde, pend = [], []
    for _, i in piel:
        x, y = i % W, i // W
        if lo < lum[i] < hi and 0 < x < W - 1 and 0 < y < H - 1 and es[i - 1] and es[i + 1] and es[i - W] and es[i + W]:
            gx, gy = (LUT[ancha[i + 1]] - LUT[ancha[i - 1]]) * 0.5, (LUT[ancha[i + W]] - LUT[ancha[i - W]]) * 0.5
            borde.append(i)
            pend.append((gx * gx + gy * gy) ** 0.5)
    m["penumbra"] = m["rojo_borde"] = None
    if len(borde) > 0.01 * n and sol[0] > 1.5 * som[0]:
        pend.sort()
        p = pend[int(0.75 * len(pend))]          # la pendiente del borde de verdad, no la de la curva de la cara
        if p > 1e-5:
            m["penumbra"] = 100.0 * (sol[0] - som[0]) / p / H
        r, g = sum(px[i][0] for i in borde), sum(px[i][1] for i in borde)
        m["rojo_borde"] = (r / max(g, 1e-5)) / (0.5 * (m["rg"] + m["rg_sombra"]))
    # blanco de la camiseta: lo mas claro y sin color de toda la foto. Sirve si ocupa algo mas que un reflejo
    todo = im.copy()
    todo.thumbnail((320, 320))
    bl = []
    for r, g, b in todo.getdata():
        lr, lg, lb = LUT[r], LUT[g], LUT[b]
        mx, mn = max(lr, lg, lb), min(lr, lg, lb)
        if mx > 0.25 and (mx - mn) / mx < 0.14 and max(r, g, b) < 250:
            bl.append((lr + lg + lb, lr, lg, lb))
    m["blanco"] = None
    if len(bl) > 0.004 * todo.size[0] * todo.size[1]:
        bl.sort()
        t = bl[len(bl) // 2:]
        m["blanco"] = tuple(sol[k] / (sum(p[k] for p in t) / len(t)) for k in (1, 2, 3))
    cx = sum(i % W for i in borde) / len(borde) / W if borde else 0.5
    cy = sum(i // W for i in borde) / len(borde) / H if borde else 0.5
    return m, dict(cara=cara, gris=gris, borde=(cx, cy))


def lejos(v, lo, hi):
    """Cuanto se sale v del rango real, en veces (0 = adentro)."""
    return 0.0 if lo <= v <= hi else (lo / v - 1.0 if v < lo else v / hi - 1.0)


def hoja_zoom(nombre, zb, zo, salida):
    """Base al lado de la opcion a 3 aumentos: los tres lugares donde mas cambia y el borde de la sombra."""
    from PIL import Image, ImageChops, ImageDraw, ImageStat
    a, b = zb["cara"], zo["cara"]
    if a.size != b.size:
        b = b.resize(a.size)
    w, h = a.size
    lado = max(w // 5, 48)
    dif = ImageChops.difference(a.convert("L"), b.convert("L"))
    cand = sorted(((ImageStat.Stat(dif.crop((x, y, x + lado, y + lado))).mean[0], x, y)
                   for y in range(0, h - lado + 1, lado // 2) for x in range(0, w - lado + 1, lado // 2)), reverse=True)
    eleg = []
    for d, x, y in cand:                      # los tres que mas cambian, sin encimarse
        if all(abs(x - ex) >= lado or abs(y - ey) >= lado for _, ex, ey, _ in eleg):
            eleg.append((d, x, y, "cambia %.1f de 255" % d))
        if len(eleg) == 3:
            break
    bx = min(max(int(zo["borde"][0] * w) - lado // 2, 0), w - lado)
    by = min(max(int(zo["borde"][1] * h) - lado // 2, 0), h - lado)
    eleg.append((0, bx, by, "borde de la sombra"))
    Z = 3 * lado
    sh = Image.new("RGB", (2 * Z + 12, len(eleg) * (Z + 26) + 4), (24, 24, 24))
    d = ImageDraw.Draw(sh)
    for k, (_, x, y, texto) in enumerate(eleg):
        oy = k * (Z + 26) + 22
        d.text((4, oy - 18), "%s   |   izquierda: base   derecha: %s" % (texto, nombre), fill=(255, 255, 0))
        for j, im in enumerate((a, b)):
            sh.paste(im.crop((x, y, x + lado, y + lado)).resize((Z, Z), Image.LANCZOS), (j * (Z + 12), oy))
    sh.save(salida, quality=92)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    base_n = a[a.index("--base") + 1] if "--base" in a else "juego_mod"
    fotos, zooms = {}, {}
    for f in sorted(glob.glob(os.path.join(a[0], "*.jpg")) + glob.glob(os.path.join(a[0], "*.png"))):
        n = re.sub(r"^\d+_", "", os.path.splitext(os.path.basename(f))[0])
        if n in ("hoja", "cambian") or n.startswith("zoom_"):
            continue
        m, z = medir(f)
        if m:
            fotos[n], zooms[n] = m, z
        else:
            print("sin piel a la vista:", os.path.basename(f))
    if base_n not in fotos:
        sys.exit("falta la foto base '%s' en %s" % (base_n, a[0]))
    b = fotos[base_n]
    b2 = fotos.get(base_n + "_2")
    ruido = {k: abs(b[k] / b2[k] - 1.0) for k in ("rg", "gb", "ss", "detalle")} if b2 else dict(rg=0.01, gb=0.01, ss=0.03, detalle=0.03)
    filas = []
    for n, m in fotos.items():
        nota, pts = [], 0
        for k in ("rg", "gb", "ss"):
            d0, d1 = lejos(b[k], *REAL[k]), lejos(m[k], *REAL[k])
            if abs(m[k] / b[k] - 1.0) <= 2.0 * ruido[k] + 0.005:
                continue
            if d1 < d0 - 0.005:
                nota.append("acerca " + NOMBRE[k])
                pts += 1
            elif d1 > d0 + 0.005:
                nota.append("aleja " + NOMBRE[k])
                pts -= 1
            else:
                nota.append("mueve %s dentro de lo real" % NOMBRE[k])
        if m["blanco"] and b["blanco"]:           # la medida firme pesa doble
            d0 = sum(lejos(b["blanco"][k], *REAL_BLANCO[k]) for k in range(3))
            d1 = sum(lejos(m["blanco"][k], *REAL_BLANCO[k]) for k in range(3))
            if d1 < d0 - 0.03:
                nota.append("acerca piel contra blanco")
                pts += 2
            elif d1 > d0 + 0.03:
                nota.append("aleja piel contra blanco")
                pts -= 2
        if m["rg_sombra"] > 1.08 * m["rg"]:
            nota.append("OJO sombra mas roja que el sol (%.2f contra %.2f)" % (m["rg_sombra"], m["rg"]))
        dd = m["detalle"] / b["detalle"] - 1.0
        if abs(dd) > 2.0 * ruido["detalle"] + 0.02:
            nota.append("detalle %+.0f %%" % (100 * dd))
        if m["penumbra"] and b["penumbra"] and abs(m["penumbra"] / b["penumbra"] - 1.0) > 0.15:
            nota.append("penumbra %+.0f %%" % (100 * (m["penumbra"] / b["penumbra"] - 1.0)))
        ver = "base" if n == base_n else ("NO CAMBIA" if not nota else ("ACERCA" if pts > 0 else ("ALEJA" if pts < 0 else "CAMBIA, mirar el zoom")))
        filas.append((n, ver, m, "; ".join(nota)))
        if n not in (base_n, base_n + "_2") and "--sin-zoom" not in a:
            hoja_zoom(n, zooms[base_n], zooms[n], os.path.join(a[0], "zoom_%s.jpg" % n))

    def f3(x, fmt="%.3f"):
        return "" if x is None else fmt % x
    with open(os.path.join(a[0], "veredicto.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["foto", "veredicto", "rojo_verde_sol", "verde_azul_sol", "sol_sombra", "luz_sol", "rojo_verde_sombra", "verde_azul_sombra",
                    "penumbra_%_cara", "rojo_del_borde", "detalle", "piel_sobre_blanco_R", "piel_sobre_blanco_G", "piel_sobre_blanco_B", "nota"])
        for n, ver, m, nota in filas:
            bl = m["blanco"] or (None, None, None)
            w.writerow([n, ver, f3(m["rg"]), f3(m["gb"]), f3(m["ss"], "%.2f"), f3(m["luz"], "%.4f"), f3(m["rg_sombra"]), f3(m["gb_sombra"]),
                        f3(m["penumbra"], "%.1f"), f3(m["rojo_borde"]), f3(m["detalle"], "%.4f")] + [f3(x) for x in bl] + [nota])
    print("piel real (Xiao 2017, 960 personas): rojo/verde %g a %g, verde/azul %g a %g; sol/sombra %g a %g; piel/blanco R 0.46 G 0.27 B 0.20"
          % (REAL["rg"] + REAL["gb"] + REAL["ss"]))
    print("ruido: " + ", ".join("%s %.1f %%" % (k, 100 * v) for k, v in ruido.items()) + ("" if b2 else "  (estimado: falta %s_2)" % base_n))
    for n, ver, m, nota in filas:
        bl = ("  piel/blanco %.2f %.2f %.2f" % m["blanco"]) if m["blanco"] else ""
        print("%-26s %-22s R/G %.2f  G/B %.2f  sol/sombra %4.1f  sombra R/G %.2f%s  %s" % (n[:26], ver, m["rg"], m["gb"], m["ss"], m["rg_sombra"], bl, nota))


if __name__ == "__main__":
    main()
