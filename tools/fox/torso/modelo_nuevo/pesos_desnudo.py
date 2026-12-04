# PES21 FX (03/12) - VERSION SIN CAMISETA del cuerpo: los pesos del torso pasan a los huesos del CUERPO DESNUDO del juego.
# Visto en el video de Agustin (Ver original, SinCamiseta): al correr salen hojas / puntas de piel en la espalda baja. Los pesos del
# torso son los de Konami (pants_*_sub): la espalda baja va a dsk_belly_ba_l / _r y dsk_back, el pecho a dsk_sternum, la axila de
# atras a dsk_underarm_ba... Son huesos de ayuda de la CAMISETA (la hacen flamear); el cuerpo desnudo de Konami para los festejos
# (parts/naked/scenes/naked_body.fmdl) NO usa ninguno. Con la camiseta puesta conviene que la piel siga a la tela (no la atraviesa);
# sin camiseta, no. Agustin eligio (03/12 23:53) "dos versiones segun camiseta": esta herramienta arma la de sin camiseta.
#   - Solo las mallas del torso (1, 2, 3). La malla 0 (short juntado en un punto) y la de los brazos quedan como estan.
#   - El peso de cada hueso de ropa pasa ENTERO a un hueso del cuerpo desnudo que ya esta en el grupo de esa malla:
#       espalda / costado / panza (dsk_belly_ba, dsk_back, dsk_belly_o, dsk_belly_f) -> sk_belly
#       pecho / axila / manga (dsk_sternum, dsk_underarm, dsk_underarm_ba, dsk_sleeve) -> sk_chest
#       cadera / ruedo (dsk_hip_l / _r, dsk_hem*) -> dsk_hip
#     Asi el peso nuevo es tan suave como el de Konami (no aparecen bordes), y en reposo la forma no cambia nada.
#   - Posiciones, normales, UV y la boca de la manga (pesos iguales a los del brazo) quedan intactos; se comprueba al releer.
# Uso: python3 pesos_desnudo.py <cuerpo_u_N.fmdl> <salida.fmdl> [cuerpo desnudo del juego (naked_body.fmdl) para la lista de huesos]
import sys, os, struct, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "..")]
from fmdl import Fmdl, meshes
from fmdl_edit import FmdlEdit
from unir_brazos import _formato, _bufs

# huesos que usa naked_body.fmdl (PES 2021, 41): lo que queda despues del cambio tiene que estar aca
DESNUDO = set("""dsk_hip sk_belly sk_chest sk_neck sk_upperarm_l sk_forearm_l sk_hand_l sk_upperarm_r sk_forearm_r sk_hand_r dsk_scm
dsk_neckback dsk_upperarm_r dsk_upperarm_l dsk_elbow_r dsk_elbow_l dsk_forearm_t_l dsk_forearm_t_r dsk_forearm_l dsk_forearm_r
dsk_wrist_r dsk_wrist_l dsk_upperarm_skin_l dsk_upperarm_skin_r dsk_upperarm_skin_t_l dsk_upperarm_skin_t_r dsk_deltoid_l
dsk_deltoid_r dsk_pants_l dsk_pants_r dsk_collar_l dsk_collar_r dsk_pectoralis_r dsk_pectoralis_l dsk_scapula_r dsk_scapula_l
dsk_belly_scale dsk_clavicle_r dsk_trapezius_l dsk_trapezius_r dsk_clavicle_l""".split())

def destino(nombre):
    if nombre.startswith(("dsk_belly_ba", "dsk_back", "dsk_belly_o", "dsk_belly_f")): return "sk_belly"
    if nombre.startswith(("dsk_sternum", "dsk_underarm", "dsk_sleeve")): return "sk_chest"
    if nombre.startswith(("dsk_hip_", "dsk_hem")): return "dsk_hip"
    raise ValueError("hueso de ropa sin destino: " + nombre)

def _u8(w):
    """pesos -> bytes que suman 255 (resto mayor)"""
    q = np.floor(w * 255).astype(np.int64); r = w * 255 - q
    falta = 255 - q.sum(1)
    for i in np.nonzero(falta > 0)[0]:
        for j in np.argsort(-r[i])[:falta[i]]: q[i, j] += 1
    return q.astype(np.uint8)

def desnudo(entrada, salida, naked=None, log=print):
    global DESNUDO
    if naked: DESNUDO = set(b["name"] for b in Fmdl(naked).bones)
    f = Fmdl(entrada); M = meshes(f); e = FmdlEdit(entrada); nom = [b["name"] for b in f.bones]
    b = _bufs(e); d = e.b1[2]; total = {}
    for k in (1, 2, 3):
        m = M[k]; n = m["nvert"]; grupo = f.groups[m["group"]]; po, so, paso = _formato(e, k)
        o = b[1][2] + so; a = np.frombuffer(bytes(d[o:o + paso * n]), np.uint8).reshape(n, paso).copy()
        wq = a[:, 16:20].astype(np.float64) / 255; ix = a[:, 20:24].astype(np.int64)
        W = np.zeros((n, len(grupo)))
        for c in range(4): np.add.at(W, (np.arange(n), ix[:, c]), wq[:, c])
        for j, g in enumerate(grupo):
            if nom[g] in DESNUDO or W[:, j].max() == 0: continue
            t = grupo.index(nom.index(destino(nom[g])))
            total[nom[g]] = total.get(nom[g], 0) + W[:, j].sum(); W[:, t] += W[:, j]; W[:, j] = 0
        assert all(nom[g] in DESNUDO for j, g in enumerate(grupo) if W[:, j].max() > 0)
        o4 = np.argsort(-W, 1)[:, :4]; w4 = np.take_along_axis(W, o4, 1)
        assert (np.sort(W, 1)[:, :-4] < 1e-9).all(), "un vertice quedo con mas de 4 huesos"
        w4 /= w4.sum(1, keepdims=True); q = _u8(w4); o4[q == 0] = 0
        a[:, 16:20] = q; a[:, 20:24] = o4.astype(np.uint8); d[o:o + paso * n] = a.tobytes()
    e.save(salida)
    log("pesos de ropa pasados al cuerpo desnudo: " + ", ".join("%s %.1f" % kv for kv in sorted(total.items(), key=lambda kv: -kv[1])))
    # ---- releer: geometria / UV / brazos iguales, ningun hueso de ropa en el torso, boca de la manga igual
    g = Fmdl(salida); G = meshes(g)
    for k, (m0, m1) in enumerate(zip(M, G)):
        for c in ("pos", "nrm", "tan", "uv", "faces"):
            if m0[c] is not None: assert np.array_equal(m0[c], m1[c]), "cambio %s en la malla %d" % (c, k)
        if k in (0, 4): assert np.array_equal(m0["w"], m1["w"]) and np.array_equal(m0["idx"], m1["idx"])
    usados = set()
    for k in (1, 2, 3):
        m = G[k]; usados |= set(nom[i] for i in np.unique(m["idx"][m["w"] > 0]))
        assert np.allclose(m["w"].sum(1), 1, atol=0.01)
        cambia = np.abs(np.sort(m["w"], 1) - np.sort(M[k]["w"], 1)).max(1) > 0.005
        log("malla %d: %d de %d vertices con pesos cambiados" % (k, int(cambia.sum()), m["nvert"]))
    assert usados <= DESNUDO, usados - DESNUDO
    log("listo: %s (huesos del torso: %d, todos del cuerpo desnudo)" % (salida, len(usados)))

if __name__ == "__main__":
    desnudo(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
