# (19/12 noche, Agustin: "la tension deberia tensar mas partes y de una manera mas creible", "por grupo musculares")
# PESOS DE MUSCULO POR VERTICE hechos sobre la pierna nueva (fila 1 de pes_limb_thigh2_*.dds, t126).
# Antes se copiaban de la pierna corta de Konami por el punto mas cercano. MEDIDO sobre la malla nueva: la pantorrilla no tenia
# peso por debajo de y 0.35 (la pierna de Konami empezaba en 0.32: soleo y Aquiles no se tensaban nunca), a 0.40-0.50 el peso
# cubria todo menos el frente (costados y corva incluidos), y la canilla y la cara de adentro del muslo no tenian grupo.
# Ahora cada grupo sigue su anatomia (laminas de Gray 430 / 434 / 437 / 438) en coordenadas de la pierna:
#   y   = altura (m), rodilla 0.543, tobillo 0.107
#   phi = grados alrededor de la pierna: 0 adelante, +90 afuera, -90 adentro, +-180 atras (igual en las dos piernas)
# Canales (los mismos que lee pes_limbs.hlsli):
#   x isquios: biceps femoral (atras-afuera) + semitendinoso / semimembranoso (atras-adentro)
#   y pantorrilla: gemelo interno (mas bajo y grande), gemelo externo, soleo (asoma a los costados hasta 2/3), tendon de Aquiles
#   z cuadriceps: recto anterior, vasto externo, vasto interno (la gota, abajo y adentro)
#   w NUEVO: por debajo de la rodilla (y < 0.52) = tibial anterior + extensores + peroneos (canilla, adelante-afuera);
#            por arriba = aductores / gracil / sartorio (cara de adentro del muslo)
# Donde manda el hueso no hay peso: rotula, cara de adentro de la tibia, tobillo.
import numpy as np
Y_RODILLA = 0.52   # corte del canal w: abajo canilla, arriba aductores


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _banda(y, y0, y1, e0, e1):
    """1 entre y0 e y1, con entrada e0 (hacia arriba desde y0) y salida e1 (antes de y1)"""
    return _ss(y0, y0 + e0, y) * (1 - _ss(y1 - e1, y1, y))


def _ang(phi, a, s, p=3.0):
    d = (phi - a + 180.0) % 360.0 - 180.0
    return np.exp(-np.abs(d / s) ** p)


def _union(*ms):
    r = np.ones_like(ms[0])
    for m in ms:
        r = r * (1 - np.clip(m, 0, 1))
    return 1 - r


def pesos(y, phi):
    """y (m) y phi (grados) por vertice -> (n, 4) float32: isquios, pantorrilla, cuadriceps, canilla / aductores"""
    y = np.asarray(y, np.float64); phi = np.asarray(phi, np.float64)
    # cuadriceps
    q = _union(_banda(y, 0.585, 0.94, 0.05, 0.03) * _ang(phi, 2, 30),          # recto anterior
               _banda(y, 0.575, 0.92, 0.05, 0.04) * _ang(phi, 58, 34),         # vasto externo
               _banda(y, 0.570, 0.86, 0.04, 0.10) * _ang(phi, -42, 30),        # vasto interno (gota)
               0.6 * _banda(y, 0.470, 0.590, 0.02, 0.03) * _ang(phi, 0, 16))     # tendon rotuliano (salta con el cuadriceps)
    # isquios
    h = _union(_banda(y, 0.565, 0.93, 0.05, 0.03) * _ang(phi, 148, 30),        # biceps femoral
               _banda(y, 0.560, 0.93, 0.05, 0.03) * _ang(phi, -150, 32),       # semitendinoso / semimembranoso
               0.6 * _banda(y, 0.495, 0.600, 0.03, 0.03) * (_ang(phi, 140, 14) + _ang(phi, -142, 14)))   # tendones de la corva
    # pantorrilla
    c = _union(_banda(y, 0.300, 0.535, 0.05, 0.035) * _ang(phi, -146, 38),     # gemelo interno (21/12: centros medidos sobre el modelo interno, anatomia.py)
               _banda(y, 0.320, 0.535, 0.05, 0.035) * _ang(phi, 152, 34),      # gemelo externo
               0.8 * _banda(y, 0.185, 0.400, 0.06, 0.08) * _ang(phi, 180, 78, 4.0),   # soleo
               0.7 * _banda(y, 0.125, 0.300, 0.03, 0.08) * _ang(phi, 180, 24, 2.0))   # tendon de Aquiles
    # canilla (abajo) y aductores (arriba): comparten el canal w
    t = _union(_banda(y, 0.220, 0.495, 0.07, 0.04) * _ang(phi, 20, 20),        # tibial anterior
               0.7 * _banda(y, 0.220, 0.470, 0.07, 0.05) * _ang(phi, 56, 20),  # extensores de los dedos
               _banda(y, 0.240, 0.490, 0.06, 0.04) * _ang(phi, 92, 22))        # peroneos
    a = _banda(y, 0.640, 0.94, 0.06, 0.03) * _ang(phi, -100, 26)               # aductores / gracil / sartorio
    if _anat():      # (21/12) los 4 canales desde la anatomia interna abajo de 0.70
        wa = _mezcla(y); g = lambda *ns: _union(*[k_ * _am(n, y, phi) for n, k_ in ns])
        q = wa * g(('recto', 1), ('vasto_lat', 1), ('vasto_med', 1), ('tendon_cuad', 0.6), ('tendon_rot', 0.6)) + (1 - wa) * q
        h = wa * g(('biceps', 1), ('semimem', 1), ('biceps_tend', 0.6), ('semitend', 0.6)) + (1 - wa) * h
        c = wa * g(('gem_med', 1), ('gem_lat', 1), ('soleo', 0.8), ('aquiles', 0.7)) + (1 - wa) * c
        t = g(('tibial_ant', 1), ('ext_dedos', 0.7), ('peroneos', 1))
        a = wa * g(('aductores', 1), ('gracil', 1), ('sartorio', 0.8)) + (1 - wa) * a
    w = np.where(y < Y_RODILLA, t, a)
    W = np.stack([h, c, q, w], 1)
    s = W.sum(1, keepdims=True)
    return (W / np.maximum(s, 1.0)).astype(np.float32)



# (19/12 20:49, Agustin: "podes agregar mas grupos musculares") MUSCULOS POR SEPARADO para el visor (y para los lomos del shader):
# cada uno con su vientre (mascara suave 0..1), cuanto empuja (mm, a tension 1) y a que grupo de tension pertenece
# (0 cuadriceps, 1 isquios, 2 pantorrilla, 3 canilla, 4 aductores).
def _sartorio(y, phi):
    # cruza el muslo en diagonal: de afuera-adelante arriba (y 0.90, phi 25) a adentro-atras abajo (y 0.56, phi -120)
    c = 25.0 + (0.90 - y) / (0.90 - 0.56) * (-145.0)
    return _banda(y, 0.555, 0.90, 0.03, 0.04) * _ang(phi, c, 11, 2.0)

MUSCULOS = [   # (nombre, grupo, mm)
    # (21/12 19:57, Agustin: "el esfuerzo deberia agrandar el musculo ... faltan grupos musculares") empuje ~30 % mayor y 4 musculos
    # mas (van al final: los 12 primeros conservan su numero, que es el que usa la DLL del juego): gracil con su tendon de la pata de
    # ganso, extensor de los dedos (antes iba pegado al tibial), flexores de los dedos (adentro, sobre el tobillo) y la cintilla
    # iliotibial (banda tensa al costado de afuera del muslo, baja hasta la rodilla)
    ('Vasto interno', 0, 4.6), ('Vasto externo', 0, 3.8), ('Recto anterior', 0, 3.4), ('Sartorio', 4, 1.8),
    ('Bíceps femoral', 1, 3.6), ('Semitendinoso', 1, 3.2), ('Gemelo interno', 2, 5.0), ('Gemelo externo', 2, 3.8),
    ('Sóleo', 2, 2.4), ('Tibial anterior', 3, 2.6), ('Peroneos', 3, 2.0), ('Aductores', 4, 2.8),
    ('Grácil', 4, 1.8), ('Extensor de los dedos', 3, 1.6), ('Flexores de los dedos', 2, 1.3), ('Cintilla iliotibial', 0, 1.1)]

def musculos(y, phi):
    """(n, len(MUSCULOS)) mascaras de vientre, en el orden de MUSCULOS"""
    y = np.asarray(y, np.float64); phi = np.asarray(phi, np.float64)
    vientre = lambda y0, y1, yc, ys: _banda(y, y0, y1, 0.04, 0.04) * np.exp(-((y - yc) / ys) ** 2)
    M = [vientre(0.570, 0.80, 0.640, 0.060) * _ang(phi, -48, 26),          # vasto interno: la gota, abajo y adentro
         vientre(0.580, 0.92, 0.720, 0.110) * _ang(phi, 62, 28),           # vasto externo
         vientre(0.600, 0.94, 0.760, 0.120) * _ang(phi, 4, 22),            # recto anterior
         _sartorio(y, phi),
         vientre(0.570, 0.93, 0.740, 0.110) * _ang(phi, 148, 24),          # biceps femoral
         vientre(0.560, 0.93, 0.730, 0.110) * _ang(phi, -152, 26),         # semitendinoso / semimembranoso
         vientre(0.300, 0.535, 0.405, 0.065) * _ang(phi, -145, 30),        # gemelo interno (mas bajo y grande; 21/12 centro del modelo interno)
         vientre(0.330, 0.535, 0.425, 0.055) * _ang(phi, 152, 26),         # gemelo externo
         vientre(0.180, 0.400, 0.300, 0.070) * (_ang(phi, 120, 26) + _ang(phi, -118, 26)) * 0.9,   # soleo: asoma a los costados
         vientre(0.220, 0.495, 0.375, 0.080) * _ang(phi, 20, 18),          # tibial anterior
         vientre(0.240, 0.490, 0.370, 0.080) * _ang(phi, 92, 18),          # peroneos
         vientre(0.640, 0.94, 0.790, 0.090) * _ang(phi, -100, 24),         # aductores
         np.zeros_like(y), np.zeros_like(y), np.zeros_like(y),             # gracil, extensor y flexores de los dedos: solo del modelo interno
         _banda(y, 0.545, 0.90, 0.03, 0.06) * _ang(phi, 98, 8, 2.0)]       # cintilla iliotibial
    if _anat():
        wa = _mezcla(y)
        for i, ns in enumerate(_ANAT_MUS):
            if not ns: continue
            an = _union(*[_am(n, y, phi) * (0.7 if n in ('biceps_tend', 'semitend', 'pata_ganso') else 1.0) for n in ns])
            M[i] = wa * an + (1 - wa) * M[i]
    return np.clip(np.stack(M, 1), 0, 1).astype(np.float32)


# (21/12 10:29, Agustin: "ahora que cambiamos el modelo de la pierna tenemos que rehacer los grupos musculares ... los tendones y
# ligamentos?" / "segui") GRUPOS DESDE LA ANATOMIA INTERNA: cada musculo / tendon del modelo interno (anatomia.py) marca la piel
# donde queda justo debajo (tejido.py tabla -> anatomia_mapas.npz, y 0.09-0.76). Por debajo de y 0.70 mandan esos mapas (son la
# misma forma que tiene la malla: el bulto de la tension cae sobre el vientre que se ve); arriba de 0.76 (siempre bajo el short)
# siguen las mascaras dibujadas de antes, con una mezcla suave entre 0.70 y 0.76. ANAT_GRUPOS=0 = como antes.
_AM = None
def _anat():
    global _AM
    import os
    if _AM is None:
        f = os.environ.get('ANAT_MAPAS', '/home/user/w/piernas/modelo/anatomia_mapas.npz')
        if os.environ.get('ANAT_GRUPOS', '1') != '1' or not os.path.exists(f): _AM = False
        else:
            Z = np.load(f); _AM = dict(ys=Z['ys'].astype(np.float64), ang=Z['ang'].astype(np.float64), M={str(n): m for n, m in zip(Z['nombres'], Z['M'])})
    return _AM
def _am(n, y, phi):
    from scipy.ndimage import map_coordinates
    A = _anat(); M = A['M'].get(n)
    if M is None: return np.zeros_like(y)
    fj = np.interp(y, A['ys'], np.arange(len(A['ys']))); k = len(A['ang']); fk = ((np.radians(phi) - A['ang'][0]) / (2 * np.pi) * k) % k
    v = map_coordinates(M.astype(np.float64), [fj, fk], order=1, mode='grid-wrap')
    return v * (y >= A['ys'][0]) * (y <= A['ys'][-1])
_ANAT_MUS = [('vasto_med',), ('vasto_lat',), ('recto',), ('sartorio',), ('biceps', 'biceps_tend'), ('semimem', 'semitend'),
             ('gem_med',), ('gem_lat',), ('soleo',), ('tibial_ant',), ('peroneos',), ('aductores',),
             ('gracil', 'pata_ganso'), ('ext_dedos',), ('flexores',), ()]   # en el orden de MUSCULOS
def _mezcla(y):
    return 1 - _ss(0.70, 0.76, y)          # 1 = anatomia, 0 = dibujado


def y_phi(V, RC, ys):
    """vertices (n, 3) de las dos piernas -> y, phi. RC = centros de los anillos por lado {'l': (nr, 3), 'r': ...}, ys = alturas"""
    V = np.asarray(V, np.float64); y = V[:, 1]; phi = np.zeros(len(V))
    for lado, sel in (('l', V[:, 0] > 0), ('r', V[:, 0] <= 0)):
        c = np.asarray(RC[lado], np.float64)
        cx = np.interp(y[sel], ys, c[:, 0]); cz = np.interp(y[sel], ys, c[:, 2])
        a = np.degrees(np.arctan2(V[sel, 0] - cx, V[sel, 2] - cz))     # 0 = +z (adelante), 90 = +x
        phi[sel] = a if lado == 'l' else -a                              # +90 = afuera en las dos
    return y, phi


def cargar_anillos(carpeta='.'):
    import os
    RC = {}; ys = None
    for lado in 'lr':
        z = np.load(os.path.join(carpeta, 'pierna_B_%s.npz' % lado)); RC[lado] = z['RC']; ys = z['y']
    return RC, ys


if __name__ == '__main__':   # mapa de control: python3 pesos_musculo.py <salida.png>  (cwd = carpeta con pierna_B_*.npz)
    import sys
    from PIL import Image
    yy, pp = np.meshgrid(np.linspace(0.95, 0.12, 332), np.linspace(-180, 180, 361), indexing='ij')
    W = pesos(yy.ravel(), pp.ravel()).reshape(332, 361, 4)
    img = np.clip(np.stack([W[..., 2] + W[..., 3], W[..., 1] + 0.6 * W[..., 3], W[..., 0]], -1) * 2, 0, 1)   # rojo cuadriceps, verde pantorrilla, azul isquios, amarillo canal w
    Image.fromarray((img * 255).astype(np.uint8)).resize((722, 664)).save(sys.argv[1])
    Z = np.load('pierna_B_l.npz'); V = Z['V']; RC, ys = cargar_anillos('.')
    y, phi = y_phi(V, RC, ys); th = (np.degrees(Z['th']) + 180) % 360 - 180
    d = (phi.reshape(-1, 65)[:, :64] - th[None] + 180) % 360 - 180
    print('angulo por posicion contra angulo del anillo: dif media %.1f, p95 abs %.1f grados' % (d.mean(), np.percentile(np.abs(d), 95)))
