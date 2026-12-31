# RENDER META DE MESSI (24/12 tc7k1c) version 4: luz medida en canchas de verdad (Poly Haven, CC0: Orlando Stadium de Dimitrios Savva y Greg Zaal; Stadium 01 de Sergej Majboroda).
# python luz_estadio.py <carpeta con orlando_stadium.exr y stadium_01.exr en 4K> <carpeta de datos>
# Saca el disco del sol (escena.py lo vuelve a poner como sol de 0.53 grados, con la misma energia, para que la sombra tenga el borde real) y guarda en 2K.
import json
import os
import sys

import bpy
import numpy as np

LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def leer(p):
    im = bpy.data.images.load(p)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[:, :, :3]                       # fila 0 = abajo


def guardar(a, p):
    h, w = a.shape[:2]
    im = bpy.data.images.new("x", w, h, float_buffer=True)
    im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), np.float32)], -1).astype(np.float32).ravel())
    s = bpy.context.scene.render.image_settings
    s.file_format, s.color_depth, s.exr_codec, s.color_mode = "OPEN_EXR", "16", "ZIP", "RGB"
    im.save_render(p)
    bpy.data.images.remove(im)


if __name__ == "__main__":
    ent, sal = sys.argv[-2:]
    r = {}
    for n in ("orlando_stadium", "stadium_01"):
        a = leer(os.path.join(ent, n + ".exr"))
        h, w = a.shape[:2]
        el = ((np.arange(h) + 0.5) / h - 0.5) * np.pi
        az = np.pi * (1 - 2 * (np.arange(w) + 0.5) / w)        # misma cuenta que Cycles
        an = np.cos(el)[:, None] * (np.pi / h) * (2 * np.pi / w)
        L = a @ LUM
        md = float(np.median(L[el > 0.15]))
        tope = 60 * md
        s = L > tope
        q = dict(mediana=md)
        if (L * an)[s].sum() > 0.5:
            E = ((a - a * np.minimum(1, tope / np.maximum(L, 1e-6))[..., None]) * an[..., None])[s].sum(0)
            i = np.unravel_index(L.argmax(), L.shape)
            q.update(sol=[float(x) for x in E], azimut=float(az[i[1]]), alto=float(np.degrees(el[i[0]])))
        else:                                                  # el sol quedo recortado al capturar: se toma el centro de lo mas claro del cielo
            b = (L * (el[:, None] > 0.2)) ** 3
            q.update(azimut=float(np.arctan2((b * np.sin(az)).sum(), (b * np.cos(az)).sum())))
        a = a * np.minimum(1, tope / np.maximum(L, 1e-6))[..., None]
        a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
        L, el, an = a @ LUM, ((np.arange(h // 2) + 0.5) / (h // 2) - 0.5) * np.pi, None
        c = np.clip(np.sin(el), 0, None) * np.cos(el) * (np.pi / (h // 2)) * (2 * np.pi / (w // 2))
        q["cielo"] = [float(x) for x in (a * c[:, None, None]).sum((0, 1))]      # luz del cielo sobre el piso, sin sol
        guardar(a, os.path.join(sal, "luz_%s.exr" % n))
        r[n] = q
        print(n, q)
    json.dump(r, open(os.path.join(sal, "luz.json"), "w"), indent=1)
