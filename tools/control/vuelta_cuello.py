"""Vuelta completa al cuello y la nuca (24/12, Agustin: "fijate en la nuca"): 8 angulos, cada uno con el mod, en original y con cada cambio a probar.

  python vuelta_cuello.py <carpeta> [--jugador <id>] [--otros 4]

Hace falta la repeticion en pausa y el menu cerrado. No guarda nada: todo vuelve al terminar. Sale una hoja por jugador (filas = prueba, columnas = angulo)."""
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from control import datos, esperar, filas, foto, mandar, pedir  # noqa: E402

PRUEBAS = [("mod", ""), ("original", "bypass"), ("union apagada x595=0", "x595=0"), ("union 4 cm", "x595=1,y595=4,z595=0,w595=0"), ("union 8 cm", "x595=1,y595=8,z595=0,w595=0"),
           ("union 15 cm", "x595=1,y595=15,z595=0,w595=0"), ("sin teselacion", "x357=0"), ("8 cm y sin teselacion", "x595=1,y595=8,z595=0,w595=0,x357=0"), ("cuadricula de textura", "x94=2")]
GIROS = [0, 45, 90, 135, 180, 225, 270, 315]


def main():
    from PIL import Image, ImageDraw
    a = sys.argv[1:]

    def arg(n, d=""):
        return a[a.index(n) + 1] if n in a else d
    sal = a[0]
    os.makedirs(sal, exist_ok=True)
    if datos()["menu"] == "1":
        sys.exit("Cerra el menu del mod (Insert) antes de probar.")
    live = json.loads(pedir("/api/params").decode("utf-8", "replace"))["live"]
    mandar("/api/cara", jugador="zzzz")   # nombre que no existe: el registro contesta con todos los que hay
    time.sleep(1)
    reg = [l for l in pedir("/api/log").decode("cp1252", "replace").splitlines() if "con dato:" in l]
    print(reg[-1] if reg else "sin lista de jugadores", flush=True)
    ids = []
    for x in re.findall(r"\b(\d{3,7})\b", reg[-1].split("con dato:")[1]) if reg else []:
        if x not in ids:
            ids.append(x)
    quien = [arg("--jugador")] + [x for x in ids if x != arg("--jugador")][:int(arg("--otros", "4"))]
    marca = time.strftime("%H%M%S")
    tocadas = {f[:2] for _, t in PRUEBAS for f in filas(t)}
    volver = "\n".join("%d %d %g" % (i, c, float(live[i][c] or 0)) for c, i in tocadas)
    mandar("/api/prueba", on=1)
    try:
        mandar("/api/set", "344 0 1\n346 0 1\n344 2 1")
        esperar(6)
        for q, id_ in enumerate(quien):
            pr = PRUEBAS if q == 0 else PRUEBAS[:2] + PRUEBAS[4:5]
            gi = GIROS if q == 0 else [0, 90, 180, 270]
            hoja = Image.new("RGB", (380 * len(gi), 300 * len(pr)), (20, 20, 20))
            d = ImageDraw.Draw(hoja)
            for k, g in enumerate(gi):
                for alto in (5, 20, 35):
                    e = json.loads(mandar("/api/cara", yaw=g, pitch=alto, half=0.17, lift=-0.13, **({"jugador": id_} if id_ else {})))
                    esperar(45)
                    y = json.loads(pedir("/api/cam").decode("utf-8", "replace"))["free"]["pos"][1]
                    if not e.get("ok") or y > 0.25:
                        break
                if not e.get("ok"):
                    print("no esta", id_, flush=True)
                    break
                print("jugador %s giro %d altura %.2f sigue=%s" % (id_ or "actual", g, y, datos()["sigue_cara"]), flush=True)
                for j, (n, t) in enumerate(pr):
                    if t == "bypass":
                        mandar("/api/bypass", on=1)
                    elif t:
                        mandar("/api/set", "\n".join("%d %d %g" % (i, c, v) for c, i, v in filas(t)))
                    esperar(20)
                    im = Image.open(io.BytesIO(foto("%s_%d_%d_%d" % (marca, q, k, j)))).convert("RGB")
                    mandar("/api/bypass", on=0)
                    mandar("/api/set", volver)
                    im.save(os.path.join(sal, "%s_g%03d_%d.jpg" % (id_ or "actual", g, j)), quality=93)
                    w, h = im.size
                    r = im.crop((w // 2 - int(h * .6), 0, w // 2 + int(h * .6), h)).resize((380, 300))
                    hoja.paste(r, (380 * k, 300 * j))
                    d.text((380 * k + 5, 300 * j + 5), "%s | giro %d" % (n, g), fill="yellow")
            hoja.save(os.path.join(sal, "hoja_%s.jpg" % (id_ or "actual")), quality=88)
    finally:
        mandar("/api/bypass", on=0)
        mandar("/api/set", volver + "\n344 2 %g\n344 0 %g\n346 0 %g" % (float(live[344][2] or 1), float(live[344][0] or 0), float(live[346][0] or 0)))
        mandar("/api/prueba", on=0)
    print("LISTO", len(quien), "jugadores")


if __name__ == "__main__":
    main()
