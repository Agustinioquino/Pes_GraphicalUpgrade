"""LUZ DE CINE (24/12 tc7k1c, Agustin: "nuevas implementaciones") paso 2: cuanta luz sale de cada punto de la piel segun de donde viene el sol.
Blender (Cycles, piel por paseo al azar) ilumina la cara desde muchas direcciones con un sol de fuerza 1 y hornea en las UV de la cara.
Esas fotos se resumen en 9 numeros por punto y color (armonicos esfericos de orden 2), que el juego puede mezclar con el sol y el cielo de
cada cuadro. Trae lo que hoy falta: luz que cruza orejas, nariz y labios, sombra blanda propia y rebote entre partes de la cara.

  blender -b --factory-startup -P hornear_luz_blender.py -- cara.npz carpeta [res 512] [direcciones 48] [muestras 64]

Los ejes son los del modelo del juego (Y arriba, Z hacia adelante). Sale: luz_sh.npz, luz_info.txt y hojas para mirar.
Prueba de calibrado: una placa plana de la misma piel, de frente al sol, tiene que dar cerca de 1."""
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

RADIO_MM = (1.82, 1.02, 0.65)       # camino libre medido en piel (Weyrich 2006: 0.551 / 0.979 / 1.550 por mm)
PIEL = (0.60, 0.38, 0.29)           # color medio; se divide al final: queda solo la luz


def fibonacci(n):
    k = np.arange(n) + 0.5
    y = 1 - 2 * k / n
    r = np.sqrt(1 - y * y)
    a = k * 2.39996323
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


def base_sh(d, orden=2):
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    b = [0.282095 * np.ones_like(x), 0.488603 * y, 0.488603 * z, 0.488603 * x]
    if orden >= 2:
        b += [1.092548 * x * y, 1.092548 * y * z, 0.315392 * (3 * z * z - 1), 1.092548 * x * z, 0.546274 * (x * x - y * y)]
    return np.stack(b, -1)


def material():
    m = bpy.data.materials.new("piel")
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.subsurface_method = "RANDOM_WALK_SKIN"
    p.inputs["Base Color"].default_value = (*PIEL, 1)
    p.inputs["Subsurface Weight"].default_value = 1.0
    p.inputs["Subsurface Radius"].default_value = RADIO_MM
    p.inputs["Subsurface Scale"].default_value = 0.001
    p.inputs["Specular IOR Level"].default_value = 0.0       # el brillo lo pone el juego
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    m.node_tree.nodes.active = t
    return m, t


def objeto(nombre, P, F, U=None, mat=None, cerrar=False):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(P.tolist(), [], F.tolist())
    if U is not None:
        uv = me.uv_layers.new(name="UV")
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        uv.data.foreach_set("uv", np.stack([U[li, 0], 1 - U[li, 1]], 1).astype(np.float32).ravel())   # la V del juego va hacia abajo
    if cerrar:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        antes = len(bm.faces)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)   # ojos, boca, cuello y nuca: detras hay cuerpo, no aire
        bm.faces.ensure_lookup_table()
        nuevas = bm.faces[antes:]
        capa = bm.loops.layers.uv.active
        for f in nuevas:
            for l in f.loops:
                l[capa].uv = (0, 0)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        print("cerrado: %d tapas, %d bordes abiertos" % (len(nuevas), sum(e.is_boundary for e in bm.edges)), flush=True)
        bm.to_mesh(me)
        bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if mat:
        me.materials.append(mat)
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def placa():
    r = bpy.context.scene.render
    pr = bpy.context.preferences.addons["cycles"].preferences
    bpy.context.scene.cycles.device = "CPU"
    for t in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = t
        except TypeError:
            continue
        pr.get_devices()
        if any(d.type == t for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == t
            bpy.context.scene.cycles.device = "GPU"
            return t
    r.threads_mode = "AUTO"
    return "CPU"


def hornear(o, img):
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT", "COLOR"}, margin=0, use_clear=True)
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)[::-1, :, :3] / np.array(PIEL, np.float32)      # [::-1]: fila 0 arriba, como en la textura


def guardar(ruta, a):
    a = np.clip(a, 0, 1) ** (1 / 2.2)
    h, w = a.shape[:2]
    i = bpy.data.images.new("ver", w, h)
    i.pixels.foreach_set(np.concatenate([a[::-1], np.ones((h, w, 1))], 2).astype(np.float32).ravel())
    i.filepath_raw, i.file_format = ruta, "PNG"
    i.save()
    bpy.data.images.remove(i)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    d, sal = np.load(a[0]), a[1]
    res, ndir, nm = [int(a[i]) if len(a) > i else v for i, v in ((2, 512), (3, 48), (4, 64))]
    os.makedirs(sal, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    disp = placa()
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = nm, False, 8
    sc.world = bpy.data.worlds.new("negro")
    sc.world.use_nodes = True
    next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0.0
    mat, tex = material()
    img = bpy.data.images.new("horno", res, res, float_buffer=True, is_data=True)
    tex.image = img
    c = d["P"].mean(0)
    cara = objeto("cara", d["P"] - c, d["F"], d["U"], mat, cerrar=True)
    cara.cycles.shadow_terminator_offset = 0.15              # sin esto se ven los triangulos en el borde de la sombra
    cara.cycles.shadow_terminator_geometry_offset = 0.15
    if "HP" in d:
        objeto("pelo", d["HP"] - c, d["HF"])
    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy, sol.angle = np.pi, np.radians(0.53)
    so = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(so)
    # calibrado: placa de 20 cm, lejos, mirando a +Y
    q = np.array([[-.1, 5, -.1], [-.1, 5, .1], [.1, 5, .1], [.1, 5, -.1], [-.1, 4.9, -.1], [-.1, 4.9, .1], [.1, 4.9, .1], [.1, 4.9, -.1]], np.float32)
    fq = np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6], [0, 4, 5], [0, 5, 1], [1, 5, 6], [1, 6, 2], [2, 6, 7], [2, 7, 3], [3, 7, 4], [3, 4, 0]])
    uq = np.array([[0, 0], [0, 1], [1, 1], [1, 0]] + [[0, 0]] * 4, np.float32)
    pl = objeto("placa", q, fq, uq, mat)
    so.matrix_world = Matrix.Identity(4) @ Vector((0, 1, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    k = hornear(pl, img)[res // 3:2 * res // 3, res // 3:2 * res // 3].mean((0, 1))
    pl.hide_render = True
    info = ["placa: " + disp, "calibrado (tiene que dar cerca de 1): %s" % np.round(k, 3)]
    print("\n".join(info), flush=True)
    D = fibonacci(ndir)
    fotos, t0 = np.empty((ndir, res, res, 3), np.float16), time.time()
    for i, v in enumerate(D):
        so.matrix_world = Vector(v.tolist()).to_track_quat("Z", "Y").to_matrix().to_4x4()    # la luz SUN alumbra hacia su -Z: +Z mira al sol
        fotos[i] = hornear(cara, img)
        if i % 8 == 0:
            print("%d/%d  %.0f s" % (i + 1, ndir, time.time() - t0), flush=True)
    hay = fotos.max((0, 3)) > 1e-4
    X = fotos[:, hay].astype(np.float32)                      # direcciones x puntos x color
    B = base_sh(D)
    C = np.linalg.lstsq(B, X.reshape(ndir, -1), rcond=None)[0]
    for o, nb in ((1, 4), (2, 9)):
        r = X.reshape(ndir, -1) - B[:, :nb] @ np.linalg.lstsq(B[:, :nb], X.reshape(ndir, -1), rcond=None)[0]
        info.append("orden %d: error medio %.4f, p95 %.4f (luz de frente = 1)" % (o, np.abs(r).mean(), np.percentile(np.abs(r), 95)))
    info += ["puntos con piel: %d de %d" % (hay.sum(), res * res), "%d direcciones, %d muestras, %.0f s" % (ndir, nm, time.time() - t0)]
    sh = np.zeros((9, res, res, 3), np.float32)
    sh[:, hay] = C.reshape(9, -1, 3)
    np.savez_compressed(os.path.join(sal, "luz_sh.npz"), sh=sh.astype(np.float16), hay=hay, D=D, calibrado=k)
    for nombre, v in (("frente", (0, 0, 1)), ("costado", (1, 0, 0)), ("atras", (0, 0.3, -1)), ("arriba", (0, 1, 0))):
        v = np.array(v, float) / np.linalg.norm(v)
        j = int((D @ v).argmax())
        guardar(os.path.join(sal, "ver_%s.png" % nombre), np.concatenate([fotos[j].astype(np.float32), np.tensordot(base_sh(D[j]), sh, 1)], 1))
    with open(os.path.join(sal, "luz_info.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(info) + "\n")
    print("\n".join(info) + "\nLISTO", flush=True)


main()
