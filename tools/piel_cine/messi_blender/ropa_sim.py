# RENDER META DE MESSI (24/12 tc7k1c): la remera del juego (pocos poligonos) cae como tela de verdad sobre el cuerpo y queda con pliegues.
# blender -b --factory-startup -P ropa_sim.py -- datos=C:\ruta\datos [cuadros=70] [sobra=0.025] [sosten=0.06] [hombro=0.45] [calidad=8]
import os
import sys
import time

import bmesh
import bpy
import numpy as np

A = dict(x.split("=", 1) for x in sys.argv[sys.argv.index("--") + 1:])
D = A["datos"]
CU = int(A.get("cuadros", 70))
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
Z = np.load(os.path.join(D, "messi.npz"))


def g2b(v):
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def b2g(v):
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


V, F, U, C, o = [], [], [], [], 0
for k, n in enumerate(("remera", "manga", "cuello")):
    V.append(Z[n + "_V"])
    F.append(Z[n + "_F"] + o)
    U.append(Z[n + "_U"])
    C.append(np.full(len(Z[n + "_V"]), k))
    o += len(V[-1])
V, F, U, C = map(np.concatenate, (V, F, U, C))
me = bpy.data.meshes.new("tela")
me.vertices.add(len(V))
me.vertices.foreach_set("co", g2b(V).astype(np.float32).ravel())
me.loops.add(F.size)
me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
me.polygons.add(len(F))
me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
me.update(calc_edges=True)
uv = me.uv_layers.new(name="UVMap")
uv.data.foreach_set("uv", U[F.ravel()].astype(np.float32).ravel())
at = me.attributes.new("pieza", "FLOAT", "POINT")
at.data.foreach_set("value", C.astype(np.float32))
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0006)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# triangulos parejos y chicos (~5 mm): la tela dobla fino
for i in range(int(A.get("partir", 2))):
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=0.6)
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("tela", me)
sc.collection.objects.link(ob)
print("tela", len(me.vertices), "vertices", len(me.polygons), "caras")
co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)

nn = np.empty(co.size, np.float32)
me.vertex_normals.foreach_get("vector", nn)
no = nn.reshape(-1, 3)
# hacia afuera del cuerpo
ce = np.array([0, 0, co[:, 2].mean()])
if ((co - ce) * no)[:, :2].sum() < 0:
    no = -no
    me.flip_normals()
# el cuerpo que la sostiene: la misma forma, metida para adentro y suavizada
cu = me.copy()
hu = float(A.get("hueco", 0.005))
cu.vertices.foreach_set("co", (co - no * hu).astype(np.float32).ravel())
cp = bpy.data.objects.new("cuerpo", cu)
sc.collection.objects.link(cp)
s = cp.modifiers.new("s", "SMOOTH")
s.factor, s.iterations = 0.5, int(A.get("suavizar", 4))      # con 12 el cuerpo se achicaba y la remera se encogia
c = cp.modifiers.new("c", "COLLISION")
cp.collision.thickness_outer = 0.002
cp.collision.cloth_friction = 12
cp.collision.damping = 0.4
# cuello y costura de los hombros sostenidos; el resto cae
p = np.empty(len(me.vertices), np.float32)
me.attributes["pieza"].data.foreach_get("value", p)
g = ob.vertex_groups.new(name="fijo")
w = np.clip((p - 1.2) / 0.6, 0, 1)
# sosten suave hacia su lugar: firme arriba de los hombros, flojo en el pecho y el ruedo. Sin esto los hombros y las mangas se fruncian
alto = np.clip((co[:, 2] - 1.28) / 0.16, 0, 1)
w = np.maximum(w, float(A.get("sosten", 0.06)) + float(A.get("hombro", 0.45)) * alto**2)
for i in np.flatnonzero(w > 0.02):
    g.add([int(i)], float(w[i]), "REPLACE")
m = ob.modifiers.new("tela", "CLOTH")
q = m.settings
q.quality = int(A.get("calidad", 8))
q.mass = 0.13 * 0.05            # poliester de 130 g/m2, por vertice de la escala de Blender
q.air_damping = 1.0
q.tension_stiffness = q.compression_stiffness = 12
q.shear_stiffness = 6
q.bending_stiffness = 0.06
q.tension_damping = q.compression_damping = 5
q.bending_damping = 0.5
q.vertex_group_mass = "fijo"
q.pin_stiffness = 1
q.shrink_min = -float(A.get("sobra", 0.025))       # tela de mas: de ahi salen los pliegues
q.shrink_max = -float(A.get("sobra", 0.025))
k = m.collision_settings
k.collision_quality = 4
k.distance_min = 0.0025
k.use_self_collision = True
k.self_distance_min = 0.0015
m.point_cache.frame_start, m.point_cache.frame_end = 1, CU
sc.frame_start, sc.frame_end = 1, CU
for f in range(1, CU + 1):
    sc.frame_set(f)
    if f % 10 == 0:
        print("cuadro", f, "%.0f s" % (time.time() - t0), flush=True)
s = ob.modifiers.new("fino", "SUBSURF")
s.levels = s.render_levels = 1
dg = bpy.context.evaluated_depsgraph_get()
e = ob.evaluated_get(dg).to_mesh()
e.calc_loop_triangles()
n = len(e.loop_triangles)
L = np.empty(n * 3, np.int32)
e.loop_triangles.foreach_get("loops", L)
lv = np.empty(len(e.loops), np.int32)
e.loops.foreach_get("vertex_index", lv)
P = np.empty(len(e.vertices) * 3, np.float32)
e.vertices.foreach_get("co", P)
P = P.reshape(-1, 3)
Nn = np.empty(P.size, np.float32)
e.vertex_normals.foreach_get("vector", Nn)
Nn = Nn.reshape(-1, 3)
u = np.empty(len(e.loops) * 2, np.float32)
e.uv_layers[0].data.foreach_get("uv", u)
u = u.reshape(-1, 2)
key = np.c_[lv[L], (u[L] * 1e5).round().astype(np.int64)]
_, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
np.savez_compressed(os.path.join(D, "ropa_sim.npz"), V=b2g(P[lv[L[i]]]), N=b2g(Nn[lv[L[i]]]), U=u[L[i]], F=inv.reshape(-1, 3).astype(np.int32))
b = b2g(P)
print("LISTO %.0f s; alto de la tela %.3f a %.3f, ancho %.3f a %.3f, fondo %.3f a %.3f" % (time.time() - t0, b[:, 1].min(), b[:, 1].max(), b[:, 0].min(), b[:, 0].max(), b[:, 2].min(), b[:, 2].max()))
