# PES21 FX (02/01/2027 vcc50i) - que mallas de piel se ordenan por tramos y con que coordenada. Ver tramos.py.
#   piernas (thigh_* y su malla de barro): un tramo 'pierna', coordenada = largo sobre la linea central de la pierna (m)
#   cuerpo_u: hombros (26634 / 27201 indices) y brazos (37752): coordenada = largo del brazo desde la costura (m);
#             abdomen (34683): coordenada = altura en reposo (m)
# Las mallas se reconocen por su cantidad de indices, igual que en la DLL.
import sys, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
import tramos as T

PIERNA = {65283, 65292, 65295, 54594, 56841, 40710, 25350}      # piel de thigh_short / middle / long, barro, y las 3 clasicas
HOMBRO = {26634, 27201}
ABDOMEN = {34683}
BRAZO = {37752}


def plan(k, m):
    F = m['faces']; n = F.size; P = m['pos'].astype(np.float64)
    uno = np.zeros(len(F), int)
    if n in PIERNA: return uno, [T.coord_pierna(P)], ['pierna'], ['largo_pierna_m']
    if n in ABDOMEN: return uno, [P[:, 1]], ['abdomen'], ['altura_reposo_m']
    if n in HOMBRO: return uno, [T.coord_brazo(P)], ['hombro'], ['largo_brazo_m']
    if n in BRAZO: return uno, [T.coord_brazo(P)], ['brazo'], ['largo_brazo_m']
    return None
