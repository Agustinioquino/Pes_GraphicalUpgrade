# PES21 FX (02/01/2027 vcc50i) - vista previa del recorte por tramos con los MODELOS DEL JUEGO (no es una captura del juego).
# Para cada conjunto de ropa: arriba el jugador vestido; abajo solo la piel, pintada segun lo que haria la DLL con las tablas
# y prendas.txt: piel que se ve, piel que se dibuja pero queda bajo la tela, y piel que no se dibuja.
# Regla v2 (Agustin 02/01 09:37: "en el caso de los pantalones las piernas tienen que cargar enteras"): el short NO recorta;
# la media recorta hacia abajo, el calentador hacia arriba, la manga hacia el hombro. Todo sale de prendas.txt.
# Segunda imagen (<salida>_borde.png): el borde del recorte de cerca, por triangulos sueltos (antes) y por filas (ahora).
# Uso: python3 vista_tramos.py <cuerpo_u nuevos> <piernas nuevas> <tablas> <common_package extraido> <uniform> <pants_001.fmdl> salida.png
import sys, zlib, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
from fmdl import Fmdl, meshes
import tramos as T, prendas
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

NUEVO, PIER, TAB, COM, UNI, PANTS, OUT = sys.argv[1:8]
INF = 9.0
PR = prendas.leer(TAB + '/prendas.txt')
# margenes propuestos (m): los mueve Agustin en vivo (filas 766 / 767)
M_MEDIA, M_CAL, M_MANGA, M_LARGA = 0.04, 0.04, 0.06, 0.03
LARGA = 0.30                                   # una manga es larga si llega mas alla de 30 cm de la costura
RUEDO_SHORT = PR['cloth/pants_001']['menor'][1]

CONJ = [  # titulo, manga, media, pierna, guante, calentador
    ('Manga corta, media corta', 'sleeve_short_001', 'socks_short', 'thigh_short', None, None),
    ('Manga larga, media larga', 'sleeve_long_001', 'socks_long', 'thigh_long', None, None),
    ('Arquero: manga con guante, media al medio', 'sleeve_glove', 'socks_middle', 'thigh_middle', 'glove_pl_long', None),
    ('Calentador largo, media corta', 'sleeve_short_001', 'socks_short', 'thigh_short', None, 'tights_long'),
]
N_PIERNA = {'thigh_short': 65283, 'thigh_middle': 65292, 'thigh_long': 65295}
C_VE, C_MA, C_NO = (0.85, 0.66, 0.54), (0.95, 0.77, 0.06), (0.75, 0.22, 0.17)


def malla(ruta):
    return [m for m in meshes(Fmdl(ruta)) if m['pos'] is not None and m['faces'] is not None and m['faces'].size]


def tris(P, F, col, lista):
    ok = ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))
    col = np.array(col)[ok] if np.ndim(col) > 1 else np.array([col] * int(ok.sum()))
    if ok.any(): lista.append((P[F[ok]], col))


def recorte(ruta, indices, a, b):
    """lo que haria la DLL con la tabla: (P, F, s del centro de cada triangulo, dibujado, real)"""
    k, m = [(j, x) for j, x in enumerate(meshes(Fmdl(ruta))) if x['faces'] is not None and x['faces'].size == indices][0]
    base = ruta.rsplit('/', 1)[1].rsplit('.', 1)[0]
    t = T.leer_tabla('%s/tramos_%s_m%d.txt' % (TAB, 'cuerpo_u' if base.startswith('cuerpo_u_') else base, k))
    F = m['faces']; P = m['pos'].astype(float)
    assert t['indices'] == F.size and t['crc'] == (zlib.crc32(F.astype('<u2').tobytes()) & 0xffffffff)
    ini, cnt = T.rango(t, 0, a, b)
    dib = np.zeros(len(F), bool); dib[ini // 3: (ini + cnt) // 3] = True
    s = T.COORD[t['tramos'][0]['coord']](P)[F].mean(1)
    return P, F, s, dib, ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))


def piel(lista_ropa, lista_piel, conj):
    nombre, manga, media, pierna, guante, cal = conj
    def pintar(ruta, indices, a, b, visible):
        """visible(s) -> bool: la piel de esa coordenada esta a la vista (no bajo la tela)"""
        P, F, s, dib, real = recorte(ruta, indices, a, b)
        ve = visible(s)
        assert not (ve & real & ~dib).any(), 'queda piel visible sin dibujar'
        col = np.where(dib[:, None], np.where(ve[:, None], C_VE, C_MA), C_NO)
        tris(P, F, col, lista_piel)
        if (dib & ve).any(): tris(P, F[dib & ve], C_VE, lista_ropa)
        return int(dib.sum()), int(real.sum())
    cu = NUEVO + '/cuerpo_u_1.fmdl'; th = PIER + '/' + pierna + '.fmdl'
    cuenta = {}
    b_manga = PR['nocloth/' + manga]['mayor'][0]; larga = b_manga > LARGA
    cuenta['brazo'] = pintar(cu, 37752, b_manga - (M_LARGA if larga else M_MANGA), INF, lambda s: s > b_manga)
    for n in (26634, 27201):
        c = pintar(cu, n, (INF if larga else -INF), INF, lambda s: s > 1e9)
        cuenta['hombro'] = tuple(x + y for x, y in zip(cuenta.get('hombro', (0, 0)), c))
    cuenta['abdomen'] = pintar(cu, 34683, -INF, INF, lambda s: s > 1e9)
    b_media = PR[media]['mayor'][0]; b_cal = PR[cal]['menor'][1] if cal else None
    cuenta['pierna'] = pintar(th, N_PIERNA[pierna], b_media - M_MEDIA, (b_cal + M_CAL) if cal else INF,
                              lambda s: (s > b_media) & (s < (b_cal if cal else RUEDO_SHORT)))
    # ropa
    ropa = [(UNI + '/nocloth/#Win/shirt_out.fmdl', (0.55, 0.75, 0.90)), (UNI + '/nocloth/#Win/' + manga + '.fmdl', (0.55, 0.75, 0.90)),
            (PANTS, (0.16, 0.25, 0.42)), (COM + '/' + media + '.fmdl', (0.93, 0.94, 0.95))]
    if cal: ropa.append((COM + '/' + cal + '.fmdl', (0.30, 0.31, 0.36)))
    for ruta, col in ropa:
        for m in malla(ruta): tris(m['pos'].astype(float), m['faces'], col, lista_ropa)
    for lado in 'lr':
        for m in malla(COM + '/' + (guante + '_' if guante else 'hand_') + lado + '.fmdl'):
            tris(m['pos'].astype(float), m['faces'], (0.2, 0.75, 0.35) if guante else C_VE, lista_ropa)
            if not guante: tris(m['pos'].astype(float), m['faces'], C_VE, lista_piel)
    return cuenta


def dibujar(ax, lista, titulo):
    V = np.concatenate([v for v, c in lista]); C = np.concatenate([c for v, c in lista])
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); ln = np.linalg.norm(n, axis=1); ok = ln > 1e-12
    V, C, n = V[ok], C[ok], n[ok] / ln[ok][:, None]
    luz = 0.55 + 0.45 * np.abs(n @ np.array([0.25, 0.35, 0.90]))          # luz de frente, sin signo (hay mallas al reves)
    o = np.argsort(V[:, :, 2].mean(1))                                     # de atras hacia adelante (camara en +z)
    ax.add_collection(PolyCollection(V[o][:, :, :2], facecolors=np.clip(C[o] * luz[o][:, None], 0, 1), edgecolors='none', antialiaseds=False))
    ax.set_xlim(-0.72, 0.72); ax.set_ylim(0.0, 1.62); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(titulo, color='w', fontsize=13)


fig, ax = plt.subplots(2, len(CONJ), figsize=(6.3 * len(CONJ), 15.5), facecolor='#1b1d21')
texto = []
for i, c in enumerate(CONJ):
    ropa, pl = [], []
    cuenta = piel(ropa, pl, c)
    dibujar(ax[0, i], ropa, c[0])
    tot = sum(v[0] for v in cuenta.values()); reales = sum(v[1] for v in cuenta.values())
    dibujar(ax[1, i], pl, 'Solo la piel: se dibuja %d %% de los triangulos' % round(100.0 * tot / reales))
    texto.append('%s: %s' % (c[0], ', '.join('%s %d de %d' % (k, v[0], v[1]) for k, v in cuenta.items())))
fig.text(0.5, 0.012, 'Piel clara = se ve   |   amarillo = se dibuja pero queda bajo la tela (margen, y el muslo bajo el short)   |   rojo = no se dibuja '
         '(sigue cargada para las colisiones)      Modelos del juego en reposo, sin cabeza ni botines. No es una captura del juego.', color='#d0d0d0', ha='center', fontsize=12)
plt.subplots_adjust(left=0.01, right=0.99, top=0.965, bottom=0.035, wspace=0.02, hspace=0.06)
plt.savefig(OUT, dpi=80, facecolor='#1b1d21')
print('\n'.join(texto))


# ---- el borde de cerca: antes (triangulo por triangulo, bandas de 2 cm por el centro) y ahora (por filas) ----
def cerca(ax, P, F, dib, real, caja, titulo):
    V = P[F[real]]; d = dib[real]
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    o = np.argsort(V[:, :, 2].mean(1)); luz = 0.55 + 0.45 * np.abs(n @ np.array([0.25, 0.35, 0.90]))
    col = np.where(d[:, None], C_VE, C_NO) * luz[:, None]
    ax.add_collection(PolyCollection(V[o][:, :, :2], facecolors=np.clip(col[o], 0, 1), edgecolors=(0, 0, 0, 0.35), linewidths=0.35))
    ax.set_xlim(caja[0], caja[1]); ax.set_ylim(caja[2], caja[3]); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(titulo, color='w', fontsize=13)


def viejo(P, F, real, s_centro, a):
    """el corte de la version 1: bandas de 2 cm por el centro del triangulo"""
    s0 = np.floor(s_centro[real].min() / 0.02) * 0.02
    return real & (np.floor((s_centro - s0) / 0.02 + 1e-6) >= np.floor((a - s0) / 0.02 + 1e-9))


fig, ax = plt.subplots(2, 2, figsize=(13, 13), facecolor='#1b1d21')
a = PR['socks_long']['mayor'][0] - M_MEDIA
P, F, s, dib, real = recorte(PIER + '/thigh_long.fmdl', 65295, a, INF)
caja = (0.02, 0.27, 0.47, 0.72)
cerca(ax[0, 0], P, F, viejo(P, F, real, P[:, 1][F].mean(1), a), real, caja, 'Pierna bajo la media larga. ANTES: por triangulos sueltos')
cerca(ax[0, 1], P, F, dib, real, caja, 'AHORA: el borde sigue una fila de la malla')
a = PR['nocloth/sleeve_glove']['mayor'][0] - M_LARGA
P, F, s, dib, real = recorte(NUEVO + '/cuerpo_u_1.fmdl', 37752, a, INF)
caja = (0.42, 0.62, 1.03, 1.23)
cerca(ax[1, 0], P, F, viejo(P, F, real, s, a), real, caja, 'Antebrazo bajo la manga de arquero. ANTES')
cerca(ax[1, 1], P, F, dib, real, caja, 'AHORA')
fig.text(0.5, 0.01, 'Piel clara = se dibuja   |   rojo = no se dibuja. Las lineas son los triangulos de la malla. Este borde queda siempre bajo la tela.\n'
         'Modelos del juego en reposo. No es una captura del juego.', color='#d0d0d0', ha='center', fontsize=11)
plt.subplots_adjust(left=0.01, right=0.99, top=0.965, bottom=0.05, wspace=0.02, hspace=0.06)
plt.savefig(OUT.rsplit('.', 1)[0] + '_borde.png', dpi=80, facecolor='#1b1d21')
