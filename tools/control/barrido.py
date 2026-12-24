"""Prueba de TODAS las opciones del menu Insert que tocan piel, sombras de la cara, torso y teselacion, una por foto, sobre el mismo jugador (24/12).
Lee las opciones del menu del juego abierto, asi no queda ninguna afuera, y ordena por cuanto cambia la cara contra las fotos de base.

  python barrido.py <carpeta> [--jugador <nombre o id>] [--giro 15] [--listar] [--solo piel,sombra,luz,torso,tesela]

El torso se mira con la camara mas abierta (cuello, hombros y pecho); lo demas de cara.
Hace falta: repeticion en pausa (o Editar), menu del mod cerrado, y Pillow. No guarda nada: cada valor vuelve al terminar cada foto y todos al final.
Sale: una foto por opcion, tabla.csv, cambian.jpg (las que mas cambian, al lado de su base) y sin_efecto.txt (las que no hacen nada)."""
import csv
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, foto, mandar, pedir  # noqa: E402

TEMAS = {
    "piel": "PielV41 CarasAuto SkinTone SkinTonePlayer SkinV5 BodySkin SkinAmbient FaceTex SkinSpecPhys SSSS SkinTrans SkinMicro FaceGen Lips Blush CaraGTA "
            "FinoPielBrillo FinoPielSss SweatZones Sweat2 VelloCerca Wrinkles FaceLOD",
    "sombra": "ShadowPhys MicroShadow FlatLight ShadowFilter ShadowDef Contact HeadShadow CharShadow Rayos SombraContacto Capsulas KitShadowBias FinoSombras "
              "GTAONear GTAO OclNueva OclMotor Interruptores",
    "torso": "SkinReal TonoCuerpo Collar TorsoArms TorsoOriginal BrazoManga CamisetaInterior Muscle MuscleAlive MuscleTexture MuscleVariants MuscleTorso MuscleArms",
    "tesela": "FaceTess",
    "luz": "RayosLuz EstadioRayos SkyLight SkySH SkyVis AmbJugador StCache GlobalLight Rim LightCal ExpStab",
}
NO = re.compile(r"pasto|grass|c[eé]sped|hojas|miles|tri[aá]ngulos? |tope de|carteles|polvo|franjas|calcul|milisegundos|\bms\b|campo \(|bit del|\blog\b|resoluci|memoria|pierna|muslo|medias|al abrir|manos|dedos", re.I)
SUBE_NO = re.compile(r"densidad|factor|distancia|rayos por|muestras|pasos", re.I)   # estas solo se prueban para abajo: subirlas carga la placa


def opciones(solo):
    menu, live = json.loads(pedir("/api/menu").decode("utf-8", "replace")), json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    out, ya = [], set()
    quiero = {n: t for t, l in TEMAS.items() if not solo or t in solo.split(",") for n in l.split()}

    def suma(tema, sec, texto, i, c, v):
        if i < 0 or (i, c) in ya or NO.search(texto):
            return
        viejo = float(live[i][c] or 0)
        for x in v(viejo) if callable(v) else v:
            if abs(x - viejo) > 1e-4:
                out.append({"tema": tema, "sec": sec, "texto": texto, "i": i, "c": c, "viejo": viejo, "nuevo": x})
        ya.add((i, c))
    clave = {re.sub("^Menu", "", g["id"]): g for g in menu["groups"]}   # el panel da el id sin "Menu"; se aceptan los dos
    faltan = [n for n in quiero if n not in clave]
    if faltan:
        print("grupos que este menu no tiene:", " ".join(faltan))
    if quiero and len(faltan) == len(quiero):
        sys.exit("Ningun grupo coincide: /api/menu cambio los nombres.")
    for n, g in clave.items():
        t = quiero.get(n)
        if not t:
            continue
        i, c = g["t"]
        suma(t, g["title"], "PRENDER / APAGAR", i, c, lambda a: [0.0 if a > 0.5 else 1.0])
        for s in g["sliders"]:
            if "ext" in s:
                continue
            if s.get("options"):
                vals = s.get("optVals") or list(range(len(s["options"])))
                t2 = "torso" if t == "tesela" and re.search("cuerpo|brazos", s["label"], re.I) else t
                suma(t2, g["title"], s["label"], s["i"], s["c"], [float(x) for x in vals][:4])
            else:   # el extremo mas lejano del valor de ahora
                t2 = "torso" if t == "tesela" and re.search("cuerpo|brazos", s["label"], re.I) else t
                suma(t2, g["title"], s["label"], s["i"], s["c"], lambda a, s=s: [float(s["lo"]) if a - s["lo"] >= s["hi"] - a or SUBE_NO.search(s["label"]) else float(s["hi"])])
    out.sort(key=lambda o: o["tema"] == "torso")   # el torso al final: cambia la camara una sola vez
    return out


def main():
    a = sys.argv[1:]

    def arg(n, d=""):
        return a[a.index(n) + 1] if n in a else d
    ops = opciones(arg("--solo"))
    if "--listar" in a:
        for o in ops:
            print("%-7s %-46s %-46s %s%d  %g -> %g" % (o["tema"], o["sec"][:46], o["texto"][:46], "xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"]))
        return print(len(ops), "pruebas")
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat
    import io
    sal, jug = a[0], arg("--jugador")
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    marca = time.strftime("%H%M%S")

    def saca(n, nombre):
        im = Image.open(io.BytesIO(foto("%s_%03d" % (marca, n)))).convert("RGB")
        im.save(os.path.join(sal, "%03d_%s.jpg" % (n, re.sub(r"[^A-Za-z0-9_-]+", "_", nombre)[:60])), quality=92)
        w, h = im.size
        return im.crop((w // 2 - int(h * .30), int(h * .14), w // 2 + int(h * .30), int(h * .86)))   # la cara

    def media(im):
        return ImageStat.Stat(im).mean

    def grano(im):   # relieve fino / brillo
        g = im.convert("L")
        return media(ImageChops.difference(g, g.filter(ImageFilter.GaussianBlur(3))))[0] / max(media(g)[0], 1)

    def dif(x, y):
        return sum(media(ImageChops.difference(x, y))) / 3
    mandar("/api/bypass", on=0)
    mandar("/api/prueba", on=1)
    filas_, bases, origs, corte, t0 = [], [], {}, [], time.time()
    try:
        zoom = float(json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"][344][2] or 0)
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")   # sin teleobjetivo: con zoom la camara se va a 20 m
        esperar(6)
        q = {"jugador": jug} if jug else {}

        def camara(torso):
            for alto in (0, 10, 20, 30, 45, 60):   # con el jugador mirando al piso, "de frente" cae debajo del pasto: se sube hasta salir
                e = json.loads(mandar("/api/cara", yaw=float(arg("--giro", "15")), pitch=alto, half=0.42 if torso else 0.16, lift=-0.28 if torso else 0, **q))
                if not e.get("ok"):
                    sys.exit(e.get("error"))
                esperar(60)
                if datos()["sigue_cara"] != "1":
                    sys.exit("la camara no encontro la cara")
                y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
                print("camara: subida %d grados, altura %.2f m" % (alto, y), flush=True)
                if y > 0.25:
                    return
            sys.exit("la camara queda debajo del pasto")
        torso = ops[0]["tema"] == "torso"
        camara(torso)
        n = 0

        def base():
            nonlocal n
            esperar(24)
            bases.append(saca(n, "base"))
            n += 1
        def original():
            nonlocal n
            base()
            mandar("/api/bypass", on=1)
            esperar(24)
            origs[torso] = saca(n, "original")
            n += 1
            mandar("/api/bypass", on=0)
            base()
        original()
        for k, o in enumerate(ops):
            if (o["tema"] == "torso") != torso:
                torso = True
                camara(True)
                corte.append(len(bases) - 1)
                original()
            try:
                mandar("/api/set", "%d %d %g" % (o["i"], o["c"], o["nuevo"]))
                esperar(24)
                im = saca(n, "%s%d_%g_%s" % ("xyzw"[o["c"]], o["i"], o["nuevo"], o["sec"]))
            except (RuntimeError, OSError) as e:
                print("NO SE PUDO", o["sec"], "|", o["texto"], e, flush=True)
                im = None
            mandar("/api/set", "%d %d %g" % (o["i"], o["c"], o["viejo"]))
            if im:
                o.update(n=n, im=im, b=len(bases) - 1, orig=origs[torso])
                n += 1
                filas_.append(o)
            if k % 10 == 9:
                base()
                d = datos()
                print("%d/%d, ruido %.2f, %.0f s, VRAM %s de %s" % (k + 1, len(ops), dif(bases[-1], bases[-2]), time.time() - t0, d.get("vram_mb"), d.get("vram_tope_mb")), flush=True)
                if d["error_shader"]:
                    print("ERROR DE SHADER", d["error_shader"][:3], flush=True)
                if float(d.get("vram_mb") or 0) > 0.97 * float(d.get("vram_tope_mb") or 1e9):
                    print("PARO: la memoria de la placa esta al limite", flush=True)
                    break
        base()
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", "344 2 %g" % (zoom or 1))
        mandar("/api/prueba", on=0)
    ruido = sorted(dif(bases[i], bases[i + 1]) for i in range(len(bases) - 1) if i not in corte)
    piso = ruido[len(ruido) // 2]
    for o in filas_:
        orig, b0, b1 = o["orig"], bases[o["b"]], bases[o["b"] if o["b"] in corte else min(o["b"] + 1, len(bases) - 1)]
        b = b0 if dif(o["im"], b0) <= dif(o["im"], b1) else b1
        m, mb = media(o["im"]), media(b)
        o.update(base=b, cambia=dif(o["im"], b), luz=sum(m) / sum(mb) - 1, rojo=(m[0] / max(m[1], 1)) / (mb[0] / max(mb[1], 1)) - 1, grano=grano(o["im"]) / max(grano(b), 1e-6) - 1,
                 lejos=dif(o["im"], orig) - dif(b, orig))
    filas_.sort(key=lambda o: -o["cambia"])
    with open(os.path.join(sal, "tabla.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["foto", "tema", "seccion", "opcion", "fila", "valor", "probado", "cambia_0_255", "luz_%", "rojo_%", "grano_%", "distancia_al_original"])
        for o in filas_:
            w.writerow(["%03d" % o["n"], o["tema"], o["sec"], o["texto"], "xyzw"[o["c"]] + str(o["i"]), "%g" % o["viejo"], "%g" % o["nuevo"], "%.2f" % o["cambia"],
                        "%.1f" % (100 * o["luz"]), "%.1f" % (100 * o["rojo"]), "%.1f" % (100 * o["grano"]), "%.2f" % o["lejos"]])
    nada = [o for o in filas_ if o["cambia"] < max(1.3 * piso, piso + 0.15)]
    with open(os.path.join(sal, "sin_efecto.txt"), "w", encoding="utf-8") as f:
        f.write("ruido entre fotos iguales: %.2f (de 255)\n" % piso + "\n".join("%s%d %g -> %g  %s | %s  (%.2f)" % ("xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"], o["sec"], o["texto"], o["cambia"]) for o in nada))
    top, orig = filas_[:35], filas_[0]["orig"] if len(origs) == 1 else origs[False]
    tw, th = 220, 264
    hoja = Image.new("RGB", (tw * 2 * 4 + 40, (th + 34) * ((len(top) + 1) // 4 + 1)), (20, 20, 20))
    dib = ImageDraw.Draw(hoja)

    def pega(k, x, y, t):
        xx, yy = k % 4 * (tw * 2 + 10), k // 4 * (th + 34)
        hoja.paste(x.resize((tw, th)), (xx, yy + 32))
        hoja.paste(y.resize((tw, th)), (xx + tw, yy + 32))
        dib.text((xx + 3, yy + 3), t, fill="white")
    pega(0, bases[0], orig, "con el mod | original")
    for k, o in enumerate(top):
        pega(k + 1, o["base"], o["im"], ("%s%d %g -> %g  cambia %.1f\n%s | %s" % ("xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"], o["cambia"], o["sec"][:34], o["texto"][:34])).encode("latin-1", "replace").decode("latin-1"))
    hoja.save(os.path.join(sal, "cambian.jpg"), quality=90)
    g, go = grano(bases[0]), grano(orig)
    print("grano de la piel: con el mod %.2f %%, original %.2f %%; color medio mod %s, original %s" % (100 * g, 100 * go, [round(x) for x in media(bases[0])], [round(x) for x in media(orig)]))
    print("LISTO: %d opciones en %.0f s, ruido %.2f, %d sin efecto" % (len(filas_), time.time() - t0, piso, len(nada)))
    for o in filas_[:60]:
        print("%03d %s%d %g->%g cambia %.2f luz %+.1f%% rojo %+.1f%% grano %+.1f%% al original %+.2f | %s | %s" % (o["n"], "xyzw"[o["c"]], o["i"], o["viejo"], o["nuevo"], o["cambia"], 100 * o["luz"], 100 * o["rojo"], 100 * o["grano"], o["lejos"], o["sec"], o["texto"]))


if __name__ == "__main__":
    main()
