# PES21 FX (03/12) - UN SOLO MODELO: torso + brazos en un mismo archivo, con la linea de la manga COMPARTIDA.
# Agustin: "rehacer por codigo la union de los brazos con torso ... para que todo sea un mismo modelo"; "que este modelo sea un
# modelo extra cargado para que no se interponga con los body models o las distintas opciones de vestimenta".
#   - Parte de un cuerpo_X_N.fmdl (pieza extra que carga CuerpoPropio.lua) y le AGREGA la malla de la piel de arm.fmdl (malla 0:
#     los dos brazos; la capa de barro, malla 1, no va), con sus huesos (los 12 que el cuerpo no tiene), su grupo de huesos y un
#     material propio arm_mat (pes_3ddf_skin_occ, el mismo del torso) con arm_N_bsm / arm_nrm / arm_srm / arm_trm.
#   - Los vertices del brazo conservan numero, UV y pesos (tatuajes de cada cara intactos). Los 26 + 26 vertices de la boca de la
#     manga ya coinciden uno a uno con los del torso (posicion y pesos, medido): aca se les da ADEMAS la misma normal, calculada
#     sobre la superficie unida (torso + brazo soldados), que se funde con la normal de Konami del brazo en los primeros cm.
#   - Con una forma nueva del torso (npz de forma_base.py, tamano real) escribe tambien posicion / normal / tangente del torso.
# Uso: python3 unir_brazos.py <cuerpo.fmdl> <arm.fmdl> <forma.npz | -> <salida.fmdl> <tono 1..6> [cm de fundido de la normal = 3] [cm de franja de la union limpia = 4.5; 0 = no mover]
import sys, os, struct, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", ".."), os.path.join(HERE, "..", "modelado")]
from fmdl import Fmdl, meshes
from fmdl_edit import FmdlEdit, A16

CARPETA = "/Assets/pes16/model/character/common/sourceimages/"

def _half4(a):
    a = np.asarray(a, np.float32)
    if a.shape[1] == 3: a = np.concatenate([a, np.zeros((len(a), 1), np.float32)], 1)
    return a.astype(np.float16)

def _formato(e, k):
    """(offset de posiciones en el buffer 0, offset del flujo en el buffer 1, paso del flujo) de la malla k"""
    idx, = struct.unpack_from("<H", e.b0[3], 0x30 * k + 8)
    nmf, nvf, _, _, fmf, fvf = struct.unpack_from("<BBBBHH", e.b0[9], 8 * idx)
    mf = [struct.unpack_from("<BBBBI", e.b0[10], 8 * (fmf + j)) for j in range(nmf)]
    assert mf[0][0] == 0 and mf[0][2] == 12 and mf[1][0] == 1, "formato de malla no previsto"
    return mf[0][4], mf[1][4], mf[1][2]

def _bufs(e): return [list(struct.unpack_from("<IIII", e.b0[14], 16 * i)) for i in range(e.cnt(14))]

def _escribir_geom(e, k, nvert, pos=None, nrm=None, tan=None):
    b = _bufs(e); po, so, paso = _formato(e, k); d = e.b1[2]
    if pos is not None: o = b[0][2] + po; d[o:o + 12 * nvert] = np.asarray(pos, np.float32).tobytes()
    if nrm is not None or tan is not None:
        o = b[1][2] + so; a = np.frombuffer(bytes(d[o:o + paso * nvert]), np.uint8).reshape(nvert, paso).copy()
        if nrm is not None: a[:, 0:8] = _half4(nrm).view(np.uint8).reshape(nvert, 8)
        if tan is not None: a[:, 8:16] = _half4(tan).view(np.uint8).reshape(nvert, 8)
        d[o:o + paso * nvert] = a.tobytes()

def _normales(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-20)

def _orto(T, N):
    t = T[:, :3] - N * (T[:, :3] * N).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    return np.concatenate([t, T[:, 3:4]], 1)

def unir(cuerpo, arm, forma, salida, tono, fundido_cm=3.0, franja_cm=4.5, log=print):
    e = FmdlEdit(cuerpo); A = FmdlEdit(arm); fa = Fmdl(arm); fc = Fmdl(cuerpo)
    GEOM = os.environ.get("ARM_GEOM")   # (06/12) geometria de otro arm.fmdl con los mismos huesos y formato (el de arm da huesos, grupo y material)
    if GEOM:
        import types; sys.modules.setdefault("make_fpk_sin_short", types.SimpleNamespace(entries=None)); sys.path.insert(0, "/home/user/w/tools")
        from subdividir_publico import read_mesh
        fg = Fmdl(GEOM); assert [b["name"] for b in fg.bones] == [b["name"] for b in fa.bones]
        assert [fg.bones[j]["name"] for j in fg.groups[meshes(fg)[0]["group"]]] == [fa.bones[j]["name"] for j in fa.groups[meshes(fa)[0]["group"]]]
        Mg = read_mesh(fg, 0); assert [s_["stride"] for s_ in Mg["streams"]] == [12, 28]
        fa = fg
    Mc = meshes(fc); ma = meshes(fa)[0]; csA = A.cadenas()
    if os.environ.get("TAN_DE"):   # (06/12) tangentes del torso del cuerpo_u instalado (el cuerpo_a de partida trae otras)
        Mt_ = meshes(Fmdl(os.environ["TAN_DE"]))
        for k_ in (1, 2, 3): assert np.array_equal(Mt_[k_]["uv"], Mc[k_]["uv"]); Mc[k_]["tan"] = Mt_[k_]["tan"]
    assert e.instancias()[1] == "torso_mat" and A.instancias()[0] == "arm_mat" and len(Mc) == 4
    nc = [m["nvert"] for m in Mc]; na = ma["nvert"]
    # ---------------- superficie unida: torso (forma nueva si viene) + brazo, soldados por posicion -> normales comunes
    Pt = np.concatenate([m["pos"] for m in Mc[1:]]).astype(np.float64); Pt0 = Pt.copy()
    if forma != "-":
        Pn = np.load(forma)["P"]; assert Pn.shape == Pt.shape, "la forma no es de este torso"
        log("forma nueva: movimiento medio %.1f mm, max %.1f mm" % (np.linalg.norm(Pn - Pt, axis=1).mean() * 1e3, np.linalg.norm(Pn - Pt, axis=1).max() * 1e3)); Pt = Pn.astype(np.float64)
    Pa = ma["pos"].astype(np.float64); Ft = []; n = 0
    for m in Mc[1:]: Ft.append(m["faces"].reshape(-1, 3) + n); n += m["nvert"]
    Ft = np.concatenate(Ft); Fa = ma["faces"].reshape(-1, 3) + n
    # boca de la manga: vertices de borde del brazo arriba; cada uno tiene que caer sobre un vertice del torso
    _, inva = np.unique(np.round(Pa / 2e-5).astype(np.int64), axis=0, return_inverse=True); inva = inva.ravel(); Faw = inva[ma["faces"].reshape(-1, 3)]
    ed = np.sort(np.concatenate([Faw[:, [0, 1]], Faw[:, [1, 2]], Faw[:, [2, 0]]]), 1); u, c = np.unique(ed, axis=0, return_counts=True); bw = np.unique(u[c == 1])
    anillo = np.nonzero(np.isin(inva, bw) & (Pa[:, 1] > 1.28))[0]
    from scipy.spatial import cKDTree
    # la pareja de cada vertice sale del cuerpo de partida (ahi coinciden exacto); TODOS los vertices del torso de ese punto se llevan
    # (06/12, brazo nuevo subdividido) los puntos medios de la boca no son vertices del torso: caen sobre sus aristas
    d0_, _ = cKDTree(Pt0).query(Pa[anillo]); medios = anillo[d0_ >= 5e-5]; anillo = anillo[d0_ < 5e-5]
    vec = {}
    for a_, b_ in u[c == 1]: vec.setdefault(a_, []).append(b_); vec.setdefault(b_, []).append(a_)
    rep_ = {}
    for v_ in anillo: rep_.setdefault(inva[v_], v_)
    par_medio = []
    for v_ in medios:
        nb_ = vec[inva[v_]]; assert len(nb_) == 2 and all(x in rep_ for x in nb_), "punto medio sin sus dos vecinos en la boca"
        par_medio.append((rep_[nb_[0]], rep_[nb_[1]]))
    par_medio = np.array(par_medio, int).reshape(-1, 2)
    if len(medios): log("boca de la manga: %d puntos medios del brazo nuevo (quedan en el medio de sus dos vecinos)" % len(medios))
    arbol = cKDTree(Pt0); dist, cerca = arbol.query(Pa[anillo]); assert dist.max() < 5e-5, "el anillo del torso de partida no coincide con el del brazo"
    antes = np.linalg.norm(Pt[cerca] - Pa[anillo], axis=1); log("boca de la manga: %d vertices del brazo; la forma nueva los dejaba a media %.2f mm, max %.2f mm de su pareja" % (len(anillo), antes.mean() * 1e3, antes.max() * 1e3))
    for a_, grupo_ in zip(anillo, arbol.query_ball_point(Pa[anillo], 5e-5)): Pt[grupo_] = Pa[a_]      # exacto: es el MISMO vertice en las dos mallas
    wt = np.concatenate([m["w"] for m in Mc[1:]]); it = np.concatenate([m["idx"] for m in Mc[1:]])
    nomc = [b["name"] for b in fc.bones]; noma = [b["name"] for b in fa.bones]
    def pesos(nom, idx, w): return {nom[j]: round(float(x), 3) for j, x in zip(idx, w) if x > 0}
    dif = [max(abs(pa.get(n_, 0) - pt.get(n_, 0)) for n_ in set(pa) | set(pt)) for pa, pt in ((pesos(noma, ma["idx"][a], ma["w"][a]), pesos(nomc, it[t], wt[t])) for a, t in zip(anillo, cerca))]
    log("pesos en la boca, brazo contra torso: diferencia maxima %.3f (1/255 = 0.004)" % max(dif)); assert max(dif) < 0.02, "pesos distintos en la boca de la manga"
    P = np.concatenate([Pt, Pa]); F = np.concatenate([Ft, Fa])[:, ::-1]      # el fmdl guarda las caras hacia adentro
    _, inv = np.unique(np.round(P / 2e-5).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel()
    Fw = inv[F]; Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    Pw = np.zeros((inv.max() + 1, 3)); Pw[inv] = P
    if franja_cm > 0:
        # UNION LIMPIA: el brazo de Konami arranca angosto (pensado para ir bajo la manga) y deja un surco en la boca. En una franja a
        # cada lado de la boca se busca la superficie mas suave que empalma con lo de afuera (bilaplaciano, lo de afuera fijo) y cada
        # vertice se mueve SOLO a lo largo de su normal (no resbala: UV, tatuajes y pesos quedan donde estaban).
        import scipy.sparse as sp, scipy.sparse.linalg as spl
        nW = len(Pw); ar = np.unique(np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), 1), axis=0)
        lar = 1.0 / np.maximum(np.linalg.norm(Pw[ar[:, 0]] - Pw[ar[:, 1]], axis=1), 1e-4)       # peso 1 / largo: la malla del brazo es mas rala que la del torso
        Aj = sp.coo_matrix((np.r_[lar, lar], (np.r_[ar[:, 0], ar[:, 1]], np.r_[ar[:, 1], ar[:, 0]])), shape=(nW, nW)).tocsr()
        L = sp.identity(nW) - sp.diags(1.0 / np.maximum(np.asarray(Aj.sum(1)).ravel(), 1e-9)) @ Aj; L2 = (L @ L).tocsr()
        dW = cKDTree(Pa[anillo]).query(Pw)[0]; B = np.nonzero(dW < franja_cm * 1e-2)[0]; O = np.setdiff1d(np.arange(nW), B); Pw0 = Pw.copy()
        for _ in range(12):
            X = Pw.copy(); X[B] = spl.splu(L2[B][:, B].tocsc()).solve(-(L2[B][:, O] @ Pw[O]))
            Nw = _normales(Pw, Fw); Pw[B] += Nw[B] * ((X[B] - Pw[B]) * Nw[B]).sum(1, keepdims=True)
        B2 = np.nonzero(dW < 1.2e-2)[0]; O2 = np.setdiff1d(np.arange(nW), B2); Pw1 = Pw.copy()        # junto a la boca: el ultimo ajuste es libre (resbala menos de 1 mm)
        Pw[B2] = spl.splu(L2[B2][:, B2].tocsc()).solve(-(L2[B2][:, O2] @ Pw[O2])); log("ajuste libre junto a la boca: %d puntos, media %.2f mm, max %.2f mm" % (len(B2), np.linalg.norm(Pw - Pw1, axis=1)[B2].mean() * 1e3, np.linalg.norm(Pw - Pw1, axis=1).max() * 1e3))
        mv = np.linalg.norm(Pw - Pw0, axis=1); log("union limpia: franja de %.1f cm, %d puntos, movimiento medio %.1f mm, max %.1f mm; la boca se movio media %.1f mm" % (franja_cm, len(B), mv[B].mean() * 1e3, mv.max() * 1e3, mv[inv[len(Pt) + anillo]].mean() * 1e3))
        P = Pw[inv]; Pt = P[:len(Pt)]; Pa = P[len(Pt):].copy()
    if len(medios): Pa[medios] = 0.5 * (Pa[par_medio[:, 0]] + Pa[par_medio[:, 1]])
    N = _normales(Pw, Fw)[inv]
    Nt = N[:len(Pt)]; Nk = ma["nrm"][:, :3].astype(np.float64); Nk /= np.linalg.norm(Nk, axis=1, keepdims=True) + 1e-12
    d_an = cKDTree(Pa[anillo]).query(Pa)[0]; f = np.clip(1.5 * (1 - d_an / ((fundido_cm + franja_cm) * 1e-2)), 0, 1); f = (f * f * (3 - 2 * f))[:, None]
    Na = Nk * (1 - f) + N[len(Pt):] * f; Na /= np.linalg.norm(Na, axis=1, keepdims=True)
    if len(medios): Na[medios] = Na[par_medio[:, 0]] + Na[par_medio[:, 1]]; Na[medios] /= np.linalg.norm(Na[medios], axis=1, keepdims=True)
    ang = np.degrees(np.arccos(np.clip((Nk[anillo] * Na[anillo]).sum(1), -1, 1))); log("normal del brazo en la boca: cambia media %.1f grados, max %.1f; vertices del brazo tocados %d de %d" % (ang.mean(), ang.max(), int((f > 0).sum()), na))
    ang = np.degrees(np.arccos(np.clip((Nt[cerca] * Na[anillo]).sum(1), -1, 1))); log("torso contra brazo en la boca, despues: max %.3f grados" % ang.max())
    # ---------------- torso: posicion, normal y tangente
    o = 0
    for k in (1, 2, 3):
        m = Mc[k]; s = slice(o, o + m["nvert"]); o += m["nvert"]
        _escribir_geom(e, k, m["nvert"], Pt[s], Nt[s], _orto(m["tan"].astype(np.float64), Nt[s]))
    # ---------------- cadenas, huesos y cajas
    cs = e.cadena
    faltan = [i for i, nm in enumerate(noma) if nm not in nomc]; nuevo = {}
    for i in faltan:
        nom, par, bb, unk = struct.unpack_from("<HhHH", A.b0[0], 0x30 * i); reg = bytearray(A.b0[0][0x30 * i: 0x30 * (i + 1)])
        p2 = -1 if par < 0 else (nomc.index(noma[par]) if noma[par] in nomc else nuevo[par])
        struct.pack_into("<HhHH", reg, 0, cs(noma[i]), p2, e.cnt(13), unk); nuevo[i] = e.cnt(0)
        e.b0[13] += A.b0[13][0x20 * bb: 0x20 * (bb + 1)]; e.b0[0] += reg
    nomc2 = nomc + [noma[i] for i in faltan]; log("huesos agregados: %d (%s)" % (len(faltan), " ".join(noma[i] for i in faltan)))
    # ---------------- grupo de huesos del brazo (mismo orden: los indices de los vertices no cambian)
    unk, cnt = struct.unpack_from("<HH", A.b0[5], 0); ids = struct.unpack_from("<%dH" % cnt, A.b0[5], 4)
    reg = bytearray(0x44); struct.pack_into("<HH%dH" % cnt, reg, 0, unk, cnt, *[nomc2.index(noma[j]) for j in ids]); grupo = e.cnt(5); e.b0[5] += reg
    # ---------------- material arm_mat: 4 texturas + los 5 parametros del brazo (vectores copiados al final)
    nom, pad, mat, ntex, npar, ftex, fpar = struct.unpack_from("<HHHBBHH", A.b0[4], 0)
    _, _, mat_piel, _, _, _, _ = struct.unpack_from("<HHHBBHH", e.b0[4], 16)
    tex = [("Base_Tex_SRGB", "arm_%d_bsm.tga" % tono, CARPETA)]
    for k in range(ntex):
        pn, ref = struct.unpack_from("<HH", A.b0[7], 4 * (ftex + k)); fn, carp = struct.unpack_from("<HH", A.b0[6], 4 * ref); tex.append((csA[pn], csA[fn], csA[carp]))
    prim_tex = e.cnt(7)
    for pn, fn, carp in tex:
        ref = e.cnt(6); e.b0[6] += struct.pack("<HH", cs(fn), cs(carp)); e.b0[7] += struct.pack("<HH", cs(pn), ref)
    prim_par = e.cnt(7)
    for k in range(npar):
        pn, ref = struct.unpack_from("<HH", A.b0[7], 4 * (fpar + k)); v = len(e.b1[0]) // 16
        e.b1[0] += A.b1[0][16 * ref: 16 * (ref + 1)]; e.b0[7] += struct.pack("<HH", cs(csA[pn]), v)
    inst = e.cnt(4); e.b0[4] += struct.pack("<HHHBBHH4x", cs("arm_mat"), 0, mat_piel, len(tex), npar, prim_tex, prim_par)
    # ---------------- formato de vertice (igual al de las mallas del torso: 12 + 28) y buffers
    b = _bufs(e); bA = _bufs(A); d = bytes(e.b1[2]); dA = bytes(A.b1[2]); poA, soA, pasoA = _formato(A, 0); assert pasoA == 28
    buf0 = bytearray(d[b[0][2]: b[0][2] + b[0][1]]); buf1 = bytearray(d[b[1][2]: b[1][2] + b[1][1]]); buf2 = bytearray(d[b[2][2]: b[2][2] + b[2][1]])
    buf0 += b"\0" * (A16(len(buf0)) - len(buf0)); buf1 += b"\0" * (A16(len(buf1)) - len(buf1)); po, so = len(buf0), len(buf1)
    buf0 += Pa.astype(np.float32).tobytes(); buf0 += b"\0" * (A16(len(buf0)) - len(buf0))
    fl = np.frombuffer(dA[bA[1][2] + soA: bA[1][2] + soA + 28 * na], np.uint8).reshape(na, 28).copy() if not GEOM else Mg["streams"][1]["raw"].copy()
    fl[:, 0:8] = _half4(Na).view(np.uint8).reshape(na, 8); fl[:, 8:16] = _half4(_orto(ma["tan"].astype(np.float64), Na)).view(np.uint8).reshape(na, 8)
    buf1 += fl.tobytes(); buf1 += b"\0" * (A16(len(buf1)) - len(buf1))
    ffA, fcA = struct.unpack_from("<II", A.b0[3], 0x10); prim_ind = len(buf2) // 2
    if GEOM: fcA = 3 * len(np.asarray(Mg["faces"]).reshape(-1, 3)); buf2 += np.asarray(Mg["faces"]).reshape(-1).astype("<u2").tobytes()
    else: buf2 += dA[bA[2][2] + 2 * ffA: bA[2][2] + 2 * (ffA + fcA)]
    e.b1[2] = buf0 + buf1 + buf2
    for i, (bb, off) in enumerate(((buf0, 0), (buf1, len(buf0)), (buf2, len(buf0) + len(buf1)))): struct.pack_into("<IIII", e.b0[14], 16 * i, b[i][0], len(bb), off, b[i][3])
    _, _, _, _, fmf1, fvf1 = struct.unpack_from("<BBBBHH", e.b0[9], 8); prim_mf, prim_vf = e.cnt(10), e.cnt(11)
    e.b0[11] += e.b0[11][4 * fvf1: 4 * (fvf1 + 6)]
    e.b0[10] += struct.pack("<BBBBI", 0, 1, 12, 0, po) + struct.pack("<BBBBI", 1, 2, 28, 1, so) + struct.pack("<BBBBI", 1, 3, 28, 3, so)
    fmt = e.cnt(9); e.b0[9] += struct.pack("<BBHHH", 3, 6, 256, prim_mf, prim_vf)
    # ---------------- malla, lista de caras y grupo de mallas (la malla nueva entra al grupo que ya hay)
    malla = e.cnt(3); reg = bytearray(A.b0[3][0:0x30]); struct.pack_into("<HHHH", reg, 4, inst, grupo, fmt, na); struct.pack_into("<IIQ", reg, 0x10, prim_ind, fcA, e.cnt(17))
    e.b0[3] += reg; e.b0[17] += struct.pack("<II", 0, fcA)
    g = list(struct.unpack_from("<IHHHH", e.b0[2], 0)); assert g[2] == malla and g[3] == 0; g[2] += 1; struct.pack_into("<IHHHH", e.b0[2], 0, *g)
    # la caja del grupo (la usa el motor para decidir si dibuja) tiene que abarcar tambien los brazos
    _, _, _, _, cajaA = struct.unpack_from("<IHHHH", A.b0[2], 0); c1 = np.frombuffer(bytes(e.b0[13][0x20 * g[4]: 0x20 * (g[4] + 1)]), np.float32).reshape(2, 4); c2 = np.frombuffer(bytes(A.b0[13][0x20 * cajaA: 0x20 * (cajaA + 1)]), np.float32).reshape(2, 4)
    assert (c1[0, :3] >= c1[1, :3]).all() and (c2[0, :3] >= c2[1, :3]).all(), "caja: se esperaba maximo y despues minimo"
    c = np.stack([np.maximum(c1[0], c2[0]), np.minimum(c1[1], c2[1])]).astype(np.float32); c[:, 3] = c1[:, 3]; e.b0[13][0x20 * g[4]: 0x20 * (g[4] + 1)] = c.tobytes()
    log("caja del grupo: x %.3f..%.3f, y %.3f..%.3f, z %.3f..%.3f" % (c[1, 0], c[0, 0], c[1, 1], c[0, 1], c[1, 2], c[0, 2]))
    e.save(salida)
    # ---------------- comprobacion: releer con el lector de siempre
    f2 = Fmdl(salida); M2 = meshes(f2); assert len(M2) == 5
    for k in (1, 2, 3):
        for key in ("uv", "w", "idx", "faces"): assert np.array_equal(M2[k][key], Mc[k][key]), (k, key)
    o = 0
    for k in (1, 2, 3): assert np.abs(M2[k]["pos"] - Pt[o:o + nc[k]]).max() < 1e-6; o += nc[k]
    assert np.array_equal(M2[0]["pos"], Mc[0]["pos"]) and np.abs(M2[4]["pos"] - Pa).max() < 1e-6 and np.array_equal(M2[4]["uv"], ma["uv"]) and np.array_equal(M2[4]["w"], ma["w"]) and np.array_equal(M2[4]["faces"], ma["faces"])
    n2 = [bb["name"] for bb in f2.bones]; assert [n2[j] for j in M2[4]["idx"].ravel()] == [noma[j] for j in ma["idx"].ravel()], "huesos del brazo mal remapeados"
    g2 = FmdlEdit(salida); assert g2.instancias()[-1] == "arm_mat" and len(g2.texturas(inst)) == 4 and g2.texturas(1) == FmdlEdit(cuerpo).texturas(1)
    import zlib; log("%s: %d B, CRC %08X, mallas %s, huesos %d, arm_mat: %s" % (os.path.basename(salida), os.path.getsize(salida), zlib.crc32(open(salida, "rb").read()), [m["nvert"] for m in M2], len(n2), ", ".join(t[1].split("/")[-1] for t in g2.texturas(inst))))

if __name__ == "__main__":
    a = sys.argv; unir(a[1], a[2], a[3], a[4], int(a[5]), float(a[6]) if len(a) > 6 else 3.0, float(a[7]) if len(a) > 7 else 4.5)
