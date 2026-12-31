"""Que opcion del menu cambia el COLOR de una zona (24/12): sombra lila de la remera, pelo gris de la nuca, y el corte rojizo entre la cara y el cuello.
Prueba cada opcion de luz, tela, tono y piel, una por vez, y mide parches fijos de la foto en luz lineal (la suma se ve como suma, no como contraste).

  python color_zona.py <carpeta> [id del jugador] [--listar]

Repeticion en pausa, menu del mod cerrado y Pillow. Solo valores en memoria: cada uno vuelve despues de su foto y todos al final.
Sale: nuca.csv y cuello.csv ordenados por cuanto acercan al original, con la foto de las que mas acercan."""
import csv
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import barrido  # noqa: E402
from control import datos, esperar, foto, mandar, pedir  # noqa: E402

LUZ = ("SunReal SunQuality DayCurve Rim Atmosphere GlobalLight SkyLight AO SkyRefl StCache GITemporal GrassBounce Fog Volumetric ShadowPhys MicroShadow RayosLuz EstadioRayos "
       "DynSun SkySH AmbJugador SkyVis PhysSky Grade Vibrance TVLook Tone LightCal ExpStab GTAO OclNueva OclMotor SunDisc Aerial Atmo SunShafts ClimaColor Look Bloom Interruptores")
TEMAS = {"nuca": LUZ + " KitLight4 KitShade Cloth Knit ClothWet KitTex HairSpec HairFiber HairBacklit SkinV5 SkinTone",
         "cuello": LUZ + " SkinTone SkinTonePlayer SkinV5 BodySkin SkinAmbient FaceTex SSSS SkinTrans Blush SkinReal TonoCuerpo Collar CarasAuto FaceGen Wrinkles CharShadow HeadShadow Contact "
                         "SombraContacto Capsulas FinoPielBrillo FinoPielSss FinoSombras"}
CAMARA = {"nuca": (180, 0.13, -0.06), "cuello": (45, 0.10, -0.15)}
# parches en pixeles de 1920 x 1080
PARCHE = {"nuca": {"pelo": (850, 200, 1060, 380), "piel": (820, 470, 1080, 540), "remera_sombra": (860, 820, 1100, 950)},
          "cuello": {"bajo_la_cara": (980, 195, 1120, 260), "cuello": (990, 290, 1090, 340), "remera_sombra": (640, 150, 860, 200)}}


def lin(im, zona):
    from PIL import ImageStat
    kx, ky = im.width / 1920, im.height / 1080
    out = {}
    for n, (a, b, c, d) in PARCHE[zona].items():
        t = im.crop((int(a * kx), int(b * ky), int(c * kx), int(d * ky)))
        out[n] = [((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in ImageStat.Stat(t).mean]
    return out


def tono(c):   # rojo / verde y azul / verde: el color sin el brillo
    return c[0] / max(c[1], 1e-4), c[2] / max(c[1], 1e-4)


def mal(z, m, o):
    """0 = igual al original. nuca: tono de la sombra de la remera y del pelo; cuello: diferencia de tono entre las dos piezas de piel."""
    if z == "nuca":
        return sum(abs(tono(m[n])[k] - tono(o[n])[k]) / tono(o[n])[k] for n in ("pelo", "remera_sombra") for k in (0, 1))
    d = [tono(m["bajo_la_cara"])[k] / tono(m["cuello"])[k] - tono(o["bajo_la_cara"])[k] / tono(o["cuello"])[k] for k in (0, 1)]
    return abs(d[0]) + abs(d[1])


def main():
    from PIL import Image
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    ops = {}
    for z, g in TEMAS.items():
        barrido.TEMAS = {z: g}
        ops[z] = barrido.opciones("")
    if "--listar" in sys.argv:
        for z in ops:
            for o in ops[z]:
                print("%-6s %-40s %-46s %s%d  %g -> %g" % (z, o["sec"][:40], o["texto"][:46], "xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"]))
        return print({z: len(v) for z, v in ops.items()})
    sal, q = a[0], {"jugador": a[1]} if len(a) > 1 else {}
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    marca, n = time.strftime("%H%M%S"), 0

    def saca():
        nonlocal n
        for intento in (0, 1, 2):   # una foto a veces llega cortada
            n += 1
            try:
                im = Image.open(io.BytesIO(foto("%s_z%03d" % (marca, n))))
                return im.convert("RGB")
            except OSError:
                if intento == 2:
                    raise
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for z, (giro, half, lift) in CAMARA.items():
            for alto in (5, 20, 35):
                e = json.loads(mandar("/api/cara", yaw=giro, pitch=alto, half=half, lift=lift, **q))
                esperar(60)
                y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
                if not e.get("ok") or y > 0.25:
                    break
            print(z, "altura %.2f" % y, flush=True)
            mandar("/api/bypass", on=1)
            esperar(24)
            im = saca()
            mandar("/api/bypass", on=0)
            im.save(os.path.join(sal, z + "_original.jpg"), quality=94)
            orig = lin(im, z)
            esperar(60)   # la exposicion vuelve a asentarse
            base, filas, t0 = None, [], time.time()
            for k, o in enumerate(ops[z]):
                if k % 8 == 0:
                    esperar(20)
                    im = saca()
                    nueva = lin(im, z)
                    if base is None:
                        im.save(os.path.join(sal, z + "_mod.jpg"), quality=94)
                        print("  original", {p: ["%.3f" % x for x in v] for p, v in orig.items()}, "\n  mod     ", {p: ["%.3f" % x for x in v] for p, v in nueva.items()}, flush=True)
                    base = nueva
                    print("  %d/%d base mal %.2f  %.0f s" % (k, len(ops[z]), mal(z, base, orig), time.time() - t0), flush=True)
                try:
                    mandar("/api/set", "%d %d %g" % (o["i"], o["c"], o["nuevo"]))
                    esperar(20)
                    im = saca()
                    m = lin(im, z)
                    filas.append((mal(z, m, orig) - mal(z, base, orig), o, m, im))
                except (RuntimeError, OSError) as x:
                    print("  NO SE PUDO", o["sec"], o["texto"], x, flush=True)
                finally:
                    mandar("/api/set", "%d %d %g" % (o["i"], o["c"], o["viejo"]))
                esperar(6)
                filas.sort(key=lambda f: f[0])
                filas[12:] = [f[:3] + (None,) for f in filas[12:]]   # solo quedan en memoria las 12 mejores fotos
            with open(os.path.join(sal, z + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["acerca", "seccion", "opcion", "fila", "valor", "probado"] + [p + "_" + c for p in PARCHE[z] for c in "rgb"])
                for d, o, m, _ in filas:
                    w.writerow(["%.3f" % d, o["sec"], o["texto"], "xyzw"[o["c"]] + str(o["i"]), "%g" % o["viejo"], "%g" % o["nuevo"]] + ["%.4f" % v for p in PARCHE[z] for v in m[p]])
            for j, (d, o, m, im) in enumerate(filas[:12]):
                im.save(os.path.join(sal, "%s_%02d_%s%d_%g.jpg" % (z, j, "xyzw"[o["c"]], o["i"], o["nuevo"])), quality=92)
            for d, o, m, _ in filas[:20]:
                print("  %+.3f  %s%d %g -> %g  %s | %s" % (d, "xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"], o["sec"], o["texto"]), {p: ["%.3f" % x for x in v] for p, v in m.items()}, flush=True)
    finally:
        mandar("/api/bypass", on=0)
        volver = {(o["i"], o["c"]): o["viejo"] for v in ops.values() for o in v}
        L = ["%d %d %g" % (i, c, v) for (i, c), v in volver.items()] + ["344 2 %g" % float(live[344][2] or 1), "344 0 %g" % float(live[344][0] or 0), "346 0 %g" % float(live[346][0] or 0)]
        for k in range(0, len(L), 40):
            mandar("/api/set", "\n".join(L[k:k + 40]))
        mandar("/api/prueba", on=0)
    print("LISTO")


if __name__ == "__main__":
    main()
