# RENDER META DE MESSI (24/12 tc7k1c): la remera del juego (pocos poligonos) cae como tela de verdad sobre el cuerpo y queda con pliegues.
# blender -b --factory-startup -P ropa_sim.py -- datos=C:\ruta\datos [cuadros=70] [sobra=0] [peso=0.2] [doblez=0.8] [cintura=0.018] [sosten=0.01] [hombro=0.5] [calidad=8] [salida=ropa_sim.npz]
import os
import sys
import time

import bpy
import bmesh  # noqa: E402  (como modulo de Python, bpy va antes)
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
# triangulos de ~10 mm; con partir=2 (5 mm) las costuras quedaban en escalera y tardaba 7 veces mas
for i in range(int(A.get("partir", 1))):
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
# el cuerpo que la sostiene: un torso liso de una sola pieza. Pegado en los hombros y el cuello, cada vez mas flaco hacia la cintura, y sin los pliegues modelados.
# Con el cuerpo pegado en todos lados la tela no tenia donde colgar y se arrugaba en la costura de la manga (Agustin 24/12: "pliegues raros que no deberian estar")
cu = me.copy()
bm = bmesh.new()
bm.from_mesh(cu)
s0 = float(A.get("hueco", 0.005))
s1 = float(A.get("cintura", 0.018))
ba = np.clip((1.47 - co[:, 2]) / 0.30, 0, 1)
hu = s0 + (s1 - s0) * ba * ba * (3 - 2 * ba)
Pc = co - no * hu[:, None]
bm.verts.ensure_lookup_table()
for v, q in zip(bm.verts, Pc):
    v.co = q
# el cuerpo sigue mas alla del ruedo y de los punos (cadera y brazos): cortado justo en el borde, la tela se enganchaba y se enrollaba ahi
bor = [x for x in bm.edges if x.is_boundary]
borde = sorted({v.index for x in bor for v in x.verts})
ve = {v: [] for x in bor for v in x.verts}
for x in bor:
    ve[x.verts[0]].append(x.verts[1])
    ve[x.verts[1]].append(x.verts[0])
sin = set(ve)
while sin:
    pila, aro = [sin.pop()], []
    while pila:
        v = pila.pop()
        aro.append(v)
        for w_ in ve[v]:
            if w_ in sin:
                sin.discard(w_)
                pila.append(w_)
    ad = np.zeros(3)
    for v in aro:
        for x in v.link_edges:
            if not x.is_boundary:
                ad += np.array(v.co - x.other_vert(v).co)
    ad *= 0.012 / np.linalg.norm(ad)
    s_ = set(aro)
    es = [x for x in bor if x.verts[0] in s_]
    for paso in range(7):
        r = bmesh.ops.extrude_edge_only(bm, edges=es)["geom"]
        vs = [x for x in r if isinstance(x, bmesh.types.BMVert)]
        es = [x for x in r if isinstance(x, bmesh.types.BMEdge)]
        bmesh.ops.translate(bm, verts=vs, vec=[float(x) for x in ad])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.verts.index_update()
bm.to_mesh(cu)
Pc = np.array([v.co[:] for v in bm.verts])
ed = np.array([[x.verts[0].index, x.verts[1].index] for x in bm.edges])
gr = np.bincount(ed.ravel(), minlength=len(Pc)).astype(np.float64)[:, None]
bo = np.zeros(len(Pc), bool)
for x in bm.edges:
    if x.is_boundary:
        bo[[v.index for v in x.verts]] = True
bm.free()
for i in range(int(A.get("suavizar", 30))):              # alisado que no achica (Taubin): borra arrugas y facetas, deja el volumen
    for l in (0.6, -0.62):
        a = np.stack([np.bincount(ed[:, 0], Pc[ed[:, 1], k], len(Pc)) + np.bincount(ed[:, 1], Pc[ed[:, 0], k], len(Pc)) for k in range(3)], -1) / gr
        Pc = np.where(bo[:, None], Pc, Pc + l * (a - Pc))
cu.vertices.foreach_set("co", Pc.astype(np.float32).ravel())
cp = bpy.data.objects.new("cuerpo", cu)
sc.collection.objects.link(cp)
c = cp.modifiers.new("c", "COLLISION")
cp.collision.thickness_outer = 0.002
cp.collision.cloth_friction = 8
cp.collision.damping = 0.4
# cuello y costura de los hombros sostenidos; el resto cae
p = np.empty(len(me.vertices), np.float32)
me.attributes["pieza"].data.foreach_get("value", p)
g = ob.vertex_groups.new(name="fijo")
w = np.clip((p - 1.2) / 0.6, 0, 1)
# sosten suave hacia su lugar: firme arriba de los hombros, flojo en el pecho y el ruedo. Sin esto los hombros y las mangas se fruncian
alto = np.clip((co[:, 2] - 1.28) / 0.16, 0, 1)
w = np.maximum(w, float(A.get("sosten", 0.01)) + float(A.get("hombro", 0.5)) * alto**2)
# ruedo y punos: dobladillo de dos capas, mas duro que el resto
from mathutils import kdtree  # noqa: E402

kd = kdtree.KDTree(len(borde))
for i in borde:
    kd.insert(co[i], i)
kd.balance()
dz = np.array([kd.find(x)[2] for x in co])
cc_ = np.flatnonzero(p > 1.5)
kc = kdtree.KDTree(len(cc_))
for i in cc_:
    kc.insert(co[i], int(i))
kc.balance()
dc = np.array([kc.find(x)[2] for x in co])
sua = lambda x: x * x * (3 - 2 * x)  # noqa: E731
w = np.maximum(w, sua(np.clip((0.045 - dc) / 0.040, 0, 1)))                    # alrededor del cuello la tela sigue al cuello: si no, se hundia en las puntas del escote
puno = np.abs(co[:, 0]) > 0.24
w = np.maximum(w, np.where(puno, sua(np.clip((0.050 - dz) / 0.035, 0, 1)), float(A.get("ruedo", 0.9)) * sua(np.clip((0.040 - dz) / 0.030, 0, 1))))      # el puno tiene la tela doblada para adentro: suelto se hacia un bollo
for i in np.flatnonzero(w > 0.02):
    g.add([int(i)], float(w[i]), "REPLACE")
g2 = ob.vertex_groups.new(name="dobladillo")
for i in np.flatnonzero(dz < 0.03):
    g2.add([int(i)], float(np.clip((0.03 - dz[i]) / 0.012, 0, 1)), "REPLACE")
m = ob.modifiers.new("tela", "CLOTH")
q = m.settings
q.quality = int(A.get("calidad", 8))
q.mass = float(A.get("peso", 0.2)) * 8237 / len(co)            # antes 0.0065: no pesaba nada y los pliegues salian solo de la tela de mas
q.air_damping = 1.0
q.tension_stiffness = q.compression_stiffness = 12
q.shear_stiffness = 6
q.bending_stiffness = float(A.get("doblez", 0.8))      # tejido de punto: dobla ancho, no en arruguitas
q.vertex_group_bending = "dobladillo"
q.bending_stiffness_max = float(A.get("dobladillo", 12))
q.tension_damping = q.compression_damping = 5
q.bending_damping = 0.5
q.vertex_group_mass = "fijo"
q.pin_stiffness = 1
q.shrink_min = q.shrink_max = -float(A.get("sobra", 0.0))       # tela de mas pareja: 0. Con 0.025 se arrugaba donde tiene que estar tirante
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
s.levels = s.render_levels = 2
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
np.savez_compressed(os.path.join(D, A.get("salida", "ropa_sim.npz")), V=b2g(P[lv[L[i]]]), N=b2g(Nn[lv[L[i]]]), U=u[L[i]], F=inv.reshape(-1, 3).astype(np.int32))
b = b2g(P)
print("LISTO %.0f s; alto de la tela %.3f a %.3f, ancho %.3f a %.3f, fondo %.3f a %.3f" % (time.time() - t0, b[:, 1].min(), b[:, 1].max(), b[:, 0].min(), b[:, 0].max(), b[:, 2].min(), b[:, 2].max()))
