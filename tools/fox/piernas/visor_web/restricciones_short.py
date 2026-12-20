# restricciones_short.py - el short (ruedo dsk_hem_* y dsk_pants_*) sigue a las piernas COMO LO HACE EL JUEGO: sin fisica, solo con
# las "restricciones" (huesos guiados) del exe de PES 2021 1.07.02, que miran como esta el muslo / la rodilla en el cuadro de la
# animacion (gani) y acomodan los huesos del short.
#
# (20/12, pedido de Agustin en el hilo de modelado: "podes hacer que el short siga como lo haria el juego no con fisica si no el
#  movimiento gani"). Es una RECONSTRUCCION leida del exe (decompilado + desensamblado), no el codigo de Konami.
#
# Marcas: CONFIRMADO = leido tal cual en el exe. INFERIDO = deducido (no se ve directo). NO SE = no se pudo saber.
#
# ---------------------------------------------------------------- de donde sale cada cosa (CONFIRMADO salvo donde dice)
#   Armado (que hueso usa cada pieza): FUN_141a6cd80, la tabla con nombres que arma todas las restricciones del cuerpo:
#     dsk_hem_l        HemConstraint      padre sk_thigh_l   usa sk_leg_l, sk_leg_r, ThighResolver          (vf4 0x141a5ad80)
#     dsk_hem_o_l      ParentConstraint   padre dsk_hem_l    (vf4 vacia: sigue al padre tal cual)            (vf4 0x141b42640)
#     dsk_hem_f_l      HemFxConstraint    padre dsk_hem_l    usa sk_thigh_l, sk_leg_l, dsk_hem_l             (vf4 0x141a5b880)
#     dsk_hem_i_l      HemIxConstraint    padre dsk_hem_l    usa sk_thigh_l, dsk_hem_l                       (vf4 0x141a5bf20)
#     dsk_hem_ba_l     HemBaxConstraint   padre dsk_hem_l    usa dsk_hip, sk_leg_l, dsk_hem_l                (vf4 0x141a5a980)
#     dsk_hem_o_fake_l HemODelayxConstr.  padre dsk_hem_o_l  usa dsk_hem_l                                   (vf4 0x141a5c0a0)
#     dsk_hem_i_fake_l ParentConstraint   padre dsk_hem_i_l
#     dsk_pants_l      PantsConstraint    padre dsk_hip      usa sk_thigh_l, sk_leg_l                        (vf4 0x141a5dd30)
#     (igual _r con lado 1; el dsk_hem del otro lado usa sk_leg_r, sk_leg_l al reves)
#     ThighResolver (vf3 0x141a729e0): angulos del muslo izquierdo y derecho, en grados.
#   Ciclo por hueso: CharacterConstraint::vf3 0x141a6f2b0 = marco = mundo del padre; vf4(marco, local) cambia los dos; mundo del
#     hueso = marco * local (FUN_141a69e60 / FUN_141a4e4c0), giro normalizado.
#   Local de reposo: Constraint_Bind 0x141a6b4f0 = inversa(reposo del padre) * reposo del hueso.
#   Giro relativo de un hueso (FUN_1419f7fe0): rel = (padre_mundo * reposo_local)^-1 * mundo  -> angulos FUN_1419f6e20 (x, y, z).
#   Escalar un giro por eje (FUN_141a514c0) y angulo de torsion con signo (FUN_141a547b0): ver escalar_giro() y torsion().
#   Constantes por lado: tablas DAT_142ab1970..0x142ab1a04 y 0x142ab3900 / 0x142ab3940 / 0x1425b1af8 ... (leidas de la base Ghidra
#   del exe; las del lado 0 coinciden con los numeros escritos a mano en el codigo del lado 0, asi se comprobo la lectura).
#
# ---------------------------------------------------------------- lo que NO se sabe y como se resolvio aca
#   1. Ejes de reposo de los huesos del juego (INFERIDO): las formulas ponen lugares absolutos en el marco local del hueso (ruedo
#      de adentro a 15.5 cm en x, el de atras a -15 cm en y). Con los ejes del modelo (x izquierda, y arriba, z adelante; los gani
#      de Konami tienen todos los huesos con esos ejes en reposo) esos numeros no caen sobre el short del modelo. Por eso hay dos
#      modos:
#        modo='delta' (el del visor, por defecto): el short parte EXACTO de su reposo (fmdl) y se le suma solo lo que la formula del
#          juego CAMBIA respecto de la pose de reposo (lugar, giro, escala). Con la pierna en reposo da el reposo tal cual.
#        modo='exe': los numeros tal cual el exe (para cuando tengamos los ejes de reposo reales del esqueleto del juego).
#   2. Marcas de altura (NO SE): HemConstraint corre el ruedo hasta +3 / -6 cm segun la altura de dos puntos del esqueleto con
#      numero 0 y 9 (izq) / 6 (der) (lista en el rig, FUN_1419f65a0). No se sabe que puntos son: se pasan con 'marcas' o no se usan.
#   3. Escala de cuerpo del padre (INFERIDO): el juego multiplica la escala del marco por 3 numeros del hueso padre (+0x28..0x30,
#      probablemente la contextura del jugador). Aca valen 1.
#   4. Bandera +0x78 del short (INFERIDO): solo elige entre dos formas de multiplicar padre * local (cuaternion o matriz); el resultado
#      es el mismo salvo con escalas raras. Aca: siempre la de matriz (escala por eje bien aplicada).
#
# Uso:
#   import restricciones_short as RS
#   rs = RS.Short(reposo)            # reposo = {hueso: (q, p)} en el mundo del modelo (q = x, y, z, w). Ver Short.__init__.
#   mundo = rs.pose(cuadro)          # cuadro = {'dsk_hip': (q, p), 'sk_thigh_l': ..., 'sk_leg_l': ..., 'sk_thigh_r': ..., 'sk_leg_r': ...}
#   M = rs.matrices(mundo)           # {hueso: 3x4} para la piel: v' = M[:, :3] @ v + M[:, 3] (v en la pose de la malla)
#   En el visor (animar.py): RS.desde_visor(W, J, BIND, reposo_short) arma el cuadro con las matrices W y juntas J de pose().
#   python3 restricciones_short.py   -> prueba con poses de ejemplo.
import math

# ================================================================ cuaterniones (x, y, z, w), producto de Hamilton, v' = q v q*
def qm(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)
def qi(q): return (-q[0], -q[1], -q[2], q[3])
def qn(q):
    n = math.sqrt(sum(x * x for x in q))
    return (0.0, 0.0, 0.0, 1.0) if n == 0 else tuple(x / n for x in q)
def qrot(q, v):
    x, y, z, w = q; vx, vy, vz = v
    tx = 2 * (y * vz - z * vy); ty = 2 * (z * vx - x * vz); tz = 2 * (x * vy - y * vx)
    return (vx + w * tx + y * tz - z * ty, vy + w * ty + z * tx - x * tz, vz + w * tz + x * ty - y * tx)
def qeje(eje, grados):
    h = math.radians(grados) * 0.5; s = math.sin(h)
    return (eje[0] * s, eje[1] * s, eje[2] * s, math.cos(h))
def rotY(g): return qeje((0, 1, 0), g)
def rotZ(g): return qeje((0, 0, 1), g)
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def unit(v):
    n = math.sqrt(dot(v, v)); return (0.0, 0.0, 0.0) if n == 0 else tuple(x / n for x in v)
def clamp(v, lo, hi): return lo if v < lo else hi if v > hi else v
def mat2q(m):   # matriz 3x3 (filas) -> cuaternion
    m00, m01, m02 = m[0]; m10, m11, m12 = m[1]; m20, m21, m22 = m[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2; return qn(((m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, 0.25 * s))
    if m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2; return qn((0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s))
    if m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2; return qn(((m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s))
    s = math.sqrt(1.0 + m22 - m00 - m11) * 2; return qn(((m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s))
def q2mat(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)   # DAT_142547e50 / e60 / e70 (CONFIRMADO)

def arco(a, b):
    """giro mas corto que lleva el vector a al b (las dos funciones del exe lo arman igual)"""
    d = dot(a, b)
    if (a[0] + b[0]) ** 2 + (a[1] + b[1]) ** 2 + (a[2] + b[2]) ** 2 >= 1e-6:
        c = cross(a, b); k = math.sqrt(d * 2.0 + 2.0)
        return (c[0] / k, c[1] / k, c[2] / k, k * 0.5)
    # opuestos: media vuelta sobre un eje perpendicular (el exe elige el eje de la componente mas chica)
    ax = [abs(a[0]), abs(a[1]), abs(a[2])]
    e = X if ax[0] <= ax[1] and ax[0] <= ax[2] else (Y if ax[1] <= ax[2] else Z)
    c = unit(cross(a, e)); return (c[0], c[1], c[2], 0.0)

def torsion(q, a, b):
    """FUN_141a547b0 (CONFIRMADO): angulo (radianes, con signo) que q gira alrededor del eje a, despues de quitarle el 'swing'.
    Se mide con un segundo eje b: b girado solo por el swing contra b girado por q. Positivo = mano derecha sobre el eje girado."""
    a2 = qrot(q, a); b2 = qrot(q, b)
    bs = qrot(arco(a, a2), b)
    ang = math.acos(clamp(dot(bs, b2), -1.0, 1.0))
    n = unit(cross(b2, bs))
    if abs(a2[0] - n[0]) <= 0.001 and abs(a2[1] - n[1]) <= 0.001 and abs(a2[2] - n[2]) <= 0.001:
        ang = -ang
    return ang

def escalar_giro(q, s):
    """FUN_141a514c0 (CONFIRMADO): separa q en 'swing' (lleva el eje X a donde lo deja q) y 'torsion' (alrededor de X) y los
    achica: torsion * s[2]; swing hacia Z * s[0], hacia Y * s[1] (mezcla segun hacia donde fue). Devuelve (giro, angulos) con
    angulos = (swing alrededor de Y, swing alrededor de Z, torsion escalada) en radianes (lo que usa el ThighResolver)."""
    sx, sy, sz = s
    tw = torsion(q, X, Y) * sz
    v = qrot(q, X)
    t = sx
    if dot(v, v) > 0.001:
        n = unit((0.0, v[1], v[2]))
        t = sx - (sx - sy) * abs(dot(n, Y))
    sw = arco(X, v)
    if sw[3] < 0: sw = tuple(-c for c in sw)
    w = abs(sw[3])
    if w < 0.999:                      # slerp de identidad a sw con fraccion t
        th = math.acos(w); k0 = math.sin((1 - t) * th) / math.sin(th); k1 = math.sin(t * th) / math.sin(th)
    else:                              # casi identidad: mezcla lineal (como el exe, sin normalizar)
        k0, k1 = 1 - t, t
    swt = (k1 * sw[0], k1 * sw[1], k1 * sw[2], k0 + k1 * sw[3])
    giro = qm(swt, qeje(X, math.degrees(tw)))      # = giro(eje X girado por swt, tw) * swt
    angulos = (torsion(swt, Y, Z), torsion(swt, Z, X), tw)
    return giro, angulos

def euler(q):
    """FUN_1419f6e20 (CONFIRMADO): (x, y, z) en radianes; x = atan2(2(yz+wx), w2-x2-y2+z2), y = asin(2(wy-xz)), z = atan2(2(wz+xy), ...)"""
    x, y, z, w = q
    ex = math.atan2(2 * (y * z + w * x), w * w - x * x - y * y + z * z)
    ey = math.asin(clamp(2 * (w * y - x * z), -1.0, 1.0))
    ez = math.atan2(2 * (w * z + x * y), w * w + x * x - y * y - z * z)
    return ex, ey, ez

# ================================================================ transformaciones (escala s, giro q, lugar p) como en el exe
class T:
    __slots__ = ('s', 'q', 'p')
    def __init__(self, s=(1.0, 1.0, 1.0), q=(0.0, 0.0, 0.0, 1.0), p=(0.0, 0.0, 0.0)):
        self.s = tuple(s); self.q = tuple(q); self.p = tuple(p)
    def copia(self): return T(self.s, self.q, self.p)
    def punto(self, v):     # marco * v (FUN_141a69e60: escala del marco, giro, lugar)
        r = qrot(self.q, (self.s[0] * v[0], self.s[1] * v[1], self.s[2] * v[2]))
        return (self.p[0] + r[0], self.p[1] + r[1], self.p[2] + r[2])
    def mat(self):          # 3x4 con escala del hueso aplicada en sus ejes locales
        R = q2mat(self.q)
        return [[R[i][j] * self.s[j] for j in range(3)] + [self.p[i]] for i in range(3)]

def componer(marco, local):
    """mundo = marco * local (CharacterConstraint::vf3)"""
    return T((marco.s[0] * local.s[0], marco.s[1] * local.s[1], marco.s[2] * local.s[2]),
             qn(qm(marco.q, local.q)), marco.punto(local.p))

def inversa_por(a, b):
    """local de b visto desde a (reposo: Constraint_Bind). Sin escala (el reposo no tiene)."""
    qa = qi(a.q); d = (b.p[0] - a.p[0], b.p[1] - a.p[1], b.p[2] - a.p[2])
    return T((1.0, 1.0, 1.0), qn(qm(qa, b.q)), qrot(qa, d))

# ================================================================ tablas por lado [izquierdo (0), derecho (1)]  (CONFIRMADO)
MARCA_LADO   = (9, 6)            # DAT_142ab1970: numero del punto del rig que se compara con el punto 0 (NO SE que punto es)
HEM_MUL      = (-0.5, -0.5)      # DAT_142ab1978  (lado 1 de HemConstraint; el lado 0 tiene su propia cuenta escrita en el codigo)
HEM_SUMA     = (0.0, 0.0)        # DAT_142ab1980
HEM_MIN      = (0.0, -2.0)       # DAT_142ab1988
HEM_MAX      = (2.0, 0.0)        # DAT_142ab1990
BAX_MIN      = (0.0, -10.0)      # DAT_142ab1998
BAX_MAX      = (10.0, 0.0)       # DAT_142ab19a0
IX_MUL       = (-0.15, 0.15)     # DAT_142ab19a8
FX_MUL       = (1.0, -1.0)       # DAT_142ab19b0
FX_SUMA      = (7.0, -7.0)       # DAT_142ab19b8
FX_MIN       = (0.0, -7.0)       # DAT_142ab19c0
FX_MAX       = (7.0, 0.0)        # DAT_142ab19c8
OD_MUL       = (0.02, -0.02)     # DAT_142ab19d0
OD_SUMA      = (0.231, -0.114)   # DAT_142ab19d8
OD_MIN       = (0.23, -2.0)      # DAT_142ab19e0
OD_MAX       = (1.0, -0.114)     # DAT_142ab19e8
OD_GMUL      = (0.6, -0.6)       # DAT_142ab19f0
OD_GMIN      = (-15.0, 0.0)      # DAT_142ab19f8
OD_GMAX      = (0.0, 15.0)       # DAT_142ab1a00
# PantsConstraint: giros fijos que el exe arma una sola vez (DAT_1437dc0d0 / 0f0 / 100 / 110 / 120, decompilado de su arranque)
PANTS_K = (-0.5416751, -0.45451903, -0.54167515, 0.45451897)
PANTS_B = ((0.47865, -0.52047, -0.47875, 0.52038), (0.47875, -0.52038, -0.47865, 0.52047))
PANTS_C = ((0.004514, -0.007284, -0.003248, 0.99996), (-0.004514, 0.007284, -0.003248, 0.99996))
PANTS_ESCALA_GIRO = (0.2, 0.0, 0.0)   # 0x142ab3940
PANTS_DIST0 = 49.527                  # 0x142ab3900 (cm: largo de reposo cadera del short -> rodilla)
HEM_DIST0 = 28.254                    # cm: rodilla a rodilla en reposo (escrito en el codigo)

LADOS = (('l', 0), ('r', 1))
HUESOS_SALIDA = [f'dsk_{n}_{s}' for s, _ in LADOS for n in ('hem', 'hem_o', 'hem_f', 'hem_i', 'hem_ba', 'hem_o_fake', 'hem_i_fake', 'pants')]
PADRE = {}
for s, _ in LADOS:
    PADRE.update({f'dsk_hem_{s}': f'sk_thigh_{s}', f'dsk_hem_o_{s}': f'dsk_hem_{s}', f'dsk_hem_f_{s}': f'dsk_hem_{s}',
                  f'dsk_hem_i_{s}': f'dsk_hem_{s}', f'dsk_hem_ba_{s}': f'dsk_hem_{s}', f'dsk_hem_o_fake_{s}': f'dsk_hem_o_{s}',
                  f'dsk_hem_i_fake_{s}': f'dsk_hem_i_{s}', f'dsk_pants_{s}': 'dsk_hip',
                  f'sk_thigh_{s}': 'dsk_hip', f'sk_leg_{s}': f'sk_thigh_{s}'})   # padres de los muslos / rodillas en el rig (gani)


class Short:
    def __init__(self, reposo, modo='delta', ejes_juego=None):
        """reposo = {hueso: (q, p)} en el mundo del modelo, en la pose de la malla (la del fmdl), para dsk_hip, sk_thigh_*, sk_leg_*
        y los huesos del short (dsk_hem_*, dsk_hem_*_fake, dsk_pants_*). Si falta el giro (q = None) va identidad.
        Ejes de reposo de los huesos en el rig del juego (los necesita la formula, que trabaja en esos ejes):
          - sk_* y dsk_hip: identidad (CONFIRMADO: body_high_skel.ask / body_anim_skel.ask de dt13_all.cpk traen giro (0,0,0,1)).
          - dsk_hem_* (todos): x = a lo largo del muslo (sk_thigh -> sk_leg en la pose de la malla), y = adelante, z = x * y (hacia
            adentro en la izquierda, hacia afuera en la derecha). INFERIDO de los lugares del fmdl del short (pants_001, el mismo en
            los dos lados) y COMPROBADO con los numeros del exe: dsk_hem_i queda a 15.5 cm sobre x (el exe pone 15.5) y a 0.16 cm
            en y (el exe pone 0.05); dsk_hem_ba queda a -12 cm en y (el exe la lleva a -15).
          - dsk_pants_*: el exe le REEMPLAZA el giro (K*B*S*C*Z*Y), asi que su eje de reposo es esa cuenta con las piernas quietas
            (CONFIRMADO; da ~180 grados sobre un eje casi vertical).
        ejes_juego = {hueso: q} reemplaza cualquiera de esos ejes."""
        self.modo = modo
        self.R = {h: T((1, 1, 1), qn(q) if q is not None else (0, 0, 0, 1), p) for h, (q, p) in reposo.items()}
        for s, _ in LADOS:                                   # ejes del ruedo en el rig del juego (ver arriba)
            th, lg = self.R.get(f'sk_thigh_{s}'), self.R.get(f'sk_leg_{s}')
            if th is None or lg is None: continue
            ex = unit(tuple(lg.p[i] - th.p[i] for i in range(3)))
            ey = unit(tuple(Z[i] - dot(Z, ex) * ex[i] for i in range(3))); ez = cross(ex, ey)
            E = mat2q([[ex[0], ey[0], ez[0]], [ex[1], ey[1], ez[1]], [ex[2], ey[2], ez[2]]])
            for h in self.R:
                if h.startswith('dsk_hem') and h.endswith('_' + s): self.R[h].q = E
        for h, q in (ejes_juego or {}).items():
            if h in self.R: self.R[h].q = qn(q)
        self.local = {h: inversa_por(self.R[PADRE[h]], self.R[h]) for h in HUESOS_SALIDA if h in self.R}
        self.faltan = [h for h in HUESOS_SALIDA if h not in self.R]
        cuadro0 = {h: (self.R[h].q, self.R[h].p) for h in ('dsk_hip', 'sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r')}
        self.cero = self._locales(self._mundo_rig(cuadro0), None)[0]   # lo que da la formula con las piernas en reposo
        for s, _ in LADOS:
            h = f'dsk_pants_{s}'
            if h in self.R and h not in (ejes_juego or {}):
                self.R[h].q = qn(qm(self.R['dsk_hip'].q, self.cero[h][1].q))
                self.local[h] = inversa_por(self.R['dsk_hip'], self.R[h])
                self.cero = self._locales(self._mundo_rig(cuadro0), None)[0]

    # ------------------------------------------------ huesos de la animacion (los que trae el gani) y sus giros relativos
    def _mundo_rig(self, cuadro):
        M = {h: T((1, 1, 1), qn(q), p) for h, (q, p) in cuadro.items()}
        rel = {}
        for h in ('sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r'):
            P = M[PADRE[h]]; reposo_local = qm(qi(self.R[PADRE[h]].q), self.R[h].q)
            rel[h] = qn(qm(qi(qm(P.q, reposo_local)), M[h].q))                     # FUN_1419f7fe0
        M['_rel'] = rel
        M['_eul'] = {h: euler(r) for h, r in rel.items()}
        M['_res'] = {s: tuple(math.degrees(a) for a in escalar_giro(rel[f'sk_thigh_{s}'], (1, 1, 1))[1]) for s, _ in LADOS}
        return M                                                                    # ThighResolver: (angY, angZ, torsion) en grados

    # ------------------------------------------------ las restricciones: devuelven (marco, local) por hueso, en el orden del exe
    def _locales(self, M, marcas):
        out = {}; hem = {}
        for s, lado in LADOS:
            th, lg, lgo = f'sk_thigh_{s}', f'sk_leg_{s}', 'sk_leg_' + ('r' if s == 'l' else 'l')
            angY, angZ, tw = M['_res'][s]
            # ---- HemConstraint (dsk_hem): marco = muslo con media torsion; local con giro / escala segun piernas
            g, _ = escalar_giro(M['_rel'][th], (1.0, 1.0, 0.5))
            P = M[PADRE[th]]; reposo_local = qm(qi(self.R[PADRE[th]].q), self.R[th].q)
            marco = T((1, 1, 1), qn(qm(qm(P.q, reposo_local), g)), M[th].p)
            loc = self.local.get(f'dsk_hem_{s}', T()).copia()
            off = 0.0
            if marcas is not None and 0 in marcas and MARCA_LADO[lado] in marcas:   # NO SE que puntos son (ver arriba)
                dy = (marcas[0][1] - marcas[MARCA_LADO[lado]][1]) * 100.0
                if abs(dy) > 1.1920929e-07:
                    off = clamp(dy * -0.15, 0.0, 3.0) if dy < 0 else clamp(dy * -0.4, -6.0, 0.0)
                loc.p = (loc.p[0] + off * 0.01, loc.p[1], loc.p[2])
            d = math.dist(M[lg].p, M[lgo].p)                      # rodilla a rodilla (m) -> se guarda para los hijos (+0xc0)
            if lado == 0:
                a = max(angZ * -0.07, 0.0); b = max(angY * -0.2, 0.0)
                gy = clamp(-((tw - a) - b) * 0.5, 0.0, 2.0)
            else:
                a = max(angZ * -0.07, 0.0); b = max(angY * 0.2, 0.0)
                gy = clamp((abs(tw) + a + b) * HEM_MUL[lado] + HEM_SUMA[lado], HEM_MIN[lado], HEM_MAX[lado])
            e = d * 100.0 - HEM_DIST0
            gz = clamp(e * 0.06, 0.0, 8.0)
            sx = clamp(e * -0.01 + 1.15, 0.75, 1.0)
            rodilla_z = math.degrees(M['_eul'][lg][2])
            syz = max((rodilla_z + 75.0) * -0.0025, 0.0) + clamp(1.0 - off * 0.025, 1.0, 1.09)
            syz = clamp(syz, 1.0, 1.09)
            loc.q = qn(qm(qm(loc.q, rotZ(gz)), rotY(gy)))
            loc.s = (loc.s[0] * sx, loc.s[1] * syz, loc.s[2] * syz)
            out[f'dsk_hem_{s}'] = (marco, loc)
            hem[s] = dict(angY=angY, angZ=angZ, tw=tw, d=d)
            # ---- ParentConstraint: dsk_hem_o y dsk_hem_i_fake siguen al padre sin cambios
            out[f'dsk_hem_o_{s}'] = (None, self.local.get(f'dsk_hem_o_{s}', T()).copia())
            # ---- HemFxConstraint (dsk_hem_f): giro Z por abrir el muslo, giro Y casi fijo de 7 grados
            muslo_z = math.degrees(M['_eul'][th][2])
            g130 = clamp(muslo_z * -0.1, 0.0, 2.0)
            zc = clamp(muslo_z, -90.0, 0.0)
            if lado == 0: gfy = clamp((angY - zc) + 7.0, 0.0, 7.0)
            else: gfy = clamp((abs(angY) + zc) * FX_MUL[lado] + FX_SUMA[lado], FX_MIN[lado], FX_MAX[lado])
            loc = self.local.get(f'dsk_hem_f_{s}', T()).copia()
            loc.q = qn(qm(qm(loc.q, rotZ(g130)), rotY(gfy)))
            out[f'dsk_hem_f_{s}'] = (None, loc)
            # ---- HemIxConstraint (dsk_hem_i): lugar x, y puesto (no sumado) segun los angulos del muslo
            sx_d = clamp((d * 100.0 - HEM_DIST0) * -0.01 + 1.15, 0.7, 1.0)
            loc = self.local.get(f'dsk_hem_i_{s}', T()).copia()
            ix = clamp(angY * IX_MUL[lado] + 15.5, 8.0, 15.5)
            iy = clamp(0.05 - angZ * 0.05, -3.0, 0.05)
            loc.p = (ix * 0.01, iy * 0.01, loc.p[2])
            loc.s = (sx_d, loc.s[1], loc.s[2])                 # el exe PONE la escala x (no la multiplica)
            out[f'dsk_hem_i_{s}'] = (None, loc)
            # ---- HemBaxConstraint (dsk_hem_ba): y fija en -15 cm (los dos topes del exe son -15), giro Y por la torsion
            loc = self.local.get(f'dsk_hem_ba_{s}', T()).copia()
            by = clamp(-12.0 - angZ * 0.05, -15.0, -15.0)          # CONFIRMADO: min y max del exe son los dos -15
            loc.p = (loc.p[0], by * 0.01, loc.p[2])
            gby = clamp(tw * 0.15, BAX_MIN[lado], BAX_MAX[lado])
            loc.q = qn(qm(loc.q, rotY(gby)))
            loc.s = (sx_d, loc.s[1], loc.s[2])
            out[f'dsk_hem_ba_{s}'] = (None, loc)
            # ---- HemODelayxConstraint (dsk_hem_o_fake): empuja z segun torsion / abrir; el giro Y siempre queda en 0 (topes del exe)
            if lado == 0: vz = clamp((abs(tw * 8.0) + angZ) * 0.02 + 0.231, 0.23, 1.0)
            else: vz = clamp((abs(angZ) - tw * 8.0) * OD_MUL[lado] + OD_SUMA[lado], OD_MIN[lado], OD_MAX[lado])
            loc = self.local.get(f'dsk_hem_o_fake_{s}', T()).copia()
            loc.p = (loc.p[0], loc.p[1], loc.p[2] + vz * 0.01)
            god = clamp(abs(tw) * OD_GMUL[lado], OD_GMIN[lado], OD_GMAX[lado])  # = 0 siempre (CONFIRMADO por las tablas)
            loc.q = qn(qm(loc.q, rotY(god)))
            out[f'dsk_hem_o_fake_{s}'] = (None, loc)
            out[f'dsk_hem_i_fake_{s}'] = (None, self.local.get(f'dsk_hem_i_fake_{s}', T()).copia())
            # ---- PantsConstraint (dsk_pants): cuelga de dsk_hip; se acorta y gira cuando la rodilla se acerca (pierna arriba)
            marco = M['dsk_hip']
            loc = self.local.get(f'dsk_pants_{s}', T()).copia()
            pp = marco.punto(loc.p)
            dp = math.dist(pp, M[lg].p); e = dp * 100.0 - PANTS_DIST0
            loc.p = (loc.p[0], loc.p[1] + clamp(e * -0.1, 0.0, 3.0) * 0.01, loc.p[2])
            g1 = clamp(-e - 7.0, 0.0, 15.0)
            mz = math.degrees(M['_eul'][th][2])
            g2 = max(mz * 1.25, 0.0)
            S, _ = escalar_giro(M['_rel'][th], PANTS_ESCALA_GIRO)
            q = qm(qm(qm(qm(qm(PANTS_K, PANTS_B[lado]), S), PANTS_C[lado]), rotZ(g2)), rotY(g1))
            loc.q = qn(q)                                           # el exe REEMPLAZA el giro (no parte del reposo)
            px = clamp((dp * 100.0 - PANTS_DIST0) * 0.05 + 1.0, 0.2, 1.0)
            py = clamp(1.0 - mz * 0.01, 0.1, 1.0)
            loc.s = (loc.s[0] * px, loc.s[1] * py, loc.s[2])
            out[f'dsk_pants_{s}'] = (marco, loc)
        return out, hem

    def pose(self, cuadro, marcas=None):
        """cuadro = {'dsk_hip', 'sk_thigh_l', 'sk_leg_l', 'sk_thigh_r', 'sk_leg_r': (q, p)} en el mundo del modelo.
        Devuelve {hueso: T} (mundo) para los huesos del short que esten en el reposo."""
        M = self._mundo_rig(cuadro)
        locs, self.ultimo = self._locales(M, marcas)
        mundo = {}
        for h in HUESOS_SALIDA:               # orden del exe: dsk_hem antes que sus hijos
            if h not in locs or h not in self.R: continue
            marco, loc = locs[h]
            if self.modo == 'delta':
                loc = self._delta(h, loc)
            if marco is None: marco = mundo[PADRE[h]]   # hijos: el marco es el mundo del padre ya calculado
            mundo[h] = componer(marco, loc)
        return mundo

    def _delta(self, h, loc):
        """modo delta: reposo del fmdl + (formula ahora - formula en reposo), todo en los ejes del rig del juego (local / padre)"""
        r = self.local[h]; c = self.cero[h][1]
        return T(tuple(r.s[i] * (loc.s[i] / c.s[i] if c.s[i] else 1.0) for i in range(3)), qn(qm(r.q, qm(qi(c.q), loc.q))),
                 tuple(r.p[i] + (loc.p[i] - c.p[i]) for i in range(3)))

    def matrices(self, mundo):
        """{hueso: 3x4} de piel: mundo * inversa(reposo). v' = M[:, :3] v + M[:, 3], con v en la pose de la malla."""
        out = {}
        for h, w in mundo.items():
            r = self.R[h]; A = w.mat(); Ri = q2mat(qi(r.q))
            L = [[sum(A[i][k] * Ri[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            t = [A[i][3] - sum(L[i][j] * r.p[j] for j in range(3)) for i in range(3)]
            out[h] = [L[i] + [t[i]] for i in range(3)]
        return out


# ================================================================ ayuda para el visor (animar.py: W = giros 3x3, J = juntas)
def desde_visor(W, J):
    """arma el cuadro con lo que calcula animar.pose(): A = izquierda (_l), B = derecha (_r); 'pelvis' = dsk_hip.
    Los giros W del visor ya son 'mundo contra la pose de la malla', asi que el reposo de estos huesos va con giro identidad."""
    c = {'dsk_hip': (mat2q(W['pelvis']), tuple(J['pelvis']))}
    for s, k in (('l', 'A'), ('r', 'B')):
        c[f'sk_thigh_{s}'] = (mat2q(W['thigh' + k]), tuple(J['thigh' + k]))
        c[f'sk_leg_{s}'] = (mat2q(W['knee' + k]), tuple(J['knee' + k]))
    return c

def reposo_visor(BIND, lugares_short):
    """BIND de animar.py + {hueso del short: lugar en el mundo del fmdl} -> reposo para Short()"""
    r = {'dsk_hip': (None, BIND['pelvis'])}
    for s, k in (('l', 'A'), ('r', 'B')):
        r[f'sk_thigh_{s}'] = (None, BIND['thigh' + k]); r[f'sk_leg_{s}'] = (None, BIND['knee' + k])
    for h, p in lugares_short.items(): r[h] = (None, tuple(p))
    return r


# ================================================================ prueba con poses de ejemplo
if __name__ == '__main__':
    BIND = {'pelvis': (0, 0.992, -0.0184), 'thighA': (0.090, 0.960, 0.053), 'kneeA': (0.141, 0.543, 0.088),
            'thighB': (-0.090, 0.960, 0.053), 'kneeB': (-0.141, 0.543, 0.088)}
    # lugares reales del short del juego (pants_001.fmdl, copia de la PC de Agustin; el _r es el espejo en x). dsk_hem_o_fake viene
    # en 0 colgado de dsk_hem_o (usa el lugar de dsk_hem_o) y dsk_hem_i_fake no esta en ese fmdl (va el de dsk_hem_i).
    L = {'dsk_hem': (0.0900, 0.95998, 0.05290), 'dsk_hem_o': (0.19905, 0.86796, 0.06150), 'dsk_hem_f': (0.09335, 0.86539, 0.18625),
         'dsk_hem_i': (-0.00160, 0.79321, 0.06736), 'dsk_hem_ba': (0.10713, 0.85167, -0.05846), 'dsk_pants': (0.07570, 1.02853, 0.16227)}
    L['dsk_hem_o_fake'] = L['dsk_hem_o']; L['dsk_hem_i_fake'] = L['dsk_hem_i']
    lug = {}
    for s, sg in (('l', 1), ('r', -1)):
        for n, (x, y, z) in L.items(): lug[f'{n}_{s}'] = (x * sg, y, z)
    rep = reposo_visor(BIND, lug)

    def cuadro(flex_l=0.0, abre_l=0.0, rod_l=0.0, flex_r=0.0):
        """flex = muslo adelante (giro sobre x, grados), abre = muslo hacia afuera (sobre z), rod = rodilla doblada (sobre x)"""
        def pierna(s, k, flex, abre, rod):
            qt = qm(qeje(Z, abre * (1 if s == 'l' else -1)), qeje(X, -flex))
            th = BIND['thigh' + k]; kn0 = BIND['knee' + k]
            kn = tuple(th[i] + qrot(qt, tuple(kn0[j] - th[j] for j in range(3)))[i] for i in range(3))
            ql = qm(qt, qeje(X, rod))
            return {f'sk_thigh_{s}': (qt, th), f'sk_leg_{s}': (ql, kn)}
        c = {'dsk_hip': ((0, 0, 0, 1), BIND['pelvis'])}
        c.update(pierna('l', 'A', flex_l, abre_l, rod_l)); c.update(pierna('r', 'B', flex_r, 0, 0)); return c

    ok = True
    for modo in ('delta', 'exe'):
        rs = Short(rep, modo)
        print('==== modo', modo)
        for nombre, kw in (('reposo', {}), ('muslo izq 30 adelante', dict(flex_l=30)), ('muslo izq 70 + rodilla 90', dict(flex_l=70, rod_l=90)),
                           ('muslo izq abierto 25', dict(abre_l=25)), ('muslo der 45 adelante', dict(flex_r=45))):
            m = rs.pose(cuadro(**kw)); u = rs.ultimo['l']
            fin = all(math.isfinite(v) for t in m.values() for v in t.p + t.q + t.s)
            ok &= fin
            p0 = rs.R['dsk_hem_f_l'].p; p1 = m['dsk_hem_f_l'].p
            print('  %-26s angY %6.1f angZ %6.1f torsion %6.1f  rod-rod %.3f m | hem_f_l se movio %.1f cm  hem_l escala %s  pants_l escala %s  %s'
                  % (nombre, u['angY'], u['angZ'], u['tw'], u['d'], 100 * math.dist(p0, p1),
                     tuple(round(x, 3) for x in m['dsk_hem_l'].s), tuple(round(x, 3) for x in m['dsk_pants_l'].s), '' if fin else 'NO FINITO'))
            if modo == 'exe' and nombre == 'reposo':
                li = rs.local['dsk_hem_i_l'].p; lb = rs.local['dsk_hem_ba_l'].p
                print('    ejes del ruedo: dsk_hem_i en reposo x %.1f cm (exe 15.5), y %.2f cm (exe 0.05); dsk_hem_ba y %.1f cm (exe -15)'
                      % (100 * li[0], 100 * li[1], 100 * lb[1]))
            if modo == 'delta' and nombre == 'reposo':
                err = max(math.dist(m[h].p, rs.R[h].p) for h in m)
                print('    reposo -> el short queda en su reposo: error max %.2e m' % err); ok &= err < 1e-6
    print('PRUEBA', 'OK' if ok else 'FALLO')
