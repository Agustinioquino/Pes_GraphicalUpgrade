# restricciones_remera.py - la camiseta (torso, mangas, cuello, panza, cadera) y los huesos auxiliares de la pierna (rodilla adelante /
# atras, muslo, canilla) siguen al cuerpo COMO LO HACE EL JUEGO: sin fisica, con las "restricciones" (huesos guiados) del exe de
# PES 2021 1.07.02. Mismo formato que restricciones_short.py (y usa sus funciones).
#
# (20/12, pedido de Agustin en el hilo de modelado: "colocale que la remera siga bien como en el juego"; despues el hilo pidio
#  tambien dsk_knee / dsk_kneeback / dsk_thighmain / dsk_thigh / dsk_leg por el corte del frente de la rodilla al doblar mucho).
# Es una RECONSTRUCCION leida del exe (decompilado + desensamblado), no el codigo de Konami.
# Marcas: CONFIRMADO = leido tal cual en el exe. INFERIDO = deducido (no se ve directo). NO SE = no se pudo saber.
#
# ---------------------------------------------------------------- armado (FUN_141a6cd80, con nombres; vf4 = la formula) CONFIRMADO
#   hueso             restriccion            padre            usa                                              vf4
#   dsk_back          BackConstraint         sk_belly         sk_chest (guarda inversa del pecho para Underarm) 0x141a54d70
#   dsk_deltoid_l     DeltoidConstraint      sk_upperarm_l    -                                                0x141a58a80
#   dsk_upperarm_l    UpperArmConstraint     sk_upperarm_l    (angulos del brazo para manga / sobaco / panza)   0x141a67300
#   dsk_sleeve_l      SleeveConstraint       sk_upperarm_l    dsk_upperarm_l                                   0x141a62e20
#   dsk_sleeve_0N_l   SleeveCollisionConstr. dsk_sleeve_l     tip_dsk_pos_sleeve_0N_l, pos_arm_target_01..06_l 0x141a62710
#   dsk_trapezius_l   TrapeziusConstraint    sk_chest         sk_shoulder_l                                    0x141a647f0
#   dsk_collar_l      CollarConstraint       sk_chest         sk_neck, sk_shoulder_l                           0x141a582f0
#   dsk_clavicle_l    ClavicleConstraint     sk_chest         sk_shoulder_l                                    0x141a57e30
#   dsk_sternum_l     RibConstraint          sk_chest         sk_shoulder_l                                    0x141a612d0
#   dsk_underarm_l    UnderarmConstraint     sk_chest         sk_forearm_l, dsk_back                           0x141a66b80
#   dsk_underarm_ba_l UnderarmBackConstr.    sk_shoulder_l    dsk_upperarm_l                                   0x141a66960
#   dsk_pectoralis_l  PectConstraint         sk_chest         sk_shoulder_l, sk_forearm_l                      0x141a605c0
#   dsk_scapula_l     ScapulaConstraint      sk_chest         sk_upperarm_l, sk_forearm_l                      0x141a619d0
#   dsk_pos_belly_l   BellyPosxConstraint    dsk_hip          sk_belly, sk_chest, sk_shoulder_l/_r, ThighResolver 0x141a56cf0
#   dsk_belly_scale   BellyScaleConstraint   sk_belly         dsk_pos_belly_l/_r, ThighResolver               0x141a57980
#   dsk_belly_f_l     BellyFxConstraint      dsk_pos_belly_l  sk_belly, sk_chest, sk_thigh_l                   0x141a55890
#   dsk_belly_o_l     BellyOxConstraint      dsk_pos_belly_l  sk_chest, sk_thigh_l                             0x141a563c0
#   dsk_belly_ba_l    BellyBaxConstraint     dsk_pos_belly_l  sk_thigh_l, sk_chest                             0x141a550c0
#   dsk_hip_l         HipConstraint          sk_thigh_l       -                                                0x141a5c4a0
#   pierna: dsk_knee_l KneeConstraint (padre sk_leg_l) 0x141a5c750; dsk_kneeback_l KneebackConstraint (sk_leg_l) 0x141a5cc80;
#           dsk_leg_l LegConstraint (padre sk_thigh_l, usa sk_leg_l) 0x141a5cf10; dsk_thighmain_l ThighMainConstraint (sk_thigh_l, usa
#           sk_leg_l) 0x141a64180; dsk_thigh_l ThighConstraint (sk_thigh_l, usa sk_thigh_r) 0x141a63d30.   (_r igual con lado 1)
#   Constantes por lado: DAT_142ab1630..0x142ab1968 (leidas de la base Ghidra; las del lado 0 coinciden con los numeros escritos en el
#   codigo del lado 0). Giros fijos del trapecio DAT_1437dc070..0c0: los arma el exe en su primer uso, aca con la misma cuenta.
#   Escala de giro de la manga DAT_1437dc050 = (1, 1, 0.3) (dato inicial del exe).
#
# ---------------------------------------------------------------- EN QUE EJES TRABAJA CADA FORMULA (lo importante para el visor)
#   1. Ejes de los huesos sk_* en el motor (INFERIDO, muy apoyado por los numeros): X = a lo largo del hueso (articulacion -> hija),
#      Y = adelante (+z del modelo, hecho perpendicular), Z = X x Y. Pruebas:
#        - rodilla: la formula activa cosas con giro Z de sk_leg de -49 / -107 / -125 grados (= doblar la rodilla; con X a lo largo
#          de la canilla, doblar es girar sobre Z negativo). Con los ejes del modelo ese giro Z seria siempre 0.
#        - sobaco (Underarm): mira el codo "en x del pecho" con +0.077 cm y tope 45: con X del pecho = arriba es la altura del codo
#          contra el pecho (0 cm con el brazo a 45 grados); con X = costado daria 40 cm siempre (sin sentido).
#        - el mismo criterio ya se comprobo en el short (dsk_hem_i a 15.5 cm sobre X = el numero del exe).
#   2. Reposo de los giros del motor = brazos en T (INFERIDO): todo lo del brazo usa "angulo Y + 45" (izq) / "- 45" (der). Con X a
#      lo largo del brazo y Y adelante, bajar el brazo 45 grados desde la T da angulo Y = -45 (izq) / +45 (der): las formulas quedan
#      en cero justo con los brazos a 45 grados, que es la pose en que esta armada la ropa. Por eso aca los giros relativos se miden
#      contra la T (brazos sobre x, piernas rectas, torso vertical), como el esqueleto de los gani (body_anim_skel.ask).
#   3. Lugares (p += ...): en los ejes del MARCO del hueso (el padre, o el marco que arma la restriccion: ver cada una).
#      Giros (L * Rz * Ry ...): en los ejes propios del hueso (su reposo). Los dsk_* aca tienen de reposo los ejes de su padre sk_*
#      (INFERIDO: el exe no los trae; ejes_juego={hueso: q local} los cambia). El trapecio REEMPLAZA su giro (como el short): su
#      reposo es su cuenta con el cuerpo quieto.
#   4. Modo: solo 'delta' (como el visor): cada hueso parte EXACTO de su lugar de armado y se le suma lo que la formula cambia
#      respecto de la pose de armado (brazos a 45). Lo absoluto del exe (ej. BellyFx pone x = 5.137 cm) entra como diferencia.
#
# ---------------------------------------------------------------- lo que NO se sabe (y que se hizo)
#   - Puntos del rig 0 y 5 / 7 / 10 (FUN_1419f65a0; pecho, trapecio, panza los usan para correr 0.2-3 cm segun alturas): no se usan.
#   - Manga dsk_sleeve_01..06: el lugar y / z lo pone la distancia de la punta de la manga a 6 puntos del brazo (pos_arm_target_0N,
#     colgados de dsk_upperarm_skin); esos puntos no estan en los fmdl de la ropa -> esa parte NO se aplica. Si se aplican los giros
#     de las piezas 04 y 06.
#   - Escala de cuerpo del jugador (cuello +0x18+8, padre +0x28..0x30): vale 1.
#   - Lugares de armado de dsk_back, dsk_sleeve*, dsk_underarm*, dsk_sternum* vienen en 0 en shirt_out / sleeve_short_001: aca van en
#     la articulacion del padre si no se pasan (el giro gira alrededor de ese punto).
#
# Uso:
#   import restricciones_remera as RR
#   rr = RR.Remera(cuadro0, lugares)      # cuadro0 = pose de armado {hueso rig: (q, p)} (q = None -> identidad); lugares = {dsk_*: p}
#   mundo = rr.pose(cuadro)               # cuadro = mismos huesos en el cuadro de la animacion, giros "contra la pose de armado"
#   M = rr.matrices(mundo)                # {hueso: 3x4}: v' = M[:, :3] v + M[:, 3] (v en la pose de la malla)
#   En el visor: RR.desde_visor(W, J) con W, J de animar.pose() (giros W = contra la pose de la malla, como el short).
#   python3 restricciones_remera.py -> prueba.
import math
import restricciones_short as RS
from restricciones_short import (qm, qi, qn, qrot, qeje, rotY, rotZ, dot, cross, unit, clamp, mat2q, q2mat, X, Y, Z,
                                 arco, escalar_giro, euler, T, componer, inversa_por)

def rotX(g): return qeje((1, 0, 0), g)
def q_euler(ex, ey, ez):
    """FUN_141a6a020 (CONFIRMADO): cuaternion desde angulos (radianes) = Rz(z) * Ry(y) * Rx(x) (inverso de euler())"""
    return qm(qm(qeje(Z, math.degrees(ez)), qeje(Y, math.degrees(ey))), qeje(X, math.degrees(ex)))
def eje_x(q):     # x de euler en grados (FUN_1415a67d4 = atan2 sobre el giro escalado)
    return math.degrees(euler(q)[0])
D = math.degrees

# ================================================================ tablas por lado [izquierdo 0, derecho 1] (CONFIRMADO)
C = {0x1630: (-0.08, -0.08), 0x1638: (-4.5, 0.0), 0x1640: (0.0, 4.5), 0x1648: (0.005, -0.005), 0x1650: (0.002, -0.002),
     0x1658: (-0.001, 0.001), 0x1690: (-0.1, 0.1), 0x1698: (-2.0, 0.0), 0x16a0: (0.0, 2.0), 0x16a8: (0.03, -0.03),
     0x16b0: (0.05, 0.05), 0x16b8: (-0.001, 0.001), 0x17e0: (-0.3, 0.3), 0x17e8: (-2.3, 0.0), 0x17f0: (0.0, 2.3),
     0x17f8: (0.0, -20.0), 0x1800: (20.0, 0.0), 0x1808: (-0.6, -0.6), 0x1820: (0.0, -0.0), 0x1828: (-1.0, 1.0),
     0x1830: (0.1, -0.1), 0x1838: (-3.0, 0.0), 0x1840: (0.0, 3.0), 0x1848: (1.5, -1.5), 0x1858: (0.8, -0.8),
     0x1860: (0.0, -20.0), 0x1868: (20.0, 0.0), 0x1870: (20.0654, 20.0544), 0x1878: (-0.4, 0.4), 0x1880: (0.1, -0.1),
     0x1888: (-4.0, 0.0), 0x1890: (0.0, 4.0), 0x18a0: (-0.065, -0.065), 0x18a8: (0.0, -2.5), 0x18b0: (2.5, 0.0),
     0x18b8: (0.1, -0.1), 0x18c0: (0.0, 0.0), 0x18c8: (0.0, -3.0), 0x18d0: (3.0, 0.0), 0x18d8: (-0.05, -0.05),
     0x18e0: (0.283, -0.283), 0x18e8: (-7.0, -3.0), 0x18f0: (3.0, 7.0), 0x18f8: (0.5, 0.5), 0x1900: (0.0, 0.0),
     0x1908: (0.15, 0.15), 0x1910: (-10.054, 10.054), 0x1918: (-10.054, 9.0), 0x1920: (-9.0, 10.054), 0x1928: (-0.01, 0.01),
     0x1930: (-1.889, 1.889), 0x1938: (1.0, -1.0), 0x1940: (0.04, 0.04), 0x1948: (0.0, 0.0), 0x1950: (-2.4, 0.0),
     0x1958: (0.0, 2.4), 0x1960: (-10.0, 0.0), 0x1968: (0.0, 10.0)}
def c(dir_, lado): return C[dir_][lado]
MANGA_ESCALA_GIRO = (1.0, 1.0, 0.3)          # DAT_1437dc050

def _trapecio_fijos():
    """giros fijos del trapecio: la cuenta del primer uso de TrapeziusConstraint::vf4 (con 1.0 donde el exe suma a 1.0)"""
    a = 1.0 - 0.29289326
    D70 = (a * 0.6761305, 0.5209835, -0.47809643, a * 0.73678195)
    A0 = (0.70710677, 0.0, 0.0, a)
    b = 1.0 - 9.553408e-16
    A1 = (-3.090862e-08, b * 0.70710677, a * b, a * -4.371139e-08)
    k, l, m = 1.0 - 0.00033202194, 1.0 - 0.020685242, 1.0 - 0.002093398
    t = (0.013085849, m * -0.20234291, l * 0.06467164, l * m)
    B0 = qm(t, (-0.025766935, 0.0, 0.0, k))
    t1 = (-0.013085849, m * 0.20234291, l * 0.06467164, l * m)
    B1 = qm(t1, (0.025766935, 0.0, 0.0, k))
    return D70, (A0, A1), (B0, B1)
TRAP_D, TRAP_A, TRAP_B = _trapecio_fijos()

LADOS = (('l', 0), ('r', 1))
OTRO = {'l': 'r', 'r': 'l'}
# esqueleto del motor que hace falta (padre en el rig) y direccion del hueso en la T (para sus ejes)
RIG = {'dsk_hip': (None, Y), 'sk_belly': (None, Y), 'sk_chest': ('sk_belly', Y), 'sk_neck': ('sk_chest', Y)}
for s, _ in LADOS:
    sx = 1.0 if s == 'l' else -1.0
    RIG.update({f'sk_shoulder_{s}': ('sk_chest', (sx, 0.0, 0.0)), f'sk_upperarm_{s}': (f'sk_shoulder_{s}', (sx, 0.0, 0.0)),
                f'sk_forearm_{s}': (f'sk_upperarm_{s}', (sx, 0.0, 0.0)), f'sk_thigh_{s}': ('dsk_hip', (0.0, -1.0, 0.0)),
                f'sk_leg_{s}': (f'sk_thigh_{s}', (0.0, -1.0, 0.0))})
HIJA = {'sk_belly': 'sk_chest', 'sk_chest': 'sk_neck'}
for s, _ in LADOS:
    HIJA.update({f'sk_shoulder_{s}': f'sk_upperarm_{s}', f'sk_upperarm_{s}': f'sk_forearm_{s}', f'sk_thigh_{s}': f'sk_leg_{s}'})

PADRE = {'dsk_back': 'sk_belly', 'dsk_belly_scale': 'sk_belly'}
for s, _ in LADOS:
    PADRE.update({f'dsk_deltoid_{s}': f'sk_upperarm_{s}', f'dsk_sleeve_{s}': f'sk_upperarm_{s}',
                  f'dsk_trapezius_{s}': 'sk_chest', f'dsk_collar_{s}': 'sk_chest', f'dsk_clavicle_{s}': 'sk_chest',
                  f'dsk_sternum_{s}': 'sk_chest', f'dsk_underarm_{s}': 'sk_chest', f'dsk_underarm_ba_{s}': f'sk_shoulder_{s}',
                  f'dsk_pectoralis_{s}': 'sk_chest', f'dsk_scapula_{s}': 'sk_chest', f'dsk_pos_belly_{s}': 'dsk_hip',
                  f'dsk_belly_f_{s}': f'dsk_pos_belly_{s}', f'dsk_belly_o_{s}': f'dsk_pos_belly_{s}',
                  f'dsk_belly_ba_{s}': f'dsk_pos_belly_{s}', f'dsk_hip_{s}': f'sk_thigh_{s}',
                  f'dsk_knee_{s}': f'sk_leg_{s}', f'dsk_kneeback_{s}': f'sk_leg_{s}', f'dsk_leg_{s}': f'sk_thigh_{s}',
                  f'dsk_thighmain_{s}': f'sk_thigh_{s}', f'dsk_thigh_{s}': f'sk_thigh_{s}'})
    for n in range(1, 7): PADRE[f'dsk_sleeve_0{n}_{s}'] = f'dsk_sleeve_{s}'
# orden del exe (los padres antes que los hijos)
ORDEN = ['dsk_back'] + [f'dsk_{n}_{s}' for n in ('deltoid', 'sleeve') for s, _ in LADOS] + \
        [f'dsk_sleeve_0{n}_{s}' for n in range(1, 7) for s, _ in LADOS] + \
        [f'dsk_{n}_{s}' for n in ('trapezius', 'collar', 'clavicle', 'sternum', 'underarm', 'underarm_ba', 'pectoralis', 'scapula',
                                 'pos_belly') for s, _ in LADOS] + ['dsk_belly_scale'] + \
        [f'dsk_{n}_{s}' for n in ('belly_f', 'belly_o', 'belly_ba', 'knee', 'kneeback', 'hip', 'thighmain', 'leg', 'thigh')
         for s, _ in LADOS]
AUX = {'dsk_pos_belly_l', 'dsk_pos_belly_r'}          # no estan en las mallas: solo sirven de padre
HUESOS_SALIDA = [h for h in ORDEN if h not in AUX]


def _ejes(x):
    """ejes del motor para un hueso con direccion x: X = x, Y = adelante perpendicular, Z = X x Y (INFERIDO, ver arriba)"""
    ex = unit(x); ref = Z if abs(dot(ex, Z)) < 0.9 else Y
    ey = unit(tuple(ref[i] - dot(ref, ex) * ex[i] for i in range(3))); ez = cross(ex, ey)
    return mat2q([[ex[0], ey[0], ez[0]], [ex[1], ey[1], ez[1]], [ex[2], ey[2], ez[2]]])


class Remera:
    def __init__(self, cuadro0, lugares, ejes_juego=None):
        """cuadro0 = {hueso del rig: (q, p)} en la pose de ARMADO de las mallas (la del fmdl; q = giro contra esa pose = identidad
        o None). Huesos: dsk_hip, sk_belly, sk_chest, sk_neck, sk_shoulder_*, sk_upperarm_*, sk_forearm_*, sk_thigh_*, sk_leg_*
        (opcionales para la direccion: 'sk_hand_*', 'sk_foot_*', 'sk_head').
        lugares = {hueso dsk_*: p} en el mundo de la malla (los que falten o vengan en 0 van en la articulacion del padre).
        ejes_juego = {hueso dsk_*: q} giro de reposo del hueso contra los ejes de su padre (por defecto identidad)."""
        P0 = {h: tuple(v[1]) for h, v in cuadro0.items()}
        # ejes en la T (reposo del motor) y giro T -> pose de armado (C) por hueso del rig
        self.ET, self.CT = {}, {}
        for h, (pad, dirT) in RIG.items():
            self.ET[h] = _ejes(dirT)
            hija = HIJA.get(h)
            if hija is None:
                extra = {'sk_neck': 'sk_head', 'sk_forearm_l': 'sk_hand_l', 'sk_forearm_r': 'sk_hand_r',
                         'sk_leg_l': 'sk_foot_l', 'sk_leg_r': 'sk_foot_r'}.get(h)
                hija = extra if extra in P0 else None
            if hija is not None and h in P0 and hija in P0:
                dM = unit(tuple(P0[hija][i] - P0[h][i] for i in range(3)))
            elif h.startswith('sk_forearm'):                       # sin mano: sigue la direccion del brazo
                u = h.replace('forearm', 'upperarm'); dM = unit(tuple(P0[h][i] - P0[u][i] for i in range(3)))
            else:
                dM = dirT
            self.CT[h] = arco(unit(dirT), dM)
        self.cuadro0 = {h: (qn(q) if q is not None else (0, 0, 0, 1), p) for h, (q, p) in cuadro0.items()}
        M0 = self._rig(self.cuadro0)
        # reposo (mundo, en la pose de armado) de cada dsk: giro = ejes del padre * ejes_juego; lugar = lugares o articulacion del padre
        self.R = {}
        for h in ORDEN:
            pad = PADRE[h]
            base = M0[pad] if pad in M0 else self.R[pad]
            q = qn(qm(base.q, (ejes_juego or {}).get(h, (0, 0, 0, 1))))
            p = lugares.get(h)
            if p is None or (abs(p[0]) + abs(p[1]) + abs(p[2])) < 1e-9:
                if h.startswith('dsk_pos_belly'):
                    s = h[-1]; ps = [lugares[f'dsk_belly_{n}_{s}'] for n in ('f', 'o', 'ba') if f'dsk_belly_{n}_{s}' in lugares]
                    p = tuple(sum(v[i] for v in ps) / len(ps) for i in range(3)) if ps else base.p
                else:
                    p = base.p
            self.R[h] = T((1, 1, 1), q, tuple(p))
        # el trapecio reemplaza su giro: su reposo es su cuenta con el cuerpo en la pose de armado
        self.local = None
        locs0, marcos0 = self._locales(M0)
        for s, _ in LADOS:
            h = f'dsk_trapezius_{s}'
            if h not in (ejes_juego or {}):
                self.R[h].q = qn(qm(M0['sk_chest'].q, locs0[h][1].q))
        # local de reposo de cada hueso contra el marco que le da su restriccion en la pose de armado
        locs0, marcos0 = self._locales(M0)
        self.cero = {}
        mundo0 = {}
        for h in ORDEN:
            marco, loc = locs0[h]
            if marco is None: marco = mundo0[PADRE[h]] if PADRE[h] in mundo0 else M0[PADRE[h]]
            self.cero[h] = (marco, loc)
            mundo0[h] = self.R[h]
        self.local = {h: inversa_por(self.cero[h][0], self.R[h]) for h in ORDEN}

    # ------------------------------------------------ esqueleto del motor en un cuadro: giros en los ejes del motor y relativos
    def _rig(self, cuadro):
        """cuadro {hueso: (W, p)} con W = giro contra la pose de armado. Giro del motor = W * C * ET (C: T -> armado)."""
        M = {}
        for h in RIG:
            if h not in cuadro: continue
            q, p = cuadro[h]
            M[h] = T((1, 1, 1), qn(qm(qm(q, self.CT[h]), self.ET[h])), tuple(p))
        rel, eul = {}, {}
        for h, (pad, _) in RIG.items():
            if h not in M: continue
            if pad is None or pad not in M:
                rel[h] = qn(qm(qi(qm(qm(self.cuadro0[h][0], self.CT[h]), self.ET[h])), M[h].q)) if h in self.cuadro0 else (0, 0, 0, 1)
                # sin padre en el rig: relativo a su propia pose de armado (INFERIDO; solo lo usa la cadera)
            else:
                reposo_local = qm(qi(self.ET[pad]), self.ET[h])                   # T: ejes del padre -> ejes del hueso
                rel[h] = qn(qm(qi(qm(M[pad].q, reposo_local)), M[h].q))           # FUN_1419f7fe0
            eul[h] = euler(rel[h])                                                # FUN_1419f6e20 (radianes)
        M['_rel'], M['_eul'] = rel, eul
        M['_muslo'] = {s: tuple(D(a) for a in escalar_giro(rel[f'sk_thigh_{s}'], (1, 1, 1))[1]) for s, _ in LADOS
                       if f'sk_thigh_{s}' in rel}                                 # ThighResolver (angY, angZ, torsion) grados
        M['_brazo'] = {}
        for s, lado in LADOS:                                                     # UpperArmConstraint: +0x90 / 0x94 / 0x98
            r = rel.get(f'sk_upperarm_{s}')
            if r is None: continue
            ay, az, tw = (D(a) for a in escalar_giro(r, (1, 1, 1))[1])
            M['_brazo'][s] = (ay + (45.0 if lado == 0 else -45.0), az, tw)
        return M

    def _marco_padre_giro(self, M, h_rig, g):
        """marco = lugar del hueso del rig, giro = mundo de SU padre * giro g (Deltoid / UpperArm / Sleeve: sin el reposo local)"""
        pad = RIG[h_rig][0]
        return T((1, 1, 1), qn(qm(M[pad].q, g)), M[h_rig].p)

    def _marco_reposo_giro(self, M, h_rig, g):
        """marco = mundo del padre * reposo local * g (Hip / ThighMain / Knee / Kneeback, como HemConstraint)"""
        pad = RIG[h_rig][0]
        reposo_local = qm(qi(self.ET[pad]), self.ET[h_rig])
        return T((1, 1, 1), qn(qm(qm(M[pad].q, reposo_local), g)), M[h_rig].p)

    # ------------------------------------------------ las formulas: (marco, local) por hueso; marco None = mundo del padre
    def _locales(self, M):
        out = {}; E = M['_eul']; rel = M['_rel']; mus = M['_muslo']; bra = M['_brazo']
        # base de cada formula = reposo contra el mundo del padre en la pose de armado (fija: asi formula ahora y formula en
        # armado comparten base y _delta solo lleva la diferencia)
        if getattr(self, 'base', None) is None or self.local is None:
            self.base = {h: inversa_por(M[PADRE[h]] if PADRE[h] in M else self.R[PADRE[h]], self.R[h]) for h in ORDEN}
        L = lambda h: self.base[h].copia()
        dist = lambda a, b: math.dist(a, b)
        # ---- BackConstraint (dsk_back): achica X segun cuanto se dobla la panza; guarda la inversa del pecho
        loc = L('dsk_back')
        loc.s = (loc.s[0] * clamp(1.0 - abs(D(E['sk_belly'][2])) * 0.015, 0.4, 1.0), loc.s[1], loc.s[2])
        out['dsk_back'] = (None, loc)
        pecho = M['sk_chest']
        def en_pecho(p):                                              # lugar en los ejes del pecho (X arriba, Y adelante)
            d = tuple(p[i] - pecho.p[i] for i in range(3)); return qrot(qi(pecho.q), d)
        pos_belly_tx = {}
        for s, lado in LADOS:
            ua, sh, fa, th, lg = (f'sk_upperarm_{s}', f'sk_shoulder_{s}', f'sk_forearm_{s}', f'sk_thigh_{s}', f'sk_leg_{s}')
            A, B, Cb = bra[s]
            # ---- DeltoidConstraint: marco = hombro * brazo con torsion al 15 %; giros Z / Y / X y lugar z segun el brazo
            g, _ = escalar_giro(rel[ua], (1.0, 1.0, 0.15))
            marco = self._marco_padre_giro(M, ua, g)
            ex, ey, ez = E[ua]
            v = D(ey) + (45.0 if lado == 0 else -45.0)
            tz = clamp(v * -0.08, -4.5, 0.0) if lado == 0 else clamp(v * c(0x1630, 1), c(0x1638, 1), c(0x1640, 1))
            sx = clamp(v * c(0x1648, lado) + 1.0, 0.55, 1.0); syz = clamp(v * c(0x1650, lado) + 1.0, 1.0, 1.6)
            loc = L(f'dsk_deltoid_{s}')
            loc.q = qn(qm(qm(qm(loc.q, rotZ(D(ez) * -0.5)), rotY(v * -0.4)), rotX(D(ex) * 0.2)))
            loc.p = (loc.p[0], loc.p[1], loc.p[2] + tz * 0.01)
            loc.s = (loc.s[0] * sx, loc.s[1] * syz, loc.s[2] * syz)
            out[f'dsk_deltoid_{s}'] = (marco, loc)
            # ---- SleeveConstraint (dsk_sleeve): marco = hombro * Rz(ez) Ry(ey) Rx(torsion al 30 %); lugar x / z, giros, escala y
            gm, _ = escalar_giro(rel[ua], MANGA_ESCALA_GIRO)
            marco = self._marco_padre_giro(M, ua, qm(qm(rotZ(D(ez)), rotY(D(ey))), rotX(eje_x(gm))))
            tx = clamp(A * c(0x1690, lado), -3.0, 0.0)
            tzm = clamp(A * -0.04, c(0x1698, lado), c(0x16a0, lado))
            r1 = clamp(abs(B) * c(0x16b0, lado), -10.0, 0.0)
            if lado == 0:
                r2 = min((abs(Cb) - A * 7.0) * c(0x16a8, 0), 5.0); sy = (A - abs(Cb)) * c(0x16b8, 0) + 1.0
            else:
                r2 = max((A * 7.0 + abs(Cb)) * c(0x16a8, 1), -5.0); sy = (A + abs(Cb)) * c(0x16b8, 1) + 1.0
            sy = max(sy, 1.0)
            loc = L(f'dsk_sleeve_{s}')
            loc.p = (loc.p[0] + tx * 0.01, loc.p[1], loc.p[2] + tzm * 0.01)
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.s = (loc.s[0], loc.s[1] * sy, loc.s[2])
            out[f'dsk_sleeve_{s}'] = (marco, loc)
            # ---- SleeveCollisionConstraint (dsk_sleeve_01..06): lugar por distancia a puntos del brazo = NO SE (no se aplica);
            #      giro Z de la 04 (indice 3) y la 06 (indice 5) segun el brazo (CONFIRMADO)
            for n in range(1, 7):
                loc = L(f'dsk_sleeve_0{n}_{s}')
                if n == 4: loc.q = qn(qm(loc.q, rotZ(clamp(abs(A) * -0.2, -4.0, 0.0))))
                if n == 6: loc.q = qn(qm(loc.q, rotZ(clamp(abs((B + A) * 0.2), 0.0, 3.0))))
                out[f'dsk_sleeve_0{n}_{s}'] = (None, loc)
            # ---- TrapeziusConstraint: REEMPLAZA el giro: D * A_lado * hombro * B_lado * Rz(-0.6 hombro z) * Ry(hombro y con tope)
            hy, hz = D(E[sh][1]), D(E[sh][2])
            gy = clamp(hy, c(0x17f8, lado), c(0x1800, lado))
            sxt = clamp(((hz - hy) if lado == 0 else (hz + hy)) * 0.01 + 1.0, 0.0, 1.0)
            loc = L(f'dsk_trapezius_{s}')
            S1, _ = escalar_giro(rel[sh], (1.0, 1.0, 1.0))
            q = qm(qm(qm(qm(qm(TRAP_D, TRAP_A[lado]), S1), TRAP_B[lado]), rotZ(hz * c(0x1808, lado))), rotY(gy))
            loc.q = qn(q)
            loc.s = (loc.s[0] * sxt, loc.s[1], loc.s[2])
            out[f'dsk_trapezius_{s}'] = (None, loc)
            # ---- CollarConstraint (cuello de la camiseta): lugar y por el cuello, z por hombro / cuello; giros Z / Y del cuello
            ny, nz = D(E['sk_neck'][1]), D(E['sk_neck'][2])
            t_x = max(hy * c(0x1820, lado), 0.0)
            t_y = max(nz * 0.05, -2.5)
            f = hy * -0.015 - ny * 0.06
            t_z = min(f, 0.0) if lado == 0 else max(f, 0.0)
            r1 = max(ny * c(0x1828, lado), 0.0); r2 = min(-nz, 15.0)
            loc = L(f'dsk_collar_{s}')
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.p = (loc.p[0] + t_x * 0.01, loc.p[1] + t_y * 0.01, loc.p[2] + t_z * 0.01)
            out[f'dsk_collar_{s}'] = ((lambda m: T((1, 1, 1), m.q, m.p))(M['sk_chest']), loc)
            # ---- ClavicleConstraint: copia el giro del hombro (x entero, y a la mitad, z al 95 %) + Rz(-z/2); escala x
            hx = E[sh][0]
            loc = L(f'dsk_clavicle_{s}')
            loc.q = qn(qm(qm(loc.q, q_euler(hx * 1.0, E[sh][1] * 0.5, E[sh][2] * 0.95)), rotZ(hz * -0.5)))
            k = (1.0 - (hz * 0.5 + hy) * 0.005) if lado == 0 else ((hy - hz * 0.5) * 0.005 + 1.0)
            loc.s = (loc.s[0] * clamp(k, 0.0, 1.0), loc.s[1], loc.s[2])
            out[f'dsk_clavicle_{s}'] = ((lambda m: T((1, 1, 1), m.q, m.p))(M['sk_chest']), loc)
            # ---- RibConstraint (dsk_sternum): lugar x por el hombro, z por hombro y torsion del pecho; giros del pecho
            cx, cy, cz = E['sk_chest']
            loc = L(f'dsk_sternum_{s}')
            t_x = clamp(hy * c(0x1830, lado), 0.0, 3.0)
            t_z = clamp((hy - cx * 0.7) * -0.075, c(0x1838, lado), c(0x1840, lado))   # cx en RADIANES (asi esta en el exe)
            loc.p = (loc.p[0] + t_x * 0.01, loc.p[1], loc.p[2] + t_z * 0.01)
            a1 = clamp(cy * c(0x1848, lado), -7.0, 15.0)                              # radianes (el exe no pasa a grados)
            loc.q = qn(qm(qm(loc.q, rotZ(D(cz * -0.75))), rotY(D(a1))))
            out[f'dsk_sternum_{s}'] = (None, loc)
            # ---- UnderarmConstraint (sobaco): codo en los ejes del pecho (x = altura, y = adelante)
            fx, fy, _ = en_pecho(M[fa].p)
            a = fx * 100.0 + 0.077
            t_x = a * 0.1 * 0.01
            r1 = clamp(a, 0.0, 45.0)
            b = (fy * 100.0 + 0.009) * 0.3 + 1.0
            r2 = clamp((b - 1.0) * 5.0, 0.0, 90.0)
            t_y = t_z = 0.0; sz = 1.0
            if b <= 0.0:
                bb = max(b, -5.5); t_y = bb * 0.01; t_z = bb * c(0x1878, lado) * 0.01
                sz = max(1.0 + bb * 0.2, 0.3)
            loc = L(f'dsk_underarm_{s}')
            loc.p = (loc.p[0] + t_x, loc.p[1] + t_y, loc.p[2] + t_z)
            loc.q = qn(qm(loc.q, qm(rotX(r2), rotY(r1))))
            loc.s = (loc.s[0], loc.s[1], sz)                       # el exe PONE la escala z
            out[f'dsk_underarm_{s}'] = (None, loc)
            # ---- UnderarmBackConstraint (sobaco de atras): lugar segun hombro y brazo; escala y puesta
            loc = L(f'dsk_underarm_ba_{s}')
            t_x = clamp((hz - B * 0.8) * -0.075, -5.3, 0.0); t_y = clamp(B * 0.1, -3.5, 0.0)
            t_z = clamp(B * c(0x1880, lado), c(0x1888, lado), c(0x1890, lado))
            loc.p = (loc.p[0] + t_x * 0.01, loc.p[1] + t_y * 0.01, loc.p[2] + t_z * 0.01)
            loc.s = (loc.s[0], clamp(B * 0.01 + 1.0, 0.15, 1.0), loc.s[2])
            out[f'dsk_underarm_ba_{s}'] = (None, loc)
            # ---- PectConstraint (pectoral): giros por el hombro, lugar y, distancia pectoral-codo -> giro y escala x
            loc = L(f'dsk_pectoralis_{s}')
            pp = M['sk_chest'].punto(loc.p)                         # lugar del pectoral ANTES de moverlo
            loc.q = qn(qm(qm(loc.q, rotZ(D(E[sh][2] * 0.15))), rotY(D(E[sh][1] * 0.15))))
            t_y = min(hz * -0.05, 1.5)
            loc.p = (loc.p[0], loc.p[1] - t_y * 0.01, loc.p[2])
            dd = dist(pp, M[fa].p) * 100.0
            r1 = clamp((dd - 42.749) * c(0x1858, lado), c(0x1860, lado), c(0x1868, lado))
            sxp = clamp((dd - c(0x1870, lado)) * 0.075 + 1.0, 0.0, 1.0)
            r2 = clamp(hz * 0.2, 0.0, 10.0)
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.s = (loc.s[0] * sxp, loc.s[1], loc.s[2])
            out[f'dsk_pectoralis_{s}'] = ((lambda m: T((1, 1, 1), m.q, m.p))(M['sk_chest']), loc)
            # ---- ScapulaConstraint (omoplato): distancia al hombro del brazo -> giro Z; distancia al codo -> escala x
            loc = L(f'dsk_scapula_{s}')
            pp = M['sk_chest'].punto(loc.p)
            r = clamp((dist(pp, M[ua].p) * 100.0 - 19.036) * 5.0, -30.0, 20.0)
            sxs = clamp((dist(pp, M[fa].p) * 100.0 - 37.561) * 0.015 + 1.0, 0.75, 1.0)
            loc.q = qn(qm(loc.q, rotZ(r)))
            loc.s = (loc.s[0] * sxs, loc.s[1], loc.s[2])
            out[f'dsk_scapula_{s}'] = ((lambda m: T((1, 1, 1), m.q, m.p))(M['sk_chest']), loc)
        # ---- BellyPosxConstraint (dsk_pos_belly, padre invisible de la panza): lugar por hombros, muslos y panza
        ZL, ZR = mus['l'][1], mus['r'][1]
        for s, lado in LADOS:
            o = OTRO[s]
            ach = D(E['sk_chest'][0]); hyo = D(E[f'sk_shoulder_{s}'][1]); hyx = E[f'sk_shoulder_{o}'][1]
            t_y = clamp(-2.0 - D(E['sk_belly'][2]) * 0.175, 0.0, 1.0)
            Zp, Zq = (ZL, ZR) if lado == 0 else (ZR, ZL)           # muslo propio / otro
            t1 = clamp(hyo * (0.075 if lado == 0 else -0.075), 0.0, 6.0)
            t2 = clamp(D(hyx) * (-0.02 if lado == 0 else 0.02), 0.0, 3.0)
            t3 = clamp((Zq - 45.0) * 0.2, 0.0, 7.0)
            t4 = clamp(((Zp - 45.0) * 0.6 - t3 - 5.0) * 0.1, 0.0, 7.0)
            t_x = t1 + t2 + t4
            t5 = clamp((Zp - 20.0) * 0.35, 0.0, 100.0)
            if lado == 0:
                t_z = clamp((clamp(hyo, 0.0, 20.0) - abs(ach) * 0.7 - t5) * -0.065, 0.0, 2.5)
                r = clamp(Zp * 0.1, 0.0, 3.0)
            else:
                t_z = clamp((t5 + clamp(hyo, -20.0, 0.0) + abs(ach) * 0.7) * c(0x18a0, 1), c(0x18a8, 1), c(0x18b0, 1))
                r = clamp(Zp * c(0x18b8, 1) + c(0x18c0, 1), c(0x18c8, 1), c(0x18d0, 1))
            pos_belly_tx[s] = t_x
            loc = L(f'dsk_pos_belly_{s}')
            loc.p = (loc.p[0] + t_x * 0.01, loc.p[1] + t_y * 0.01, loc.p[2] + t_z * 0.01)
            loc.q = qn(qm(qm(loc.q, rotZ(t_x * -0.5)), rotY(r)))
            out[f'dsk_pos_belly_{s}'] = (None, loc)
        # ---- BellyScaleConstraint (dsk_belly_scale): x puesto por las dos pos_belly, giro y escalas por la panza y los muslos
        eb = D(E['sk_belly'][2])
        loc = L('dsk_belly_scale')
        loc.p = (max((pos_belly_tx['l'] + pos_belly_tx['r']) * 0.5, 0.0) * 0.01, loc.p[1], loc.p[2])   # x PUESTO (la diferencia la absorbe _delta)
        loc.q = qn(qm(loc.q, rotZ(clamp(eb * -0.5, 0.0, 40.0))))
        zav = clamp((ZL + ZR) * 0.5, 0.0, 10.0)
        loc.s = (loc.s[0] * clamp(eb * 0.1 + 7.5, 0.1, 1.0), loc.s[1] * clamp(1.0 - (eb - zav) * 0.015, 1.0, 1.6), loc.s[2])
        out['dsk_belly_scale'] = (None, loc)
        for s, lado in LADOS:
            th = f'sk_thigh_{s}'; P = pos_belly_tx[s]
            ty_, tz_ = D(E[th][1]), D(E[th][2]); cxd = D(E['sk_chest'][0])
            Zo = ZR if lado == 0 else ZL                           # el exe usa el muslo del OTRO lado aca (CONFIRMADO: +0x44 / +0x34)
            # ---- BellyFxConstraint (panza adelante): x y z puestos, giros por el muslo, escala x puesta
            a = max(Zo * 0.8, 0.0); bb = P * 3.0
            if lado == 0:
                x_abs = clamp(((ty_ * 0.1 + tz_) - bb - a) * c(0x18d8, 0) + 5.137, 2.5, 5.137)
                r1 = min((tz_ * 0.25 + ty_) * c(0x18f8, 0), 15.0); S_ = tz_ + ty_
            else:
                x_abs = clamp(((tz_ - ty_ * 0.1) - bb - a) * c(0x18d8, 1) + 5.137, 2.5, 5.137)
                r1 = max((ty_ - tz_ * 0.25) * c(0x18f8, 1), -15.0); S_ = tz_ - ty_
            e_ = clamp(D(E['sk_belly'][2]) * 0.2, -30.0, 0.0)
            r2 = clamp(((tz_ - max(bb, 0.0)) + e_) * 0.6, 0.0, 30.0)
            zz = clamp(Zo * 0.4, 0.0, 90.0)
            z_abs = clamp(c(0x18e0, lado), c(0x18e8, lado), c(0x18f0, lado))
            loc = L(f'dsk_belly_f_{s}')
            loc.p = (x_abs * 0.01, loc.p[1], z_abs * 0.01)            # PUESTOS (ver _delta: se usa la diferencia)
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.s = (clamp(1.0 - ((S_ - zz) - 2.0 * P) * 0.012, 0.3, 1.0), loc.s[1], loc.s[2])
            out[f'dsk_belly_f_{s}'] = (None, loc)
            # ---- BellyOxConstraint (panza al costado)
            y_abs = clamp(cxd * c(0x1900, lado) + 1.249, -7.0, 7.0)
            z_abs = clamp(cxd * c(0x1908, lado) + c(0x1910, lado), c(0x1918, lado), c(0x1920, lado))
            p2 = clamp((P - 2.0) * 10.0, 0.0, 10.0); r2 = clamp((tz_ - p2) * 0.5, -15.0, 20.0)
            if lado == 0:
                r1 = max(ty_, 0.0); sxo = (abs(tz_) * 0.6 + ty_ - 2.0 * P) * c(0x1928, 0) + 1.0
            else:
                r1 = min(ty_, 0.0); sxo = (ty_ - abs(tz_) * 0.6 - 2.0 * P) * c(0x1928, 1) + 1.0
            loc = L(f'dsk_belly_o_{s}')
            loc.p = (0.05972, y_abs * 0.01, z_abs * 0.01)
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.s = (clamp(sxo, 0.5, 1.0), loc.s[1], loc.s[2])
            out[f'dsk_belly_o_{s}'] = (None, loc)
            # ---- BellyBaxConstraint (panza atras)
            x_abs = min(tz_ * 0.1 + 4.932, 4.932); y_abs = min(-11.354 - tz_ * 0.03, -11.354)
            sxb = 1.0 - clamp((abs(tz_ * 0.1) + (P - 1.0)) * 0.03, 0.0, 0.5)
            r1 = abs(ty_) * c(0x1938, lado); r1 = max(r1, 0.0) if lado == 0 else min(r1, 0.0)
            r2 = min(tz_ * 1.5, 0.0)
            loc = L(f'dsk_belly_ba_{s}')
            loc.p = (x_abs * 0.01, y_abs * 0.01, c(0x1930, lado) * 0.01)
            loc.q = qn(qm(qm(loc.q, rotZ(r2)), rotY(r1)))
            loc.s = (sxb, loc.s[1], loc.s[2])
            out[f'dsk_belly_ba_{s}'] = (None, loc)
            # ================= PIERNA
            lg = f'sk_leg_{s}'; kx, ky, kz = E[lg]; kzd = D(kz)
            # ---- KneeConstraint (dsk_knee, rotula): marco = muslo * reposo * (y entero, z al 70 %) de la rodilla; adelante (y)
            #      0.65..3 cm al doblar; giro Z extra hasta 30 grados con la rodilla MUY doblada (z < -125)
            marco = self._marco_reposo_giro(M, lg, q_euler(0.0, ky, kz * 0.7))
            loc = L(f'dsk_knee_{s}')
            loc.p = (loc.p[0], loc.p[1] + clamp(-1.3 - kzd * 0.04, 0.653, 3.0) * 0.01, loc.p[2])
            loc.q = qn(qm(loc.q, rotZ(clamp(-100.0 - kzd * 0.8, 0.0, 30.0))))
            out[f'dsk_knee_{s}'] = (marco, loc)
            # ---- KneebackConstraint (dsk_kneeback, corva): marco = muslo * reposo * (x, y enteros, z al 45 %); escala x crece al doblar
            marco = self._marco_reposo_giro(M, lg, q_euler(kx, ky, kz * 0.45))
            loc = L(f'dsk_kneeback_{s}')
            loc.s = (loc.s[0] * max(1.0 - kzd * 0.012, 1.0), loc.s[1], loc.s[2])
            out[f'dsk_kneeback_{s}'] = (marco, loc)
            # ---- HipConstraint (dsk_hip_l: faldon / cadera): marco = muslo con giro escalado (0.15 hacia Z, 0.2 hacia Y, sin torsion)
            gh, _ = escalar_giro(rel[th], (0.15, 0.2, 0.0))
            marco = self._marco_reposo_giro(M, th, gh)
            loc = L(f'dsk_hip_{s}')
            loc.s = (loc.s[0] * clamp(abs(tz_ * 0.002) + 1.0, 1.0, 1.75), loc.s[1], loc.s[2])
            out[f'dsk_hip_{s}'] = (marco, loc)
            # ---- ThighMainConstraint (dsk_thighmain): marco = muslo con torsion al 40 %; y puesto en 0; escala z por muslo y rodilla
            gt, _ = escalar_giro(rel[th], (1.0, 1.0, 0.4))
            marco = self._marco_reposo_giro(M, th, gt)
            loc = L(f'dsk_thighmain_{s}')
            loc.p = (loc.p[0], 0.0, loc.p[2])
            loc.s = (loc.s[0], loc.s[1], loc.s[2] * min(1.0 - (kzd * 1.5 + max(tz_, 0.0)) * 0.002, 1.2))
            out[f'dsk_thighmain_{s}'] = (marco, loc)
            # ---- LegConstraint (dsk_leg): sigue el giro Z de la rodilla (algo mas que 1:1 al doblar mucho, tope 25 al estirar)
            loc = L(f'dsk_leg_{s}')
            loc.p = (loc.p[0], loc.p[1] + clamp(kzd * 0.1, 0.0, 3.5) * 0.01, loc.p[2])
            g = clamp(kzd, -25.0, 25.0) + (clamp(kzd, -70.0, -25.0) + 25.0) * 1.08 + (clamp(kzd, -180.0, -70.0) + 70.0) * 1.1
            loc.q = qn(qm(loc.q, rotZ(min(g, 25.0))))
            loc.s = (loc.s[0] * clamp(kzd * 0.001 + 1.0, 0.9, 1.0), loc.s[1], loc.s[2])
            m = M[th]; out[f'dsk_leg_{s}'] = (T((1, 1, 1), m.q, m.p), loc)
            # ---- ThighConstraint (dsk_thigh): z segun los dos muslos (y), giro Y contrario al muslo
            a_ = ty_; b_ = D(E[f'sk_thigh_{OTRO[s]}'][1])
            if lado == 0: t_z = clamp((a_ - max(b_, 0.0)) * 0.04, -2.4, 0.0)
            else: t_z = clamp((a_ - min(b_, 0.0)) * c(0x1940, 1) + c(0x1948, 1), c(0x1950, 1), c(0x1958, 1))
            loc = L(f'dsk_thigh_{s}')
            loc.p = (loc.p[0], loc.p[1], loc.p[2] + t_z * 0.01)
            loc.q = qn(qm(loc.q, rotY(clamp(a_ * -0.4, c(0x1960, lado), c(0x1968, lado)))))
            out[f'dsk_thigh_{s}'] = (None, loc)
        return out, None

    # ------------------------------------------------ pose de un cuadro
    def pose(self, cuadro):
        """cuadro = {hueso del rig: (W, p)}: W = giro contra la pose de armado (cuaternion), p = lugar. Devuelve {dsk: T mundo}."""
        M = self._rig(cuadro)
        locs, _ = self._locales(M)
        mundo = {}
        for h in ORDEN:
            marco, loc = locs[h]
            if marco is None: marco = mundo[PADRE[h]] if PADRE[h] in mundo else M[PADRE[h]]
            mundo[h] = componer(marco, self._delta(h, loc))
        return {h: w for h, w in mundo.items() if h not in AUX}

    def _delta(self, h, loc):
        """reposo + (formula ahora - formula en la pose de armado), en los ejes del hueso / de su marco"""
        r = self.local[h]; c0 = self.cero[h][1]
        return T(tuple(r.s[i] * (loc.s[i] / c0.s[i] if c0.s[i] else 1.0) for i in range(3)), qn(qm(r.q, qm(qi(c0.q), loc.q))),
                 tuple(r.p[i] + (loc.p[i] - c0.p[i]) for i in range(3)))

    def matrices(self, mundo):
        """{hueso: 3x4} de piel = mundo * inversa(reposo); v' = M[:, :3] v + M[:, 3], v en la pose de la malla"""
        out = {}
        for h, w in mundo.items():
            r = self.R[h]; A = w.mat(); Ri = q2mat(qi(r.q))
            Lm = [[sum(A[i][k] * Ri[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            t = [A[i][3] - sum(Lm[i][j] * r.p[j] for j in range(3)) for i in range(3)]
            out[h] = [Lm[i] + [t[i]] for i in range(3)]
        return out


# ================================================================ ayuda para el visor (animar.py: W = giros 3x3, J = juntas)
VISOR = {'dsk_hip': 'pelvis', 'sk_belly': 'spine', 'sk_chest': 'chest', 'sk_neck': 'neck', 'sk_head': 'head'}
for _s, _k, _a in (('l', 'L', 'A'), ('r', 'R', 'B')):
    VISOR.update({f'sk_shoulder_{_s}': 'clav' + _k, f'sk_upperarm_{_s}': 'uarm' + _k, f'sk_forearm_{_s}': 'farm' + _k,
                  f'sk_hand_{_s}': 'hand' + _k, f'sk_thigh_{_s}': 'thigh' + _a, f'sk_leg_{_s}': 'knee' + _a, f'sk_foot_{_s}': 'foot' + _a})

def desde_visor(W, J):
    """cuadro con lo que da animar.pose(): W[b] = giro contra la pose de la malla, J[b] = lugar de la articulacion"""
    return {h: (mat2q(W[b]), tuple(J[b])) for h, b in VISOR.items() if b in W and b in J}

def reposo_visor(BIND):
    """pose de armado (giros identidad) con las articulaciones BIND de animar.py"""
    return {h: (None, tuple(BIND[b])) for h, b in VISOR.items() if b in BIND}


# ================================================================ prueba
if __name__ == '__main__':
    BIND = {'pelvis': (0, 0.992, -0.0184), 'spine': (0, 1.0961, 0), 'chest': (0, 1.263, 0.0138), 'neck': (0, 1.532, 0.033),
            'head': (0, 1.640, 0.054), 'thighA': (0.090, 0.960, 0.053), 'kneeA': (0.141, 0.543, 0.088), 'footA': (0.194, 0.107, 0.041),
            'clavL': (0.1051, 1.467, 0.033), 'uarmL': (0.195, 1.467, 0.033), 'farmL': (0.399, 1.262, 0.014), 'handL': (0.603, 1.064, 0.070)}
    for k in list(BIND):
        if k.endswith('A'): BIND[k[:-1] + 'B'] = (-BIND[k][0],) + tuple(BIND[k][1:])
        if k.endswith('L'): BIND[k[:-1] + 'R'] = (-BIND[k][0],) + tuple(BIND[k][1:])
    # lugares reales de shirt_out.fmdl (copia de la PC de Agustin, instalar/20261216_messi_ropa/backup_pc); los que vienen en 0 no van
    LZ = {'dsk_collar': (0.06000, 1.53174, 0.03345), 'dsk_belly_o': (0.17705, 1.04416, 0.05637), 'dsk_belly_f': (0.07344, 1.04940, 0.17040),
          'dsk_deltoid': (0.19500, 1.46705, 0.03347), 'dsk_scapula': (0.06782, 1.40316, -0.09295), 'dsk_belly_ba': (0.09475, 1.03404, -0.06925),
          'dsk_clavicle': (0.01400, 1.50000, 0.09612), 'dsk_trapezius': (0.06298, 1.58307, -0.01667), 'dsk_pectoralis': (0.02703, 1.35654, 0.20185),
          'dsk_hip': (0.0, 0.99208, -0.01836), 'dsk_knee': (0.141, 0.553, 0.12), 'dsk_kneeback': (0.141, 0.543, 0.05)}
    lug = {'dsk_belly_scale': (0.0, 1.09612, 0.0)}
    for s, sg in (('l', 1), ('r', -1)):
        for n, (x, y, z) in LZ.items(): lug[f'{n}_{s}'] = (x * sg, y, z)
    c0 = reposo_visor(BIND)
    rr = Remera(c0, lug)
    # 1) en la pose de armado todo queda exacto
    J0 = {b: BIND[b] for b in BIND}; I3 = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    Wid = {b: I3 for b in BIND}
    m0 = rr.matrices(rr.pose(desde_visor(Wid, J0)))
    err = max(abs(m0[h][i][j] - (I3[i][j] if j < 3 else 0.0)) for h in m0 for i in range(3) for j in range(4))
    print('reposo: error maximo de las matrices %.2e (%d huesos)' % (err, len(m0)))
    [print("  ", h, "%.2e" % max(abs(m0[h][i][j] - (I3[i][j] if j < 3 else 0.0)) for i in range(3) for j in range(4))) for h in m0 if max(abs(m0[h][i][j] - (I3[i][j] if j < 3 else 0.0)) for i in range(3) for j in range(4)) > 1e-9]
    assert err < 1e-7
    # 2) angulos en la pose de armado: brazo a 45 = cero de las formulas del brazo (A = angY +- 45)
    M0 = rr._rig(desde_visor(Wid, J0))
    print('brazo en la pose de armado: A (angY +- 45) izq %.1f der %.1f (0 = neutro del exe)' % (M0['_brazo']['l'][0], M0['_brazo']['r'][0]))
    fx, fy, _ = qrot(qi(M0['sk_chest'].q), tuple(BIND['farmL'][i] - BIND['chest'][i] for i in range(3)))
    print('codo en ejes del pecho: x (altura) %.1f cm, y (adelante) %.1f cm' % (fx * 100, fy * 100))
    # 3) poses: subir el brazo izquierdo a la T, doblar la rodilla 130, inclinar el torso
    import numpy as np
    def Rm(eje, g):
        q = qeje(unit(eje), g); return q2mat(q)
    def cuadro_con(cambios):
        W = {b: I3 for b in BIND}; J = dict(J0)
        for b, (eje, g) in cambios.items():
            W[b] = Rm(eje, g)
        # juntas encadenadas (como animar.pose)
        cad = [('thighA', 'kneeA'), ('kneeA', 'footA'), ('thighB', 'kneeB'), ('kneeB', 'footB'), ('clavL', 'uarmL'), ('uarmL', 'farmL'),
               ('farmL', 'handL'), ('clavR', 'uarmR'), ('uarmR', 'farmR'), ('farmR', 'handR'), ('spine', 'chest'), ('chest', 'neck'), ('neck', 'head')]
        for a, b in cad:
            J[b] = tuple(np.array(J[a]) + np.array(W[a]) @ (np.array(BIND[b]) - np.array(BIND[a])))
        return desde_visor(W, J)
    def mov(m, h):
        M_ = np.array(m[h]); return 100 * np.linalg.norm(M_[:, :3] @ np.array(rr.R[h].p) + M_[:, 3] - np.array(rr.R[h].p))
    for nombre, cam in (('brazo izq arriba 45 (a la T)', {'uarmL': ((0, 0, 1), 45), 'farmL': ((0, 0, 1), 45), 'handL': ((0, 0, 1), 45)}),
                        ('brazo izq adelante 60', {'uarmL': ((0, -1, 0), -60), 'farmL': ((0, -1, 0), -60)}),
                        ('rodilla izq doblada 130', {'kneeA': ((1, 0, 0), 130), 'footA': ((1, 0, 0), 130)}),
                        ('muslo izq adelante 70', {'thighA': ((1, 0, 0), -70), 'kneeA': ((1, 0, 0), -70), 'footA': ((1, 0, 0), -70)}),
                        ('torso doblado adelante 30', {'spine': ((1, 0, 0), 30), 'chest': ((1, 0, 0), 30), 'neck': ((1, 0, 0), 30)})):
        cu = cuadro_con(cam); M = rr._rig(cu); m = rr.matrices(rr.pose(cu))
        ex = M['_eul']
        print('  %-28s brazo A/B/C %s  rodilla z %.0f  muslo angZ %.0f' % (nombre, tuple(round(v) for v in M['_brazo']['l']),
              math.degrees(ex['sk_leg_l'][2]), M['_muslo']['l'][1]))
        print('      se movieron (cm, contra seguir rigido al padre no se mide; aca contra el reposo):',
              ', '.join('%s %.1f' % (h.replace('dsk_', ''), mov(m, h)) for h in ('dsk_deltoid_l', 'dsk_underarm_l', 'dsk_pectoralis_l',
                        'dsk_knee_l', 'dsk_kneeback_l', 'dsk_belly_f_l', 'dsk_sternum_l', 'dsk_collar_l')))
    print('PRUEBA OK')
