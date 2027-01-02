# PES21 FX (02/01/2027 vcc50i) - vista previa del recorte por tramos con los MODELOS DEL JUEGO (no es una captura del juego).
# Para cada conjunto de ropa: a la izquierda el jugador vestido; a la derecha solo la piel, pintada segun lo que haria la DLL
# con las tablas: piel que se ve, margen (se dibuja pero queda bajo la tela) y piel que no se dibuja.
# Uso: python3 vista_tramos.py <cuerpo_u nuevos> <piernas nuevas> <tablas> <common_package extraido> <uniform> <pants_001.fmdl> salida.png
import sys, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
from fmdl import Fmdl, meshes
import tramos as T
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

NUEVO, PIER, TAB, COM, UNI, PANTS, OUT = sys.argv[1:8]
INF = 9.0
# margenes propuestos (m): los mueve Agustin en vivo (filas 766 / 767)
M_MEDIA, M_SHORT, M_MANGA, M_MUNECA = 0.04, 0.15, 0.06, 0.03

CONJ = [  # nombre, manga (modelo, borde corto hacia la muneca), media (modelo, tope mas bajo), pierna, guante
    ('Manga corta, media corta', 'sleeve_short_001', 0.072, 'socks_short', 0.297, 'thigh_short', None),
    ('Manga larga, media larga', 'sleeve_long_001', None, 'socks_long', 0.614, 'thigh_long', None),
    ('Arquero: manga larga con guante, media al medio', 'sleeve_glove', None, 'socks_middle', 0.473, 'thigh_middle', 'glove_pl_long'),
]
RUEDO_SHORT = 0.609


def malla(ruta):
    return [m for m in meshes(Fmdl(ruta)) if m['pos'] is not None and m['faces'] is not None and m['faces'].size]


def tris(P, F, col, lista):
    ok = ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))
    col = np.array(col)[ok] if np.ndim(col) > 1 else np.array([col] * int(ok.sum()))
    if ok.any(): lista.append((P[F[ok]], col))


def piel(lista_ropa, lista_piel, conj):
    nombre, manga, b_manga, media, b_media, pierna, guante = conj
    C_VE, C_MA, C_NO = (0.85, 0.66, 0.54), (0.95, 0.77, 0.06), (0.75, 0.22, 0.17)
    def pintar(ruta, indices, a, b, visible):
        """visible(s) -> bool: la piel de esa coordenada esta a la vista (no bajo la tela). Hace lo que haria la DLL con la tabla."""
        k, m = [(j, x) for j, x in enumerate(meshes(Fmdl(ruta))) if x['faces'] is not None and x['faces'].size == indices][0]
        base = ruta.rsplit('/', 1)[1].rsplit('.', 1)[0]
        t = T.leer_tabla('%s/tramos_%s_m%d.txt' % (TAB, 'cuerpo_u' if base.startswith('cuerpo_u_') else base, k))
        F = m['faces']; P = m['pos'].astype(float)
        assert t['indices'] == F.size and t['crc'] == (__import__('zlib').crc32(F.astype('<u2').tobytes()) & 0xffffffff)
        ini, cnt = T.rango(t, 0, a, b)
        dib = np.zeros(len(F), bool); dib[ini // 3: (ini + cnt) // 3] = True
        s = (T.coord_brazo(P) if t['tramos'][0]['coord'].startswith('largo') else P[:, 1])[F].mean(1)
        ve = visible(s)
        real = ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))
        assert not (ve & real & ~dib).any(), 'queda piel visible sin dibujar'
        col = np.where(dib[:, None], np.where(ve[:, None], C_VE, C_MA), C_NO)
        tris(P, F, col, lista_piel)
        if (dib & ve).any(): tris(P, F[dib & ve], C_VE, lista_ropa)
        return int(dib.sum()), int(real.sum())
    cu = NUEVO + '/cuerpo_u_1.fmdl'; th = PIER + '/' + pierna + '.fmdl'
    cuenta = {}
    larga = b_manga is None
    a_brazo = (0.433 - M_MUNECA) if larga else (b_manga - M_MANGA)
    cuenta['brazo'] = pintar(cu, 37752, a_brazo, INF, lambda s: (s > 0.46) if larga else (s > b_manga))
    for n in (26634, 27201):
        c = pintar(cu, n, (INF if larga else -INF), INF, lambda s: s > 1e9)
        cuenta['hombro'] = tuple(x + y for x, y in zip(cuenta.get('hombro', (0, 0)), c))
    cuenta['abdomen'] = pintar(cu, 34683, -INF, INF, lambda s: s > 1e9)
    n_pierna = {'thigh_short': 65283, 'thigh_middle': 65292, 'thigh_long': 65295}[pierna]
    cuenta['pierna'] = pintar(th, n_pierna, b_media - M_MEDIA, RUEDO_SHORT + M_SHORT, lambda s: (s > b_media) & (s < RUEDO_SHORT))
    # ropa
    for ruta, col in ((UNI + '/nocloth/#Win/shirt_out.fmdl', (0.55, 0.75, 0.90)), (UNI + '/nocloth/#Win/' + manga + '.fmdl', (0.55, 0.75, 0.90)),
                      (PANTS, (0.16, 0.25, 0.42)), (COM + '/' + media + '.fmdl', (0.93, 0.94, 0.95))):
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


fig, ax = plt.subplots(2, 3, figsize=(19, 15.5), facecolor='#1b1d21')
texto = []
for i, c in enumerate(CONJ):
    ropa, pl = [], []
    cuenta = piel(ropa, pl, c)
    dibujar(ax[0, i], ropa, c[0])
    tot = sum(v[0] for v in cuenta.values()); reales = sum(v[1] for v in cuenta.values())
    dibujar(ax[1, i], pl, 'Solo la piel: se dibuja %d %% de los triangulos' % round(100.0 * tot / reales))
    texto.append('%s: %s' % (c[0], ', '.join('%s %d de %d' % (k, v[0], v[1]) for k, v in cuenta.items())))
fig.text(0.5, 0.012, 'Piel clara = se ve   |   amarillo = margen: se dibuja pero queda bajo la tela   |   rojo = no se dibuja (sigue cargada para las colisiones)      '
         'Modelos del juego en reposo, sin cabeza ni botines. No es una captura del juego.', color='#d0d0d0', ha='center', fontsize=12)
plt.subplots_adjust(left=0.01, right=0.99, top=0.965, bottom=0.035, wspace=0.02, hspace=0.06)
plt.savefig(OUT, dpi=80, facecolor='#1b1d21')
print('\n'.join(texto))
