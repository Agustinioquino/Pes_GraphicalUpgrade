# RENDER META DE MESSI (24/12 tc7k1c) paso 2: arma la escena de dia con sol y la calcula con Cycles (luz completa, como en cine).
# Es una IMAGEN META hecha en Blender con el modelo del juego: no es una captura del juego ni una foto.
# blender -b --factory-startup -P escena.py -- datos=C:\ruta\datos salida=C:\ruta\salida tomas=retrato,cerca ancho=960 muestras=96 [ropa=sim]
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

A = dict(x.split("=", 1) for x in sys.argv[sys.argv.index("--") + 1:])
D = A["datos"]
S = A["salida"]
os.makedirs(S, exist_ok=True)
AN = int(A.get("ancho", 960))
MU = int(A.get("muestras", 96))
f = lambda k, d: float(A.get(k, d))  # noqa: E731
OJOS = [np.array([-0.0288, 1.7037, 0.1408]), np.array([0.0290, 1.7032, 0.1398])]
R_OJO = 0.0122

# camara: punto que mira, giro (0 = de frente, + = hacia la izquierda de la imagen), altura, ancho del cuadro en metros; sol: giro y altura
TOMAS = {
    "retrato": dict(mira=(0.02, 1.660, 0.06), giro=26, alto=-1, ancho=0.66, sol=(-36, 34), expo=1.0),
    "cerca": dict(mira=(0.0, 1.712, 0.12), giro=14, alto=0, ancho=0.50, sol=(-34, 33), expo=1.0),
    "pelo_atras": dict(mira=(0.0, 1.700, 0.03), giro=180, alto=4, ancho=0.52, sol=(150, 40), expo=1.3, luz="orlando_stadium"),          # nuca y coronilla
    "pelo_arriba": dict(mira=(0.0, 1.760, 0.05), giro=20, alto=62, ancho=0.46, sol=(-30, 60), expo=1.1, luz="orlando_stadium"),          # desde arriba: direccion del peinado y huecos
    "ojo_cerca": dict(mira=(0.0292, 1.7025, 0.150), giro=10, alto=2, ancho=0.052, sol=(-24, 32), blando=20, expo=0.6, rebote=3.0, luz="orlando_stadium"),          # un ojo solo, para revisar lagrimal, oclusion, reflejo e iris
    "iris": dict(mira=(0.030, 1.7020, 0.15), giro=8, alto=0, ancho=0.030, sol=(-28, 25), expo=1.0, luz="orlando_stadium"),
    "ojos": dict(mira=(0.004, 1.702, 0.15), giro=8, alto=0, ancho=0.155, sol=(-28, 25), expo=1.0, luz="orlando_stadium"),
    "perfil": dict(mira=(0.0, 1.680, 0.06), giro=70, alto=-1, ancho=0.62, sol=(196, 28), expo=2.4),
    "contraluz": dict(mira=(0.02, 1.665, 0.06), giro=38, alto=-1, ancho=0.62, sol=(160, 32), expo=2.0, sss=1.6, look="AgX - High Contrast", luz="stadium_01", cielo=0.30, fondo=0.66, fondo_luz=0.45),
    # misma pose y luz que dos capturas de eFootball que paso Agustin (24/12 19:45), para medir lado a lado
    "ef_frente": dict(mira=(0.0, 1.668, 0.07), giro=0, alto=0, ancho=0.60, sol=(-52, 34), expo=1.1, luz="orlando_stadium"),
    "ef_perfil": dict(mira=(0.0, 1.672, 0.04), giro=-72, alto=0, ancho=0.66, sol=(-128, 34), expo=1.3, luz="orlando_stadium"),
    "frente": dict(mira=(0.0, 1.680, 0.08), giro=2, alto=0, ancho=0.60, sol=(-38, 36), expo=1.0),
    # la misma camara con cuatro luces de dia de un partido real (fuerza = cuanto queda del sol; gris = cielo cubierto)
    "mediodia": dict(mira=(0.02, 1.660, 0.06), giro=22, alto=-1, ancho=0.62, sol=(-30, 66), expo=1.2, luz="orlando_stadium"),
    "tarde": dict(mira=(0.02, 1.660, 0.06), giro=22, alto=-1, ancho=0.62, sol=(-52, 28), expo=1.25, color=(1.0, 0.86, 0.68), wb=5700, luz="stadium_01", cielo=0.26, fondo=0.70, fondo_luz=0.6),
    "sombra": dict(mira=(0.02, 1.660, 0.06), giro=22, alto=-1, ancho=0.62, sol=(-36, 45), expo=2.8, fuerza=0.0, wb=7300, luz="stadium_01", cielo=0.42, fondo=0.73, fondo_luz=0.55),
    "nublado": dict(mira=(0.02, 1.660, 0.06), giro=22, alto=-1, ancho=0.62, sol=(-36, 50), expo=2.5, fuerza=0.0, gris=1.0, wb=6700),
    # estas dos van solas, con clima=sudor o clima=lluvia: el agua es malla y el pelo se moja
    "sudor": dict(mira=(0.004, 1.682, 0.10), giro=16, alto=-1, ancho=0.33, sol=(-42, 48), expo=1.1, luz="orlando_stadium"),
    "lluvia": dict(mira=(0.015, 1.665, 0.06), giro=24, alto=-1, ancho=0.50, sol=(-36, 50), expo=2.6, fuerza=0.0, gris=1.0, wb=6700),
    "oreja": dict(mira=(0.078, 1.690, 0.075), giro=58, alto=0, ancho=0.17, sol=(20, 46), expo=1.1, luz="orlando_stadium"),          # para revisar de cerca
    # van solas, con boca=1: la cara se mueve
    "sonrisa": dict(mira=(0.015, 1.672, 0.07), giro=20, alto=-1, ancho=0.46, sol=(-24, 30), expo=1.1, luz="orlando_stadium"),
    "dientes": dict(mira=(0.004, 1.632, 0.155), giro=12, alto=-3, ancho=0.125, sol=(-20, 22), blando=14, expo=1.05, luz="orlando_stadium"),
    "enojo": dict(mira=(0.008, 1.664, 0.09), giro=16, alto=1, ancho=0.40, sol=(-26, 30), expo=1.1, luz="orlando_stadium"),          # con boca=enojo
    "ceno": dict(mira=(0.010, 1.672, 0.09), giro=14, alto=0, ancho=0.40, sol=(-28, 34), expo=1.1, luz="orlando_stadium"),          # con cara=ceno
    "nariz": dict(mira=(0.004, 1.676, 0.165), giro=20, alto=-2, ancho=0.105, sol=(-30, 50), expo=1.1, luz="orlando_stadium"),          # para revisar de cerca
    "nariz_abajo": dict(mira=(0.002, 1.668, 0.168), giro=24, alto=-38, ancho=0.085, sol=(-30, 30), expo=1.3, luz="orlando_stadium"),
    "risa_frente": dict(mira=(0.0, 1.668, 0.10), giro=-4, alto=0, ancho=0.235, sol=(-58, 34), blando=35, expo=1.35, luz="orlando_stadium"),          # el mismo encuadre que su foto con la camiseta rosa
    # la misma camara que su foto de la camiseta rosa (Agustin 25/12: "la foto real esta un poco desde arriba y la cara mirando para abajo"). Sale de medir_foto.py: los 478 puntos que
    # MediaPipe Face Landmarker lee en la foto, contra los mismos puntos leidos en un render nuestro y pasados a la malla; la camara es la que mejor lleva unos a otros (error 0.8 mm).
    # La distancia casi no se distingue entre 0.7 y 3 m: queda en 1.5. Cuadro vertical de 335 x 597 como la foto
    "risa_foto": dict(mira=(0.0019, 1.6421, 0.1700), giro=8.33, alto=6.43, rol=1.87, dist=1.5, f=16.0, ancho=0.1123, forma=597 / 335, sol=(-14, 34), blando=30, expo=0.16, sat=1.05, tostado=1.38, rebote=3.6, fuerza=0.80, abre=1.7, luz="orlando_stadium"),
    "boca": dict(mira=(0.0, 1.638, 0.155), giro=0, alto=0, ancho=0.095, sol=(-24, 40), expo=1.0, luz="orlando_stadium"),          # de frente, para revisar la forma de la sonrisa
    # luz de estudio y encuadre de los escaneos de jugadores que paso Agustin (24/12 18:30), para comparar lado a lado: fondo gris 0.023, principal grande de frente, dos contraluces
    "estudio": dict(mira=(0.010, 1.668, 0.055), giro=-34, alto=-7, ancho=0.335, sol=(0, 45), fuerza=0.0, expo=0.55, wb=6500, forma=1.09, look="AgX - Medium High Contrast", sat=0.80, estudio=((14, 36, 1.5, 0.70, 26.0), (-128, 26, 1.5, 0.35, 4.5), (140, 22, 1.5, 0.35, 3.0), (-62, 8, 2.2, 1.6, 9.0))),
    # prueba 4 (Agustin 25/12: "por que estas comparando con fotos con expresion, no podes captar la expresion neutra"): cara seria de frente y de perfil con luz blanda de estudio,
    # el mismo encuadre que su referencia de expresion normal, para medir ojos, cejas, boca y barba sin gesto
    "neutra": dict(dist=1.5, mira=(0.0, 1.668, 0.10), giro=0, alto=0, ancho=0.30, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=1.13, look="AgX - Medium High Contrast", sat=0.85, estudio=((8, 27, 1.5, 0.85, 30.0), (-72, 6, 2.0, 1.6, 9.0), (72, 6, 2.0, 1.6, 9.0))),
    # prueba de forma (Agustin 25/12 06:05: "no me gusta para nada"): la MISMA camara que su neutra de frente, resuelta con medir_foto.py camara (error medio 0.5 mm en 47 puntos firmes),
    # para poner la cara en gris (arcilla=1 pelo=0) encima de su imagen y juzgar solo la forma. El cuadro es el de su imagen: 1340 x 1512
    "forma_frente": dict(dist=1.5, mira=(-0.0001, 1.6841, 0.1636), giro=0.71, alto=0.41, rol=1.30, ancho=0.2745, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=1512 / 1340, look="AgX - Medium High Contrast", sat=0.85, estudio=((8, 27, 1.5, 0.85, 30.0), (-72, 6, 2.0, 1.6, 9.0), (72, 6, 2.0, 1.6, 9.0))),
    "neutra_ojos": dict(dist=1.5, mira=(0.0, 1.703, 0.14), giro=0, alto=0, ancho=0.150, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=0.5625, look="AgX - Medium High Contrast", sat=0.85, estudio=((8, 27, 1.5, 0.85, 30.0), (-72, 6, 2.0, 1.6, 9.0), (72, 6, 2.0, 1.6, 9.0))),
    "neutra_perfil": dict(dist=1.5, mira=(0.0, 1.668, 0.02), giro=90, alto=0, ancho=0.36, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=1.13, look="AgX - Medium High Contrast", sat=0.85, estudio=((82, 27, 1.5, 0.85, 30.0), (160, 6, 2.0, 1.6, 9.0), (10, 6, 2.0, 1.6, 9.0))),          # su lado izquierdo, como la referencia
    "neutra_atras": dict(dist=1.5, mira=(0.0, 1.690, 0.0), giro=180, alto=0, ancho=0.34, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=1.33, look="AgX - Medium High Contrast", sat=0.85, estudio=((172, 27, 1.5, 0.85, 30.0), (110, 6, 2.0, 1.6, 9.0), (-110, 6, 2.0, 1.6, 9.0))),
    "neutra_3q": dict(dist=1.5, mira=(0.0, 1.676, 0.06), giro=-32, alto=0, ancho=0.36, sol=(0, 45), fuerza=0.0, expo=0.85, tostado=1.3, wb=6500, forma=0.5625, look="AgX - Medium High Contrast", sat=0.85, estudio=((-48, 27, 1.5, 0.85, 30.0), (30, 6, 2.0, 1.6, 9.0), (-115, 6, 2.0, 1.6, 9.0))),          # su lado derecho, como su referencia de tres cuartos
    # mismo angulo que las fotos de sus ultimos partidos: tres cuartos desde su izquierda y desde su derecha
    "miami": dict(mira=(0.0, 1.706, 0.050), giro=48, alto=-6, ancho=0.50, sol=(-6, 46), expo=1.1, luz="orlando_stadium"),
    "miami_der": dict(mira=(0.0, 1.706, 0.050), giro=-44, alto=-1, ancho=0.50, sol=(-70, 46), expo=1.1, luz="orlando_stadium"),
    # luz que atraviesa pelo y cejas (Agustin 24/12 19:26): sol bajo de atras para el pelo, y casi de costado para las cejas
    "luz_pelo": dict(foco=(0.050, 1.775, 0.095), mira=(0.022, 1.765, 0.055), giro=30, alto=-1, ancho=0.24, sol=(168, 24), expo=1.7, luz="orlando_stadium", fondo=0.60, fondo_luz=0.40),
    "luz_ceja": dict(mira=(0.030, 1.712, 0.145), giro=26, alto=-1, ancho=0.085, sol=(98, 24), expo=1.4, luz="orlando_stadium"),
    "flequillo": dict(foco=(0.012, 1.772, 0.125), mira=(0.0, 1.752, 0.11), giro=18, alto=-1, ancho=0.20, sol=(-30, 60), expo=1.1, luz="orlando_stadium"),
    "barba": dict(mira=(0.012, 1.625, 0.13), giro=22, alto=-1, ancho=0.24, sol=(-30, 60), expo=1.1, luz="orlando_stadium"),
    "busto": dict(mira=(0.0, 1.590, 0.04), giro=20, alto=-2, ancho=0.92, sol=(-36, 36), expo=1.0, luz="orlando_stadium"),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
Z = dict(np.load(os.path.join(D, "messi.npz")))
Z.update(np.load(os.path.join(D, "pelo.npz")))
if f("gesto", 1.0) > 0 or f("cuello", 0.55) > 0:          # comisura izquierda sana, musculos del cuello, nuez y cara no tan pareja: gesto_cuello.py
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import gesto_cuello as gc

    v0 = Z["piel_V"]
    v1 = gc.boca_sana(v0, Z["piel_F"])
    CENO = A.get("cara") == "ceno"
    # prueba 4 (Agustin 25/12, sus imagenes "anger" de frente y perfil): cara=enojo = enojo contenido con la boca CERRADA. Medido contra su neutra en distancias entre pupilas:
    # la ceja baja 3 mm en la cabeza y en el medio y 1.7 en la cola, la abertura del ojo no cambia (mirada fija), la boca se angosta 2 mm y las comisuras bajan medio milimetro.
    # boca=enojo (dientes apretados) queda como estaba: el dijo que esa no es propia de Messi
    ENOJO2 = A.get("cara") == "enojo"
    gc.PARPADO = f("parpado", -0.10 if A.get("boca") == "enojo" else (0.12 if CENO else (f("ojos_risa", 0.5) if A.get("boca") else 0.0)))          # prueba 4: la cara seria ya no entrecierra los ojos (era 0.30 en todas las tomas)
    gc.CEJA = f("ceja_risa", -6.0) if A.get("boca") and A.get("boca") != "enojo" else 1.0
    gc.ARRIBA = f("parpado_arriba", 1.0) if A.get("boca") and A.get("boca") != "enojo" else 1.0      # 1 = como venia. Los puntos de MediaPipe pedian abrirlo 1 mm, pero en la prueba 2 el ojo quedaba redondo y abierto: en su foto el parpado de arriba tapa el borde del iris
    gc.ABAJO = f("parpado_abajo", 12.5) if A.get("boca") and A.get("boca") != "enojo" else 1.0      # al sonreir los ojos se achican desde abajo; enojado: ceja abajo pero ojo abierto que clava la mirada (AU4 + AU5 + AU7 de Ekman)
    ENOJO = f("fuerza_enojo", 0.75) if A.get("boca") == "enojo" else 0.0
    CE = f("ceno", 1.05 if ENOJO else 1.15 if ENOJO2 else (1.20 if CENO else (0.16 if A.get("boca") else 0.0)))          # prueba 4: sin ceno de sol en la cara seria (era 0.36: cejas 1 a 2 mm mas abajo y ojos chicos en TODAS las tomas)
    if ENOJO:                                 # mira a la camara, cuello tenso
        for k_, x_ in (("mira_x", "13"), ("mira_y", "-1"), ("cuello", "1.25"), ("abre", "0"), ("risa", "0")):
            A.setdefault(k_, x_)
    if CENO:
        for k_, x_ in (("mira_x", "10"), ("mira_y", "-1"), ("cuello", "0.8")):
            A.setdefault(k_, x_)
    gc.CEJA_SUBE, gc.ENTRECEJO = (f("ceja_sube_d", 0.0022), f("ceja_sube_i", 0.0026)), f("entrecejo", 0.0)
    gc.OJO_ABRE, gc.OJO_ANCHO = (f("ojo_abre_arriba", 0.015), f("ojo_abre_abajo", 0.030)), f("ojo_ancho", 0.06)
    SERIA = 0.0 if A.get("boca") else 1.0          # la boca de la sonrisa se arma aparte (parche escaneado, medido en su foto): la forma de la boca cerrada no se le suma
    gc.NARIZ = f("nariz_forma", 1.0)
    gc.CEJA_MEDIO = 1.5 if ENOJO2 else 1.0
    # esquina de adentro del ojo mas cerca de la nariz (gesto_cuello.LAGRIMAL): medida en gris contra su neutra, pero la primera prueba (25/12) dejo la caruncula como un bloque rosado
    # con borde duro. Queda APAGADA (esquina_ojo=0) hasta revisarla de cerca; esquina_ojo=1 la prende entera
    ESQ = f("esquina_ojo", 0.0)
    gc.LAGRIMAL, gc.LAGRIMAL_ABRE = (0.0028 * ESQ, 0.0014 * ESQ), (0.045 * ESQ, 0.125 * ESQ)
    gc.BOCA_SUBE = SERIA * f("boca_sube", 0.0012)
    gc.COMISURA_SUBE, gc.BOCA_ANGOSTA, gc.LABIO = SERIA * f("comisura_sube", 0.0006 if ENOJO2 else 0.0014), SERIA * f("boca_angosta", 0.0035 if ENOJO2 else 0.0025), SERIA * f("labio_forma", 1.0)
    FORMA = (lambda P: gc.forma(P) * f("forma", 1.0)) if f("forma", 1.0) else (lambda P: 0.0)          # prueba 4: forma de la cara seria (cejas, entrecejo, comisuras, labios); forma=0 = la malla de antes
    v1 = v1 + FORMA(v1)
    V_NEUTRA = v1 + gc.campo(v1, f("cuello", 0.55), 0.0, 0.0)          # cara sin gesto, para la vista de tension
    v1 = v1 + gc.campo(v1, f("cuello", 0.55), f("gesto", 1.0), CE)
    GESTO = v1 - V_NEUTRA
    Z["piel_N"] = gc.normales(v0, Z["piel_F"], v1, Z["piel_N"])
    Z["piel_V"] = v1
    for n in ("pelo", "barba", "nuca", "ceja", "pestana", "pelusa"):         # cada pelo entero se mueve con su raiz. prueba 4: tambien el pelo: las raices de la nuca quedaban donde estaba el cuello antes de la pose y la nuca terminaba en una linea recta
        Z[n + "_X"] = Z[n + "_X"] + np.asarray(FORMA(Z[n + "_X"][:, 0]), np.float32)[..., None, :] if f("forma", 1.0) else Z[n + "_X"]
        Z[n + "_X"] = Z[n + "_X"] + gc.campo(Z[n + "_X"][:, 0], f("cuello", 0.55), f("gesto", 1.0), CE)[:, None]
    Z["lagrima_V"] = Z["lagrima_V"] + FORMA(Z["lagrima_V"])
    Z["lagrima_V"] = Z["lagrima_V"] + gc.campo(Z["lagrima_V"], f("cuello", 0.55), f("gesto", 1.0), CE)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clima as cl  # noqa: E402

PIEL_ANTES = Z["piel_V"].copy()
if f("oreja", 1.0) > 0:
    import oreja

    Z["piel_V"], Z["piel_N"] = oreja.relieve(Z["piel_V"], Z["piel_F"], Z["piel_N"], f("oreja", 1.0))
import nariz  # noqa: E402

POROS_NARIZ = np.zeros(len(Z["piel_V"]), np.float32)
if f("nariz", 1.0) > 0:
    Z["piel_V"], Z["piel_N"], POROS_NARIZ = nariz.relieve(Z["piel_V"], Z["piel_F"], Z["piel_N"], f("nariz", 1.0))
co_ = Z["piel_V"] - PIEL_ANTES                      # la pelusa y la nuca siguen a la oreja y a la nariz esculpidas: si no quedaban flotando 3 mm afuera, como una linea clara detras de la oreja
mv_ = np.flatnonzero(np.linalg.norm(co_, axis=1) > 1e-4)
if len(mv_):
    from mathutils.kdtree import KDTree

    c_ = np.round(PIEL_ANTES[mv_].min(0) - 0.004, 4), np.round(PIEL_ANTES[mv_].max(0) + 0.004, 4)
    ce_ = np.flatnonzero((PIEL_ANTES > c_[0]).all(1) & (PIEL_ANTES < c_[1]).all(1))
    kd_ = KDTree(len(ce_))
    for i_ in ce_:
        kd_.insert(PIEL_ANTES[i_], int(i_))
    kd_.balance()
    for n in ("pelusa", "nuca"):
        x_ = Z[n + "_X"].copy()
        for i_ in np.flatnonzero((x_[:, 0] > c_[0]).all(1) & (x_[:, 0] < c_[1]).all(1)):
            q_ = kd_.find_n(x_[i_, 0], 3)
            w_ = np.array([1 / (h[2] + 2e-4) for h in q_])
            if q_[0][2] < 0.004:
                x_[i_] += (co_[[h[1] for h in q_]] * (w_ / w_.sum())[:, None]).sum(0).astype(np.float32)
        Z[n + "_X"] = x_

CLIMA = A.get("clima", "")
Z["pestana_X"], Z["pestana_R"] = cl.pestanas(Z["pestana_X"], Z["pestana_R"])


def ralear(n, queda, grueso=1.0, corto=0.0, semilla=21):
    """saca pelos al azar: en las fotos reales (24/12) la ceja refleja 0.6 de la piel de al lado y la barba 0.4; con todos los pelos daban 0.1"""
    g = np.random.default_rng(semilla)
    s = g.random(len(Z[n + "_X"])) < queda
    X, r = Z[n + "_X"][s], Z[n + "_R"][s] * grueso
    if corto:                                    # largos distintos: con todos iguales el borde parecia cortado con molde
        k = (1 - corto * g.random(len(X)) ** 1.5)[:, None, None]
        u = np.linspace(0, 1, X.shape[1])[None, :, None] * k * (X.shape[1] - 1)
        i = np.clip(u.astype(int), 0, X.shape[1] - 2)
        a, b = np.take_along_axis(X, np.repeat(i, 3, 2), 1), np.take_along_axis(X, np.repeat(i + 1, 3, 2), 1)
        X = a + (b - a) * (u - i)
    Z[n + "_X"], Z[n + "_R"] = X.astype(np.float32), r.astype(np.float32)


ralear("ceja", f("ceja_queda", 0.60), 0.90, 0.35)
V4 = A.get("pelo_real", "1") == "1"            # version 4: barba y peinado nuevos (pelo_real.py)
if V4:
    import pelo_real as pr

    Xb = Z["barba_X"]
    ralear("barba", 0.22, 0.90, 0.60)          # de la barba vieja queda solo el pelito corto del fondo
    Z["barba2_X"], Z["barba2_R"], Z["barba2_M"], Z["barba2_J"], SOMBRA = pr.barba(Z["piel_V"], Z["piel_F"], Z["piel_N"], Xb, f("barba_cm2", 160.0), f("barba_largo", 0.90))
    Z["ceja_X"], Z["ceja_R"], Z["ceja_M"], SOMBRA_CEJA, UV_CEJA = pr.cejas(Z["piel_V"], Z["piel_F"], Z["piel_N"], Z["ceja_X"])
    print("barba nueva: %d pelos, largo medio %.1f mm" % (len(Z["barba2_X"]), 1000 * np.linalg.norm(np.diff(Z["barba2_X"], axis=1), axis=2).sum(1).mean()))
    PEINADO = A.get("peinado", "2026")         # 2026 = ultimos partidos con Inter Miami (noviembre); 2025 = corto a los costados, como hasta la version 8
    if PEINADO != "2026":
        Z["pelo_X"], Z["pelo_R"], Z["pelo_M"] = pr.peinar(Z["pelo_X"], Z["pelo_R"], Z["piel_V"], Z["piel_N"])
    if PEINADO == "2026":
        Z["pelo_X"], Z["pelo_R"], Z["pelo_M"] = pr.melena(Z["pelo_X"], Z["piel_V"], Z["piel_N"], Z["piel_F"], estilo=A.get("estilo", "corto"))
        print("pelo 2026: %d pelos, largo medio %.0f mm" % (len(Z["pelo_X"]), 1000 * np.linalg.norm(np.diff(Z["pelo_X"], axis=1), axis=2).sum(1).mean()))
    elif A.get("copete", "1") == "1":
        Z["pelo_X"], Z["pelo_R"], Z["pelo_M"] = pr.copete(Z["pelo_X"], Z["pelo_R"], Z["pelo_M"], Z["piel_V"], Z["piel_N"])
    else:
        fx = pr.flequillo(Z["pelo_X"], Z["pelo_R"], Z["piel_V"], Z["piel_N"])
        Z["pelo_X"], Z["pelo_R"], Z["pelo_M"] = (np.concatenate([a_, b_]) for a_, b_ in zip((Z["pelo_X"], Z["pelo_R"], Z["pelo_M"]), fx))
else:
    ralear("barba", f("barba_queda", 0.92), 0.90, 0.45)
    ralear("pelo", 1.0, 1.0, 0.18)
if CLIMA == "lluvia":
    for n, q, k in (("pelo", 2600, 0.85), ("nuca", 900, 0.6), ("barba2" if V4 else "barba", 3000, 0.55)):
        Z[n + "_X"] = cl.mojar(Z[n + "_X"], q, k)
elif not V4:                                     # seco: mechones flojos; transpirado: un poco mas pegado
    Z["pelo_X"] = cl.mojar(Z["pelo_X"], 7000, 0.55 if CLIMA else f("mechon", 0.38))


def direccion(giro, alto):
    g, a = math.radians(giro), math.radians(alto)
    return np.array([math.sin(g) * math.cos(a), math.sin(a), math.cos(g) * math.cos(a)])


def g2b(v):
    """juego (Y arriba, Z hacia adelante) -> Blender (Z arriba)"""
    v = np.asarray(v, np.float32)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


# ------------------------------------------------------------------ ayudas de nodos
def material(n):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    o = t.nodes.new("ShaderNodeOutputMaterial")
    return m, t, o


def nodo(t, tipo, **k):
    n = t.nodes.new(tipo)
    for a, v in k.items():
        if hasattr(n, a):
            setattr(n, a, v)
        else:
            n.inputs[a.replace("_", " ")].default_value = v
    return n


def poner(n, **k):
    for a, v in k.items():
        n.inputs[a.replace("_", " ")].default_value = v


def cuenta(t, op, a, b=None, c=None, tope=False):
    n = t.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = tope
    for i, x in enumerate((a, b, c)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            t.links.new(x, n.inputs[i])
    return n.outputs[0]


def imagen(t, n, color=False, uv=None, caja=0.0, vec=None):
    i = t.nodes.new("ShaderNodeTexImage")
    i.image = bpy.data.images.load(os.path.join(D, n), check_existing=True)
    i.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    i.interpolation = "Cubic"
    if caja:
        i.projection = "BOX"
        i.projection_blend = caja
    if vec is not None:
        t.links.new(vec, i.inputs["Vector"])
    return i


def esquinas(im, color):
    """saca de la esquina de adentro de los ojos los hilitos claros pintados en el color y el relieve roto (daban manchas blancas como espuma)"""
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    for (x0, y0), (x1, y1) in (((0.3916, 0.5813), (0.4578, 0.6509)), ((0.5420, 0.5772), (0.6117, 0.6564))):
        X0, X1, Y0, Y1 = int(x0 * w), int(x1 * w), int(y0 * h), int(y1 * h)
        p = a[Y0:Y1, X0:X1, :3].copy()
        yy, xx = np.mgrid[-1:1:p.shape[0] * 1j, -1:1:p.shape[1] * 1j]
        k = np.clip((1 - np.hypot(xx, yy)) / 0.35, 0, 1)[..., None]
        if color == "rug":
            a[Y0:Y1, X0:X1, :3] = np.clip(p * (1 + (f("esq_rug", 1.3) - 1) * k), 0, 1)
            continue
        s = (3.5 if color else f("esq_px", 6.0)) * w / 2048
        n = int(3 * s) + 1
        g = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2)
        g /= g.sum()
        b = np.pad(p, ((n, n), (n, n), (0, 0)), "edge")
        b = np.apply_along_axis(np.convolve, 0, b, g, "valid")
        b = np.apply_along_axis(np.convolve, 1, b, g, "valid")
        q = np.minimum(p, b * 1.01 + 0.004) if color else b * 0.85 + p * 0.15
        a[Y0:Y1, X0:X1, :3] = p + (q - p) * k
    im.pixels.foreach_set(a.ravel())
    im.update()
    im.pack()          # sin esto Cycles vuelve a leer el archivo del disco y la limpieza no llega al render


def piel_brazo():
    m, t, o = material("piel_brazo")
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.subsurface_method = "RANDOM_WALK_SKIN"
    hs = nodo(t, "ShaderNodeHueSaturation")
    poner(hs, Value=f("piel_val", 1.25))
    t.links.new(imagen(t, "brazo_color.png", True).outputs[0], hs.inputs["Color"])
    t.links.new(hs.outputs[0], p.inputs["Base Color"])
    poner(p, Subsurface_Weight=1.0, Subsurface_Scale=0.0030, Subsurface_IOR=1.4, Subsurface_Anisotropy=0.8, IOR=1.4, Roughness=0.46)
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.373, 0.185)
    t.links.new(p.outputs[0], o.inputs[0])
    return m


def borde_parpado(ob):
    """marca (atributo borde, 0 a 1) la piel pegada al borde del parpado: ahi es fina, rosada y humeda; con el color de la cara quedaba una franja blanca"""
    from mathutils.kdtree import KDTree
    q = Z["lagrima_V"]
    k = KDTree(len(q))
    for i, v in enumerate(q):
        k.insert(v, i)
    k.balance()
    V = Z["piel_V"]
    d = np.ones(len(V), np.float32)
    lo, hi = q.min(0) - 0.004, q.max(0) + 0.004
    for i in np.flatnonzero(((V > lo) & (V < hi)).all(1)):
        d[i] = k.find(V[i])[2]
    a = ob.data.attributes.new("borde", "FLOAT", "POINT")
    a.data.foreach_set("value", np.clip(1 - (d - 0.0006) / 0.0014, 0, 1).astype(np.float32))


def separar(t, c):
    n = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(c, n.inputs[0])
    return n.outputs


def malla(n, V, F, U, N, m):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if (fn * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    me = bpy.data.meshes.new(n)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", g2b(V).ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", U[F.ravel()].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.normals_split_custom_set_from_vertices(g2b(N))
    me.materials.append(m)
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    return o


# ------------------------------------------------------------------ piel
LABIOS = V4 and A.get("labios", "1") == "1"


def _atributo(t, n):
    a = nodo(t, "ShaderNodeAttribute")
    a.attribute_name = n
    return a


def labios_nuevos(ob, V0):
    """guarda en la malla los datos de labios.py: V0 = cara con la boca cerrada"""
    import labios as lb

    im = next(i for i in bpy.data.images if i.name.startswith("cara") and "_color" in i.name)
    W, H = im.size
    q = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(q)
    q = q.reshape(H, W, 4)[..., :3]

    def color(U):
        x, y = (U[:, 0] * W).astype(int), (U[:, 1] * H).astype(int)
        c = np.mean([q[(y + j).clip(0, H - 1), (x + i).clip(0, W - 1)] for i in (-6, -3, 0, 3, 6) for j in (-6, -3, 0, 3, 6)], 0)
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * np.array([0.95, 1.00, 0.92])

    pa_ = globals().get("PARCHE")
    if pa_:
        dat = lb.con_boca_nueva(pa_, color)
    else:
        dat = lb.labios(V0, Z["piel_F"], Z["piel_U"], Z["piel_N"], color)
        dat.pop("piel_limpia")
    for n, a in dat.items():
        if a.ndim == 1:
            ob.data.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", a)
        elif n == "lab_color":
            ob.data.attributes.new(n, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[a, np.ones(len(a), np.float32)].astype(np.float32).ravel())
        else:
            ob.data.attributes.new(n, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a.ravel())


def piel():
    m, t, o = material("piel")
    L = t.links.new
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.subsurface_method = "RANDOM_WALK_SKIN"
    nue = "cara2" if A.get("mapas", "nuevos") == "nuevos" and os.path.exists(os.path.join(D, "cara2_color.png")) else "cara"
    print("mapas de la cara:", nue)
    col = imagen(t, nue + "_color.png", True)
    esquinas(col.image, True)
    hs = nodo(t, "ShaderNodeHueSaturation")
    hs.name = "piel_sat"
    poner(hs, Hue=0.5 + f("tono", 0.0) / 360, Saturation=f("sat", 0.96), Value=f("piel_val", 1.25 if nue == "cara" else 1.0))
    L(col.outputs[0], hs.inputs["Color"])
    at = nodo(t, "ShaderNodeAttribute")
    at.attribute_name = "borde"
    ro_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    L(at.outputs["Fac"], ro_.inputs[0])
    # manchas de sangre y de pigmento, de 2 a 15 mm: con el color parejo del mapa la cara parecia de plastico
    tm = nodo(t, "ShaderNodeTexCoord")
    ult = hs.outputs[0]
    for es_, de, tinte, fu in ((95.0, 5.0, (0.96, 0.80, 0.80, 1), 0.55), (260.0, 4.0, (0.93, 0.88, 0.78, 1), 0.45)):
        nz = nodo(t, "ShaderNodeTexNoise")
        poner(nz, Scale=es_, Detail=de, Roughness=0.6)
        L(tm.outputs["Object"], nz.inputs["Vector"])
        mm = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", nz.outputs[0], 3.0, -1.1, tope=True), fu * f("manchas", 0.6)), mm.inputs[0])
        L(ult, mm.inputs[6])
        mm.inputs[7].default_value = tinte
        ult = mm.outputs[2]
    if os.path.exists(os.path.join(D, "pecas.png")):
        mm = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mm.inputs[0].default_value = f("pecas", 1.0)
        L(ult, mm.inputs[6])
        ga_ = nodo(t, "ShaderNodeGamma")          # al lado de eFootball (24/12 19:45) las pecas casi no se veian
        ga_.inputs[1].default_value = f("pecas_fuerza", 1.7)
        L(imagen(t, "pecas.png").outputs[0], ga_.inputs[0])
        L(ga_.outputs[0], mm.inputs[7])
        ult = mm.outputs[2]
    # prueba 3 (Agustin 25/12 03:29: "los agujeros de la nariz deberian ser agujeros de verdad y tener un poco de sombra propia"). La fosa es mas honda (nariz.py) y, ademas, la piel
    # de adentro se oscurece segun cuanto cielo ve: con la luz que cruza la piel el fondo quedaba rosado y encendido. Solo en la caja de las fosas
    sx_ = nodo(t, "ShaderNodeSeparateXYZ")
    L(tm.outputs["Object"], sx_.inputs[0])
    caja_ = cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", cuenta(t, "ABSOLUTE", sx_.outputs[0]), -1 / 0.003, 0.020 / 0.003, tope=True), cuenta(t, "MULTIPLY_ADD", sx_.outputs[1], -1 / 0.004, -0.156 / 0.004, tope=True)),
                   cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", sx_.outputs[2], 1 / 0.003, -1.656 / 0.003, tope=True), cuenta(t, "MULTIPLY_ADD", sx_.outputs[2], -1 / 0.003, 1.677 / 0.003, tope=True)))
    ao_ = nodo(t, "ShaderNodeAmbientOcclusion")
    ao_.samples = 3
    ao_.inputs["Distance"].default_value = 0.006
    mf_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    L(cuenta(t, "MULTIPLY", caja_, cuenta(t, "MULTIPLY_ADD", ao_.outputs["AO"], -f("fosa", 0.9) / 0.35, f("fosa", 0.9) * 0.62 / 0.35, tope=True)), mf_.inputs[0])
    L(ult, mf_.inputs[6])
    mf_.inputs[7].default_value = (0.20, 0.09, 0.07, 1)
    ult = mf_.outputs[2]
    if V4:                      # medido en las fotos: G/B 1.1 a 1.5 y R/G 1.8 a 2.2; la nuestra daba rosada (poco verde contra el azul)
        mm = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mm.inputs[0].default_value = f("tono", 1.0)
        L(ult, mm.inputs[6])
        mm.inputs[7].default_value = (0.95, 1.00, 0.92, 1)
        cu_ = nodo(t, "ShaderNodeAttribute")          # sombra del pelo naciente sobre el cuero cabelludo: sin esto se veia la piel clara entre mechones
        cu_.attribute_name = "raices"
        m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(cu_.outputs["Fac"], m2.inputs[0])
        L(mm.outputs[2], m2.inputs[6])
        m2.inputs[7].default_value = (0.20, 0.17, 0.15, 1)
        ult = m2.outputs[2]
        # nariz: poros abiertos de 0.3 mm cada ~0.8 mm en la punta y las alas, piel algo mas roja
        vo_ = nodo(t, "ShaderNodeTexVoronoi")
        poner(vo_, Scale=1250.0, Randomness=1.0)
        L(tm.outputs["Object"], vo_.inputs["Vector"])
        poro_n = cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", vo_.outputs["Distance"], -4.2, 1.15, tope=True), _atributo(t, "nariz").outputs["Fac"])
        for fa_, co_ in ((_atributo(t, "oreja").outputs["Fac"], (1.0, 0.77, 0.74, 1)), (cuenta(t, "MULTIPLY", _atributo(t, "nariz").outputs["Fac"], 0.55), (1.0, 0.86, 0.84, 1)), (cuenta(t, "MULTIPLY", poro_n, 0.30), (0.62, 0.45, 0.40, 1))):
            m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
            L(fa_, m2.inputs[0])
            L(ult, m2.inputs[6])
            m2.inputs[7].default_value = co_
            ult = m2.outputs[2]
        # textura debajo de las hebras: sombra de la raiz y pelitos pintados. Barba: puntos y rayitas hacia abajo; ceja: rayitas en el sentido del pelo
        for at_n, uv_n, esc_, co_, fu_ in (("sombra_barba", None, (3400.0, 3400.0, 900.0), (0.34, 0.33, 0.33, 1), f("sombra_barba", 0.46)), ("sombra_ceja", "uv_ceja", (0.30, 4.6, 1.0), (0.30, 0.34, 0.36, 1), f("sombra_ceja", 0.42))):
            v_ = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY")
            L(_atributo(t, uv_n).outputs["Vector"] if uv_n else tm.outputs["Object"], v_.inputs[0])
            v_.inputs[1].default_value = esc_
            no_ = nodo(t, "ShaderNodeTexNoise")
            poner(no_, Scale=1.0, Detail=2.0, Roughness=0.6, Distortion=0.3)
            L(v_.outputs[0], no_.inputs["Vector"])
            pel_ = cuenta(t, "MULTIPLY_ADD", no_.outputs[0], 3.4, -1.05, tope=True)
            m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
            L(cuenta(t, "MULTIPLY", _atributo(t, at_n).outputs["Fac"], cuenta(t, "MULTIPLY_ADD", pel_, 0.62 * fu_, 0.38 * fu_)), m2.inputs[0])
            L(ult, m2.inputs[6])
            m2.inputs[7].default_value = co_
            ult = m2.outputs[2]
    # version 10 (Agustin 24/12 20:47: "no tiene roughness tampoco", "ni un mejor normal map"). En su foto de cerca la piel esta llena de puntos oscuros: poros con pelito naciente y pecas de
    # 0.3 a 0.5 mm cada 2 a 3 mm, y entre ellos poros finos cada 0.8 mm. Son esferas al azar que la piel corta, asi cada una sale de otro tamanio
    punto = []
    for es_, ra_p, fu_p in ((690.0, 0.170, f("puntos", 0.42)), (1880.0, 0.190, f("poros_finos", 0.34))):
        vo_ = nodo(t, "ShaderNodeTexVoronoi")
        poner(vo_, Scale=es_, Randomness=1.0)
        L(tm.outputs["Object"], vo_.inputs["Vector"])
        az_ = separar(t, vo_.outputs["Color"])[0]
        q_ = cuenta(t, "MULTIPLY_ADD", vo_.outputs["Distance"], -1.6 / ra_p, 1.6, tope=True)      # 1 en el centro, 0 en el borde
        q_ = cuenta(t, "MULTIPLY", q_, _atributo(t, "piel_libre").outputs["Fac"])
        punto.append(q_)
        m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(cuenta(t, "MULTIPLY", q_, cuenta(t, "MULTIPLY_ADD", az_, 0.8 * fu_p, 0.45 * fu_p), tope=True), m2.inputs[0])
        L(ult, m2.inputs[6])
        m2.inputs[7].default_value = (0.62, 0.44, 0.35, 1)
        ult = m2.outputs[2]
    # zonas de color de cualquier cara (Jimenez 2010): sangre en nariz, pomulos y parpados; amarilla en la frente
    for at_n, co_, fu_ in (("zona_roja", (1.0, 0.80, 0.78, 1), f("zona_roja", 0.60)), ("zona_amarilla", (1.08, 0.84, 0.68, 1), f("zona_amarilla", 0.90)),          # prueba 4: su frente es mas roja y calida que la nuestra (R/G 1.74 contra 1.49): la zona de la frente deja de ser amarilla
                           ("ojera", (1.02, 1.34, 1.50, 1), f("ojera", 0.95))):          # prueba 4: en su referencia la piel bajo el ojo es mas clara y gris violacea (R/G 1.42 contra 1.75 de la mejilla); la teniamos roja y oscura
        m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(cuenta(t, "MULTIPLY", _atributo(t, at_n).outputs["Fac"], fu_), m2.inputs[0])
        L(ult, m2.inputs[6])
        m2.inputs[7].default_value = co_
        ult = m2.outputs[2]
    if A.get("boca") and A.get("boca") != "enojo":      # el fondo de cada pliegue de la sonrisa junta sombra y sangre: solo con relieve parecian rayas blancas
        ar_ = imagen(t, os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_sonrisa.png"))
        m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(cuenta(t, "MULTIPLY_ADD", ar_.outputs[0], -9.0, 4.5 - 0.04, tope=True), m2.inputs[0])
        L(ult, m2.inputs[6])
        m2.inputs[7].default_value = (0.76, 0.56, 0.48, 1)
        ult = m2.outputs[2]
    if LABIOS:                  # labios nuevos por cuenta (labios.py) encima de los de la textura
        at_ = lambda n_: _atributo(t, n_)  # noqa: E731
        fi_ = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY")
        L(at_("lab_uv").outputs["Vector"], fi_.inputs[0])
        fi_.inputs[1].default_value = (1.15, 0.16, 1.0)             # surcos cada ~0.9 mm, a lo alto del labio
        n1_ = nodo(t, "ShaderNodeTexNoise")
        poner(n1_, Scale=1.0, Detail=4.0, Roughness=0.62, Distortion=0.25)
        L(fi_.outputs[0], n1_.inputs["Vector"])
        surco = cuenta(t, "POWER", cuenta(t, "SUBTRACT", 1.0, cuenta(t, "ABSOLUTE", cuenta(t, "MULTIPLY_ADD", n1_.outputs[0], 5.0, -2.5)), tope=True), 2.5)
        fi2 = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY")
        L(at_("lab_uv").outputs["Vector"], fi2.inputs[0])
        fi2.inputs[1].default_value = (5.0, 1.1, 1.0)               # lineas finas entre los surcos
        n2_ = nodo(t, "ShaderNodeTexNoise")
        poner(n2_, Scale=1.0, Detail=3.0, Roughness=0.6)
        L(fi2.outputs[0], n2_.inputs["Vector"])
        seco = cuenta(t, "MULTIPLY", at_("lab_labio").outputs["Fac"], cuenta(t, "MULTIPLY_ADD", at_("lab_humedo").outputs["Fac"], -0.75, 1.0))
        mm = nodo(t, "ShaderNodeMix", data_type="RGBA")
        L(at_("lab_tapa").outputs["Fac"], mm.inputs[0])
        L(ult, mm.inputs[6])
        L(at_("lab_color").outputs["Color"], mm.inputs[7])
        m2 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")     # adentro del surco, mas oscuro y rojo
        L(cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY", surco, seco), 0.30), m2.inputs[0])
        L(mm.outputs[2], m2.inputs[6])
        m2.inputs[7].default_value = (0.70, 0.42, 0.42, 1)
        m3 = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")     # manchas del labio, de 1 a 4 mm
        nz = nodo(t, "ShaderNodeTexNoise")
        poner(nz, Scale=420.0, Detail=4.0, Roughness=0.6)
        L(tm.outputs["Object"], nz.inputs["Vector"])
        L(cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", nz.outputs[0], 3.0, -1.1, tope=True), cuenta(t, "MULTIPLY", at_("lab_tapa").outputs["Fac"], 0.55)), m3.inputs[0])
        L(m2.outputs[2], m3.inputs[6])
        m3.inputs[7].default_value = (0.90, 0.74, 0.74, 1)
        ult = m3.outputs[2]
    br_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")      # tostado de cancha: en sus fotos al sol la piel da R/G 1.8 a 2.2 y la nuestra quedaba palida. Va despues de los labios: antes dejaba un aro claro alrededor de la boca
    L(cuenta(t, "MULTIPLY_ADD", _atributo(t, "lab_labio").outputs["Fac"], -0.65, 1.0), br_.inputs[0])      # prueba 4: el labio casi no se tuesta (en su referencia es rosado claro; el nuestro daba 0.6 de su luz y mas rojo)
    lc_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    L(cuenta(t, "MULTIPLY", _atributo(t, "lab_labio").outputs["Fac"], f("labio_claro", 1.0)), lc_.inputs[0])
    L(ult, lc_.inputs[6])
    lc_.inputs[7].default_value = (1.34, 1.50, 1.40, 1)
    ult = lc_.outputs[2]
    L(ult, br_.inputs[6])
    br_.name = "piel_tostado"                                  # el color se pone por toma, mas abajo: la mezcla no pasa de 1, asi que mas tostado = el color a esa potencia
    br_.inputs[7].default_value = (0.94, 0.73, 0.63, 1)
    ult = br_.outputs[2]
    L(ult, ro_.inputs[6])
    ro_.inputs[7].default_value = (0.72, 0.42, 0.38, 1)
    L(ro_.outputs[2], p.inputs["Base Color"])
    # recorrido medio de la luz en piel clara (Jensen 2001, piel 1): rojo 3.67 mm, verde 1.37, azul 0.68. Por 1.6 = ~6 mm en rojo (con 2.2 la oreja a contraluz queda naranja):
    # con 1 casi no se distinguia de no tener SSS (medido en la prueba 2: 1.4 % de los pixeles cambia mas de 2 %)
    poner(p, Subsurface_Weight=1.0, Subsurface_Scale=0.00367 * f("sss", 1.0), Subsurface_IOR=1.4, Subsurface_Anisotropy=0.8, IOR=1.4)
    # prueba 4: la piel entre los pelos de la ceja y de la barba queda en sombra y solo le llega la luz roja que viaja por dentro: la ceja media R/G 2.8 contra 1.9 de su referencia aun
    # con pelo oscuro y neutro. Donde nace pelo la piel esta llena de raices que frenan esa luz: ahi el recorrido baja a un quinto
    se_ = nodo(t, "ShaderNodeValue")
    se_.name = "sss_escala"
    se_.outputs[0].default_value = 0.00367 * f("sss", 1.0)
    L(cuenta(t, "MULTIPLY", se_.outputs[0], cuenta(t, "MULTIPLY_ADD", cuenta(t, "MAXIMUM", _atributo(t, "sombra_ceja").outputs["Fac"], cuenta(t, "MULTIPLY", _atributo(t, "sombra_barba").outputs["Fac"], 0.75)),
                                                   -f("sss_bajo_pelo", 0.80), 1.0, tope=True)), p.inputs["Subsurface Scale"])
    p.name = "piel_luz"           # el ancho cambia por toma: 1 = medido en piel real; 1.6 solo a contraluz (en las demas daba cera: Agustin 24/12)
    # version 6: medido con una placa mitad al sol y mitad tapada. Con (1.0, 0.373, 0.185) la luz caia en la sombra a 0.98 / 0.47 / 0.26 mm (rojo / verde / azul); con las 149 caras reales
    # de Weyrich 2006 (MERL TR2006-071, sigma_tr 0.551 / 0.979 / 1.550 por mm) el mismo ajuste da 1.04 / 0.70 / 0.46: el rojo estaba bien y faltaban verde y azul, por eso el borde de sombra salia naranja
    p.inputs["Subsurface Radius"].default_value = (1.05, 0.565, 0.330) if f("weyrich", 1.0) else (1.0, 0.373, 0.185)
    pa, pb = separar(t, imagen(t, "peso_a.png").outputs[0]), separar(t, imagen(t, "peso_b.png").outputs[0])
    # poros: seis mosaicos de 20 mm con la altura real en metros
    tc = nodo(t, "ShaderNodeTexCoord")
    es = nodo(t, "ShaderNodeVectorMath", operation="SCALE")
    es.inputs["Scale"].default_value = 50.0
    L(tc.outputs["Object"], es.inputs[0])
    h = None
    k = f("poros", 1.3) * 2e-3
    for n, w, a in (("pores_round", pa[0], 0.039), ("pores_large", pa[1], 0.075), ("forehead", pa[2], 0.030), ("crepe", pb[0], 0.012), ("lips", pb[1], 0.090), ("neck", pb[2], 0.022)):
        x = imagen(t, "poro_%s.png" % n, caja=0.25, vec=es.outputs[0])
        w = cuenta(t, "MULTIPLY", w, _atributo(t, "cara_vieja").outputs["Fac"]) if n == "lips" else w          # la boca nueva trae sus propios surcos
        y = cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", x.outputs[0], 0.5), cuenta(t, "MULTIPLY", w, a * k))
        h = y if h is None else cuenta(t, "ADD", h, y)
    gm = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY")      # grietas de los labios: verticales, cada ~0.7 mm
    gm.inputs[1].default_value = (1500.0, 260.0, 260.0)
    L(tc.outputs["Object"], gm.inputs[0])
    gr = nodo(t, "ShaderNodeTexNoise")
    poner(gr, Scale=1.0, Detail=3.0, Roughness=0.55)
    L(gm.outputs[0], gr.inputs["Vector"])
    gz = cuenta(t, "POWER", cuenta(t, "ABSOLUTE", cuenta(t, "MULTIPLY_ADD", gr.outputs[0], 2.0, -1.0)), 0.5)
    h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", gz, cuenta(t, "MULTIPLY", pb[1], 0.0 if LABIOS else f("grietas", 0.00011))))
    if V4:
        h = cuenta(t, "SUBTRACT", h, cuenta(t, "MULTIPLY", poro_n, 0.000045))
    if LABIOS:
        h = cuenta(t, "SUBTRACT", h, cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY", surco, seco), f("surcos", 0.00015)))
        h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY", n2_.outputs[0], seco), 0.00007))
        h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", at_("lab_reborde").outputs["Fac"], 0.00016))
    ba_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_base.png")
    ba_ = ba_ if os.path.exists(ba_) else os.path.join(D, "arrugas.png")
    if os.path.exists(ba_):      # lineas de la cara y del cuello puestas mirando las fotos reales: arrugas.py (0.5 = nada, 1 = 1 mm)
        ar = imagen(t, ba_)
        h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", ar.outputs[0], 0.5), 2e-3 * f("arrugas", 1.0)))
    if A.get("boca") == "enojo" or A.get("cara") in ("ceno", "enojo"):
        ar = imagen(t, os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_enojo.png"))
        h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", ar.outputs[0], 0.5), 4e-3 * f("fuerza_enojo", 0.75 if A.get("boca") == "enojo" else 0.55)))
    elif A.get("boca"):
        ar = imagen(t, os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_sonrisa.png"))
        h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", ar.outputs[0], 0.5), 4e-3 * f("fuerza_risa", 0.85)))
    h = cuenta(t, "SUBTRACT", h, cuenta(t, "ADD", cuenta(t, "MULTIPLY", punto[0], 8.0e-5 * f("poro_hondo", 1.0)), cuenta(t, "MULTIPLY", punto[1], 5.5e-5 * f("poro_hondo", 1.0))))
    ru = nodo(t, "ShaderNodeTexNoise")          # granito finisimo entre los poros: rompe el brillo como en la piel real
    poner(ru, Scale=5200.0, Detail=3.0)
    L(tc.outputs["Object"], ru.inputs["Vector"])
    h = cuenta(t, "ADD", h, cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", ru.outputs[0], 0.5), 8e-6))
    nm = nodo(t, "ShaderNodeNormalMap")
    nm.uv_map = "UVMap"
    L(cuenta(t, "MULTIPLY", _atributo(t, "cara_vieja").outputs["Fac"], f("relieve", 0.45 if nue == "cara" else 0.8)), nm.inputs["Strength"])      # al lado de la boca nueva el mapa queda estirado: rayas blancas junto al labio
    rel = imagen(t, nue + "_normal.png")
    esquinas(rel.image, False)
    L(rel.outputs[0], nm.inputs["Color"])
    bu = nodo(t, "ShaderNodeBump")
    bu.inputs["Strength"].default_value = 1.0
    bu.inputs["Distance"].default_value = 1.0
    L(h, bu.inputs["Height"])
    L(nm.outputs[0], bu.inputs["Normal"])
    L(bu.outputs[0], p.inputs["Normal"])
    # brillo: rugosidad de su mapa; encima, una capa fina de grasa y transpiracion a manchas
    ro = imagen(t, nue + "_rugosidad.png")
    esquinas(ro.image, "rug")
    zo = nodo(t, "ShaderNodeTexNoise")           # zonas secas y zonas con grasa, de 1 a 3 cm: con una sola rugosidad parecia plastico mojado
    poner(zo, Scale=70.0, Detail=4.0, Roughness=0.6)
    L(tc.outputs["Object"], zo.inputs["Vector"])
    va = cuenta(t, "MULTIPLY_ADD", zo.outputs[0], f("zonas", 0.7), 1.12 - 0.5 * f("zonas", 0.7))
    # el mapa iba casi entero de 0.34 a 0.49: una sola rugosidad y encima una capa de sudor pareja, por eso parecia cera. Medido por zonas (Weyrich 2006, tabla de brillo por zona de la cara):
    # frente, nariz y menton con grasa, mejilla intermedia, barba y cuello mate. Adentro de cada poro, mas mate
    grasa = _atributo(t, "grasa").outputs["Fac"]
    zn_ = cuenta(t, "MULTIPLY_ADD", grasa, -0.17, f("rug_base", 0.56))
    zn_ = cuenta(t, "ADD", zn_, cuenta(t, "MULTIPLY_ADD", ro.outputs[0], 0.9, -0.40))                            # lo que trae el mapa, como detalle
    zn_ = cuenta(t, "ADD", zn_, cuenta(t, "MULTIPLY_ADD", zo.outputs[0], 0.24, -0.12))
    zn_ = cuenta(t, "ADD", zn_, cuenta(t, "MULTIPLY", cuenta(t, "MAXIMUM", punto[0], punto[1]), 0.22))
    rf_ = cuenta(t, "MULTIPLY", zn_, f("rug", 1.0), tope=True)
    if LABIOS:                  # labio seco afuera, mojado adentro
        ml = nodo(t, "ShaderNodeMix")
        L(at_("lab_labio").outputs["Fac"], ml.inputs[0])
        L(rf_, ml.inputs[2])
        L(cuenta(t, "MULTIPLY_ADD", at_("lab_humedo").outputs["Fac"], -0.06, 0.56), ml.inputs[3])
        rf_ = ml.outputs[0]
    L(rf_, p.inputs["Roughness"])
    ma = nodo(t, "ShaderNodeTexNoise")
    poner(ma, Scale=38.0, Detail=5.0, Roughness=0.62)
    L(tc.outputs["Object"], ma.inputs["Vector"])
    su = cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY_ADD", ma.outputs[0], 2.6, -0.95, tope=True), f("sudor", {"sudor": 0.9, "lluvia": 1.0}.get(CLIMA, 0.0)))
    if not CLIMA:               # en seco: el segundo brillo de la piel, el fino de la grasa, solo donde la hay (dos lobulos, como en Weyrich 2006 y en las caras de cine)
        su = cuenta(t, "MULTIPLY", cuenta(t, "MULTIPLY", grasa, cuenta(t, "MULTIPLY_ADD", ma.outputs[0], 1.6, -0.35, tope=True)), f("grasa", 0.42))
    L(cuenta(t, "ADD", su, cuenta(t, "MULTIPLY", at_("lab_humedo").outputs["Fac"], cuenta(t, "MULTIPLY_ADD", ma.outputs[0], 0.9, -0.36, tope=True)) if LABIOS else cuenta(t, "MULTIPLY", pb[1], 0.18)), p.inputs["Coat Weight"])
    poner(p, Coat_Roughness=0.24 if CLIMA else 0.29, Coat_IOR=1.36)
    L(bu.outputs[0], p.inputs["Coat Normal"])
    L(p.outputs[0], o.inputs[0])
    return m


# ------------------------------------------------------------------ ojos: esclera, iris hundido y cornea que refracta
def torno(n, r, z, c, giro, m, uv, seg=192, alto=None, espejo=1):
    """gira un perfil (r, z) alrededor del eje del ojo; alto(x, y) = relieve en metros que se suma en z; espejo=-1 da vuelta la textura de izquierda a derecha"""
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = np.stack([r[:, None] * np.cos(a), r[:, None] * np.sin(a), np.repeat(z[:, None], seg, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(r) - 1), np.arange(seg), indexing="ij")
    q = np.stack([i * seg + j, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg], -1).reshape(-1, 4)
    F = np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    dr, dz = np.gradient(r), np.gradient(z)
    e = np.stack([-dz[:, None] * np.cos(a), -dz[:, None] * np.sin(a), np.repeat(dr[:, None], seg, 1)], -1).reshape(-1, 3)
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
    if alto is not None:
        P[:, 2] += alto(P[:, 0] * espejo, P[:, 1])
        Q = P.reshape(len(r), seg, 3)
        nn = np.cross(np.gradient(Q, axis=0), np.roll(Q, -1, 1) - np.roll(Q, 1, 1)).reshape(-1, 3)
        nn *= np.sign((nn * e).sum(1, keepdims=True))
        l = np.linalg.norm(nn, axis=1, keepdims=True)
        e = np.where(l > 1e-15, nn / np.maximum(l, 1e-15), e)
    U = np.stack([0.5 + espejo * uv[:, None] * np.cos(a), 0.5 + uv[:, None] * np.sin(a)], -1).reshape(-1, 2)
    y, x = math.radians(giro[0]), math.radians(giro[1])
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    G = Ry @ Rx
    return malla(n, P @ G.T + c, F, U, e @ G.T, m)


def ojos():
    m, t, o = material("ojo")
    L = t.links.new
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.subsurface_method = "RANDOM_WALK"
    im = imagen(t, "iris.png", True)
    uv = nodo(t, "ShaderNodeUVMap")
    vm = nodo(t, "ShaderNodeVectorMath", operation="DISTANCE")
    vm.inputs[1].default_value = (0.5, 0.5, 0.0)
    L(uv.outputs[0], vm.inputs[0])
    d = vm.outputs["Value"]
    esc = cuenta(t, "MULTIPLY_ADD", d, 28.0, -6.44, tope=True)      # 0 = iris, 1 = blanco del ojo
    mz = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mz.inputs[0].default_value = 1.0
    IRIS = A.get("iris", "1") == "1"          # iris.py: color y relieve propios; iris=0 vuelve a la textura del juego
    if IRIS:
        aqui = os.path.dirname(os.path.abspath(__file__))
        k_ = 0.5 / 1.04 / 0.235                      # el iris ocupa 0.235 en la textura del juego y casi toda la imagen propia
        es = nodo(t, "ShaderNodeMapping")
        es.inputs["Scale"].default_value = (k_, k_, 1)
        es.inputs["Location"].default_value = (0.5 - 0.5 * k_, 0.5 - 0.5 * k_, 0)
        L(uv.outputs[0], es.inputs["Vector"])
        i2 = imagen(t, os.path.join(aqui, "iris_color.png"), True, vec=es.outputs[0])
        i2.extension = "EXTEND"
        mi = nodo(t, "ShaderNodeMix", data_type="RGBA")
        L(cuenta(t, "MULTIPLY_ADD", d, 45.0, -9.9, tope=True), mi.inputs[0])
        L(i2.outputs[0], mi.inputs[6])
        L(im.outputs[0], mi.inputs[7])
        L(mi.outputs[2], mz.inputs[6])
    else:
        L(im.outputs[0], mz.inputs[6])
    cr = nodo(t, "ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = tuple(f("iris_luz", 0.42) * q_ for q_ in (0.80, 1.0, 1.36)) + (1,) if IRIS else (2.8, 2.75, 2.5, 1)
    cr.color_ramp.elements[1].color = tuple(f("blanco_ojo", 0.80) * q_ for q_ in (0.98, 1.10, 1.26)) + (1,) if IRIS else (1.04, 1.13, 1.27, 1)          # el blanco del juego es amarillento
    L(esc, cr.inputs[0])
    L(cr.outputs[0], mz.inputs[7])
    # blanco del ojo: mas rosado hacia las esquinas y venas finas que se pierden antes de llegar al iris
    tv = nodo(t, "ShaderNodeTexCoord")
    ru = nodo(t, "ShaderNodeTexNoise")
    poner(ru, Scale=420.0, Detail=3.0)
    L(tv.outputs["Object"], ru.inputs["Vector"])
    co = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    co.inputs[1].default_value = (0.0022, 0.0022, 0.0022)
    L(ru.outputs[1], co.inputs[0])
    L(tv.outputs["Object"], co.inputs[2])
    vo = nodo(t, "ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    poner(vo, Scale=230.0)
    L(co.outputs[0], vo.inputs["Vector"])
    vena = cuenta(t, "SUBTRACT", 1.0, cuenta(t, "MULTIPLY", vo.outputs["Distance"], 22.0, tope=True))
    lejos = cuenta(t, "MULTIPLY_ADD", d, 4.0, -1.15, tope=True)          # 0 junto al iris, 1 cerca de las esquinas
    k = cuenta(t, "ADD", cuenta(t, "MULTIPLY", lejos, 0.35), cuenta(t, "MULTIPLY", vena, cuenta(t, "MULTIPLY", lejos, f("venas", 0.45))), tope=True)
    rs = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    L(k, rs.inputs[0])
    L(mz.outputs[2], rs.inputs[6])
    rs.inputs[7].default_value = (0.92, 0.50, 0.46, 1)
    an_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")       # anillo oscuro donde termina el iris: sin el, el ojo parecia de vidrio
    L(cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", 1.0, cuenta(t, "DIVIDE", cuenta(t, "ABSOLUTE", cuenta(t, "SUBTRACT", d, 0.226)), 0.030), tope=True), f("limbo", 0.55 if IRIS else 0.70)), an_.inputs[0])
    L(rs.outputs[2], an_.inputs[6])
    an_.inputs[7].default_value = (0.20, 0.17, 0.16, 1)
    # prueba 3 (Agustin 25/12 03:29: "a los ojos le falta un modelo eye oclussion", "sombra"): en su foto el blanco del ojo mide un tercio del nuestro, porque los parpados y las
    # pestanas lo tapan del cielo. Se oscurece y enrojece el blanco segun cuanto cielo ve cada punto (solo el blanco: el iris esta bajo la cornea y recibe la sombra real)
    ao = nodo(t, "ShaderNodeAmbientOcclusion")
    ao.samples = 6
    ao.inputs["Distance"].default_value = f("ojo_oclusion_d", 0.0065)
    oc = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    L(cuenta(t, "MULTIPLY", esc, cuenta(t, "MULTIPLY", cuenta(t, "SUBTRACT", 1.0, ao.outputs["AO"]), f("ojo_oclusion", 2.6), tope=True)), oc.inputs[0])
    L(an_.outputs[2], oc.inputs[6])
    oc.inputs[7].default_value = (0.34, 0.17, 0.13, 1)
    L(oc.outputs[2], p.inputs["Base Color"])
    poner(p, Subsurface_Scale=0.0012, IOR=1.38, Roughness=0.42, Coat_Roughness=0.05, Coat_IOR=1.376)
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.40)
    L(cuenta(t, "MULTIPLY", esc, 0.7), p.inputs["Subsurface Weight"])
    if IRIS:                                  # bajo la cornea hay agua: el iris casi no brilla. Con el brillo comun la pupila salia gris y el borde del iris mostraba una linea blanca
        co_ = cuenta(t, "MULTIPLY_ADD", d, 50.0, -12.1, tope=True)
        L(co_, p.inputs["Coat Weight"])
        L(cuenta(t, "MULTIPLY_ADD", co_, 0.45, 0.05), p.inputs["Specular IOR Level"])
    else:
        L(esc, p.inputs["Coat Weight"])
    no = nodo(t, "ShaderNodeTexNoise")
    poner(no, Scale=900.0, Detail=2.0)
    tc = nodo(t, "ShaderNodeTexCoord")
    L(tc.outputs["Object"], no.inputs["Vector"])
    bu = nodo(t, "ShaderNodeBump")
    poner(bu, Strength=0.5, Distance=0.00004)
    L(no.outputs[0], bu.inputs["Height"])
    L(bu.outputs[0], p.inputs["Coat Normal"])
    L(p.outputs[0], o.inputs[0])
    c, tt, oo = vidrio("cornea", 1.376, 0.025)
    ri, R = 0.0063, R_OJO          # prueba 4: en sus referencias el iris ocupa 12 % mas de la abertura; con 5.9 mm quedaba blanco de mas y mirada de susto
    zl = math.sqrt(R * R - ri * ri)
    if IRIS:
        rl = bpy.data.images.load(os.path.join(aqui, "iris_alto.png"))
        rl.colorspace_settings.name = "Non-Color"
        w = rl.size[0]
        REL = np.empty(w * w * 4, np.float32)
        rl.pixels.foreach_get(REL)
        REL = (REL.reshape(w, w, 4)[..., 0] - 0.5) * 0.5e-3 * f("iris_alto", 1.0)            # +-0.25 mm

        def alto(x, y):
            a, b = [((0.5 + 0.5 * q_ / (1.04 * ri)) * w - 0.5).clip(0, w - 1.001) for q_ in (x, y)]
            i, j = b.astype(int), a.astype(int)
            u_, v_ = b - i, a - j
            h = (REL[i, j] * (1 - v_) + REL[i, j + 1] * v_) * (1 - u_) + (REL[i + 1, j] * (1 - v_) + REL[i + 1, j + 1] * v_) * u_
            return np.where(np.hypot(x, y) < ri, h, 0.0)
    for k, e in enumerate(OJOS):
        q = e + np.array([0, 0, f("ojo_z", 0.0006)])              # prueba 3 (Agustin: "los ojos muy detras adentro de el hueco"): 1 mm mas adelante, el parpado apoya en el globo
        g = (f("mira_x", 0.0 if A.get("tomas", "").startswith(("neutra", "forma")) else 8.0), f("mira_y", 0.0 if A.get("tomas", "").startswith(("neutra", "forma")) else -3.0))          # las tomas neutras miran a la camara, como su referencia
        r = np.linspace(0, ri, 170 if IRIS else 60)
        b = ((r - 0.0043) / (ri - 0.0043)).clip(0, 1)              # el iris sube hasta la esclera en 1.5 mm: con un escalon el borde salia recortado como una lente
        z = zl - (0.00105 + 0.0002 * np.cos(r / ri * np.pi)) * (1 - b * b * (3 - 2 * b))
        an = np.linspace(math.asin(ri / R), math.radians(130), 120)
        rr = np.r_[r, R * np.sin(an)]
        zz = np.r_[z, R * np.cos(an)]
        u = np.r_[r / ri * 0.235, (0.235 * (an * R) / (math.asin(ri / R) * R)).clip(0, 0.7)]
        oj_ = torno("ojo%d" % k, rr, zz, q, g, m, u, seg=900 if IRIS else 192, alto=alto if IRIS else None, espejo=-1 if k else 1)      # el otro ojo va espejado
        rc, Rc = 0.0064, 0.0084
        x = np.linspace(0, rc, 70)
        zc = math.sqrt(R * R - rc * rc) - 0.00003 + np.sqrt(Rc**2 - x**2) - math.sqrt(Rc**2 - rc**2)
        cn_ = torno("cornea%d" % k, x, zc, q, g, c, x)
        if A.get("caustica", "1") == "1" and oj_ is not None and cn_ is not None:          # la cornea junta la luz del sol sobre el lado opuesto del iris (Agustin: "el iris en si parece reaccionar a la luz")
            oj_.cycles.is_caustics_receiver = True
            cn_.cycles.is_caustics_caster = True
    if V4:
        rincon()


def rincon():
    """conjuntiva de la esquina de adentro (pliegue semilunar): entre el globo y el lagrimal el juego deja un pozo de 4 mm que salia negro"""
    m, t, o = material("rincon")          # sin SSS: es una lamina abierta y ahi la luz se pierde (salia negra)
    L = t.links.new
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    x = separar(t, nodo(t, "ShaderNodeUVMap").outputs[0])[0]                     # 0 = junto al globo, 1 = junto al lagrimal
    no = nodo(t, "ShaderNodeTexNoise")
    poner(no, Scale=900.0, Detail=3.0)
    L(nodo(t, "ShaderNodeTexCoord").outputs["Object"], no.inputs["Vector"])
    mx = nodo(t, "ShaderNodeMix", data_type="RGBA")
    L(cuenta(t, "ADD", x, cuenta(t, "MULTIPLY_ADD", no.outputs[0], 0.6, -0.3), tope=True), mx.inputs[0])
    mx.inputs[6].default_value = (0.50, 0.42, 0.37, 1)                                 # igual al blanco del ojo: mas claro se veia el corte
    mx.inputs[7].default_value = (0.62, 0.27, 0.23, 1)
    L(mx.outputs[2], p.inputs["Base Color"])
    poner(p, Roughness=0.40, Coat_Weight=1.0, Coat_Roughness=0.07, Coat_IOR=1.34)
    bu = nodo(t, "ShaderNodeBump")
    poner(bu, Strength=0.6, Distance=0.00010)
    L(no.outputs[0], bu.inputs["Height"])
    L(bu.outputs[0], p.inputs["Normal"])
    L(bu.outputs[0], p.inputs["Coat Normal"])
    L(p.outputs[0], o.inputs[0])
    n = 61
    for k, (c, s, z0, fin) in enumerate(((OJOS[0], -1, 0.1495, 0.0211), (OJOS[1], 1, 0.1491, 0.0232))):
        a, b = np.meshgrid(np.linspace(0.0168, fin, n), np.linspace(-0.0055, 0.0055, n), indexing="ij")
        gl = c[2] + np.sqrt(np.maximum(R_OJO**2 - (a - s * c[0]) ** 2 - b**2, 1e-9)) - 0.00006
        pl = z0 + 0.0004 * np.exp(-0.5 * ((a - 0.0193) / 0.0009) ** 2) - 0.25 * (a - 0.0195).clip(0, 9) - 14.0 * b**2
        q = 0.0002
        z = q * np.logaddexp(gl / q, pl / q)                                    # maximo suave: se apoya en el globo sin costura
        z = z - 0.0004 * ((a - fin + 0.0011) / 0.0011).clip(0, 1) ** 2                # la punta se mete en el globo: sin esto quedaba una raya vertical
        P = np.stack([s * a, c[1] + b - 0.0006, z], -1)
        z = np.gradient(P, axis=0), np.gradient(P, axis=1)
        N = np.cross(z[0], z[1]) * s
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        N *= np.sign(N[..., 2:])
        i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
        f_ = np.stack([i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1], -1).reshape(-1, 4)
        if s < 0:
            f_ = f_[:, ::-1]
        U = np.stack([((0.0212 - a) / 0.0030).clip(0, 1), b * 100 + 0.5], -1)
        malla("rincon%d" % k, P.reshape(-1, 3).astype(np.float32), np.r_[f_[:, [0, 1, 2]], f_[:, [0, 2, 3]]], U.reshape(-1, 2), N.reshape(-1, 3), m)


def agua():
    """borde humedo del parpado: la tira del juego es ancha y con vidrio puro quedaba una linea blanca seguida"""
    m, t, o = vidrio("agua", 1.336, 0.09)
    a = o.inputs[0].links[0].from_socket
    tr = nodo(t, "ShaderNodeBsdfTransparent")
    no = nodo(t, "ShaderNodeTexNoise")
    poner(no, Scale=1400.0, Detail=2.0)
    tc = nodo(t, "ShaderNodeTexCoord")
    t.links.new(tc.outputs["Object"], no.inputs["Vector"])
    mx = nodo(t, "ShaderNodeMixShader")
    t.links.new(cuenta(t, "MULTIPLY_ADD", no.outputs[0], 2.0, -0.7 + f("agua", 0.0), tope=True), mx.inputs[0])
    t.links.new(tr.outputs[0], mx.inputs[1])
    t.links.new(a, mx.inputs[2])
    t.links.new(mx.outputs[0], o.inputs[0])
    return m


def lagrimal():
    """carne rosada y humeda en la esquina de adentro del ojo (caruncula), hundida en el borde del parpado para que no se vea el corte"""
    m, t, o = material("lagrimal")
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.subsurface_method = "RANDOM_WALK"
    p.inputs["Base Color"].default_value = (0.55, 0.22, 0.19, 1)
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.25)
    poner(p, Subsurface_Weight=1.0, Subsurface_Scale=0.0015, Roughness=0.52, Coat_Weight=0.08, Coat_Roughness=0.35, Coat_IOR=1.34)          # prueba 4: con capa (0.8, y despues 0.4) reflejaba el foco de frente entero y salia una bolita blanca: comprobado con lagrimal=0
    no = nodo(t, "ShaderNodeTexNoise")
    poner(no, Scale=2200.0, Detail=2.0)
    tc = nodo(t, "ShaderNodeTexCoord")
    t.links.new(tc.outputs["Object"], no.inputs["Vector"])
    bu = nodo(t, "ShaderNodeBump")
    poner(bu, Strength=0.9, Distance=0.00016)
    t.links.new(no.outputs[0], bu.inputs["Height"])
    t.links.new(bu.outputs[0], p.inputs["Normal"])
    t.links.new(p.outputs[0], o.inputs[0])
    a, b = np.meshgrid(np.linspace(0, np.pi, 33), np.linspace(0, 2 * np.pi, 49), indexing="ij")
    q = np.stack([np.cos(a), np.sin(a) * np.cos(b), np.sin(a) * np.sin(b)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(32), np.arange(48), indexing="ij")
    k = np.stack([i * 49 + j, (i + 1) * 49 + j, (i + 1) * 49 + j + 1, i * 49 + j + 1], -1).reshape(-1, 4)
    F = np.r_[k[:, [0, 1, 2]], k[:, [0, 2, 3]]]
    r = np.array([0.0022, 0.0015, 0.0013]) * (1 + 0.14 * f("esquina_ojo", 0.0))          # prueba 3 (Agustin: "lagrimales"): con 1.4 mm la esquina quedaba como una raya negra; la caruncula real mide 4 a 5 mm
    for n, c in enumerate(((-0.0168, 1.7029, 0.1489), (0.0177, 1.7013, 0.1495))):        # esquinas medidas en la malla del parpado
        c = np.array(c) + (np.asarray(FORMA(np.array([c])))[0] if "FORMA" in globals() and f("forma", 1.0) else 0.0) + np.array([0.0018 * f("esquina_ojo", 0.0) * (1 if c[0] > 0 else -1), 0.0003 * f("esquina_ojo", 0.0), -0.0008])          # sigue a la esquina del parpado (ahora 2.8 mm mas cerca de la nariz), queda 2 mm hacia el ojo y un poco metida
        malla("lagrimal%d" % n, q * r + c, F, np.stack([a, b], -1).reshape(-1, 2), q / r / np.linalg.norm(q / r, axis=1, keepdims=True), m)


def vidrio(n, ior, rug=0.0):
    """refracta para la camara y deja pasar la luz del sol (sin caustica ruidosa)"""
    m, t, o = material(n)
    g = nodo(t, "ShaderNodeBsdfPrincipled")
    poner(g, Transmission_Weight=1.0, IOR=ior, Roughness=rug)
    g.inputs["Base Color"].default_value = (1, 1, 1, 1)
    tr = nodo(t, "ShaderNodeBsdfTransparent")
    lp = nodo(t, "ShaderNodeLightPath")
    mx = nodo(t, "ShaderNodeMixShader")
    k = cuenta(t, "MAXIMUM", lp.outputs["Is Shadow Ray"], lp.outputs["Is Diffuse Ray"])
    t.links.new(k, mx.inputs[0])
    t.links.new(g.outputs[0], mx.inputs[1])
    t.links.new(tr.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], o.inputs[0])
    return m, t, o


# ------------------------------------------------------------------ pelo
# color por pelo segun su melanina, medido en las capturas de eFootball y fotos que paso Agustin (24/12 18:33): pelo R/G 1.2 a 1.35 y G/B 1.2 (castaño frio y oscuro), barba R/G 2.1 a 2.3 y
# G/B 1.4 (rojiza), ceja R/G 1.7 a 2.3 y G/B 1.4, bastante mas clara que el pelo. Con la melanina de Blender el pelo daba 2.2 y 2.1: dorado a contraluz
# Los numeros son absorcion de la fibra (rojo, verde, azul), no color: con el modo "color" de Blender el pelo salia rubio ceniza
# 24/12 19:26, Agustin: "revisa como ls luz atraviesa las  cejas y el pelo". Medido en sus fotos al sol: pelo R/G 1.8 a 2.0 y G/B 1.2 a 1.6; el nuestro daba 1.38 y 1.16 (gris a contraluz).
# La absorcion pasa a proporcion 1 : 1.55 : 2.2, entre la medida en eFootball y la de la eumelanina (1 : 1.66 : 3.3, d'Eon 2011)
TINTES = {"pelo": ((0.10, (0.04, 0.06, 0.09)), (0.50, (0.38, 0.65, 0.98)), (0.72, (0.77, 1.27, 1.88)), (0.92, (1.60, 2.35, 3.15))),
          "barba": ((0.08, (0.03, 0.04, 0.06)), (0.45, (0.17, 0.29, 0.44)), (0.72, (0.66, 1.00, 1.36)), (0.92, (1.50, 2.08, 2.60))),
          "ceja": ((0.30, (0.13, 0.20, 0.28)), (0.60, (0.60, 0.80, 1.00)), (0.80, (1.70, 2.05, 2.35)), (0.95, (2.60, 3.00, 3.30)))}
TINTES["nuca"], TINTES["barba2"] = TINTES["pelo"], TINTES["barba"]


def pelo(n, melanina, rojo, rug=0.17, var=0.18, afina=0.7):
    # rug = cuanto se abre el brillo a lo largo del pelo. Marschner 2003 (tabla 1) midio 5 a 10 grados en pelo real, y la mitad para la luz que lo atraviesa; en Cycles 0.17 = 8.4 grados,
    # 0.20 = 10. Estaba en 0.24 (12.7) y la ceja en 0.36 (21): la luz se desparramaba y el pelo parecia fieltro
    X, R = Z[n + "_X"], Z[n + "_R"]
    m, t, o = material(n)
    h = nodo(t, "ShaderNodeBsdfHairPrincipled")
    h.parametrization = "MELANIN"
    poner(h, Melanin=melanina, Roughness=rug, Radial_Roughness=0.32, IOR=1.55, Random_Color=var, Random_Roughness=0.4)
    h.inputs["Melanin Redness"].default_value = rojo
    M, J = Z.get(n + "_M"), Z.get(n + "_J")
    for q, e in ((M, "Melanin"), (J, "Melanin Redness")):       # un color por pelo: con uno solo la barba parecia pintada
        if q is not None:
            at = nodo(t, "ShaderNodeAttribute")
            at.attribute_name = e.split()[-1].lower()
            t.links.new(at.outputs["Fac"], h.inputs[e])
            if e == "Melanin":
                at_m = at
    i = nodo(t, "ShaderNodeHairInfo")
    t.links.new(i.outputs["Random"], h.inputs["Random"])
    if V4 and n in TINTES:
        h.parametrization = "ABSORPTION"
        cr = nodo(t, "ShaderNodeValToRGB")
        el = cr.color_ramp.elements
        for k_, (po_, co_) in enumerate(TINTES[n]):
            q = el[0] if k_ == 0 else (el[1] if k_ == 1 else el.new(po_))
            q.position, q.color = po_, tuple(v_ / 4 for v_ in co_) + (1,)
        if M is None:
            t.links.new(cuenta(t, "MULTIPLY_ADD", i.outputs["Random"], 0.24, melanina - 0.12), cr.inputs[0])
        else:
            t.links.new(at_m.outputs["Fac"], cr.inputs[0])
        x4 = nodo(t, "ShaderNodeVectorMath", operation="SCALE")
        x4.inputs["Scale"].default_value = 4.0
        t.links.new(cr.outputs[0], x4.inputs[0])
        t.links.new(x4.outputs[0], h.inputs["Absorption Coefficient"])
    t.links.new(h.outputs[0], o.inputs[0])
    c = bpy.data.hair_curves.new(n)
    N, K = X.shape[:2]
    c.add_curves([K] * N)
    c.attributes["position"].data.foreach_set("vector", g2b(X).ravel())
    a = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
    u = np.linspace(0, 1, K)
    for q, e, punta in ((M, "melanin", f("punta", 0.24 if V4 and n in ("barba2", "pelo") else 0.10)), (J, "redness", 0.0)):     # la punta, gastada por el sol, es mas clara
        if q is not None:
            (c.attributes.get(e) or c.attributes.new(e, "FLOAT", "POINT")).data.foreach_set("value", (q[:, None] * (1 - punta * u[None] ** 2)).astype(np.float32).ravel())
    a.data.foreach_set("value", (R[:, None] * (1 - afina * u[None] ** (1.6 if n in ("pestana", "ceja", "barba", "barba2") else 3))).astype(np.float32).ravel())
    c.materials.append(m)
    ob = bpy.data.objects.new(n, c)
    sc.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ ropa
def ropa():
    m, t, o = material("tela")
    L = t.links.new
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    im = imagen(t, "kit_color.png", True)
    base = im.outputs[0]
    poner(p, Roughness=0.72, Sheen_Weight=0.25, Sheen_Roughness=0.4, IOR=1.45, Subsurface_Weight=0.25, Subsurface_Scale=0.0015)
    tc = nodo(t, "ShaderNodeTexCoord")
    es = nodo(t, "ShaderNodeVectorMath", operation="SCALE")
    es.inputs["Scale"].default_value = 1 / f("punto_mm", 14.0) * 1000
    L(tc.outputs["Object"], es.inputs[0])
    x = imagen(t, "tela_punto.png", caja=0.15, vec=es.outputs[0])
    bu = nodo(t, "ShaderNodeBump")
    poner(bu, Strength=1.0, Distance=f("punto_alto", 0.00055))
    L(x.outputs[0], bu.inputs["Height"])
    L(bu.outputs[0], p.inputs["Normal"])
    if CLIMA == "lluvia":                        # tela mojada a manchones: mas oscura y con brillo de agua
        mj = nodo(t, "ShaderNodeTexNoise")
        poner(mj, Scale=16.0, Detail=5.0, Roughness=0.6)
        L(tc.outputs["Object"], mj.inputs["Vector"])
        w = cuenta(t, "MULTIPLY_ADD", mj.outputs[0], 5.0, -2.1, tope=True)
        os_ = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        L(w, os_.inputs[0])
        L(base, os_.inputs[6])
        os_.inputs[7].default_value = (0.62, 0.62, 0.62, 1)
        base = os_.outputs[2]
        L(cuenta(t, "MULTIPLY", w, 0.35), p.inputs["Coat Weight"])
        poner(p, Coat_Roughness=0.35)
    L(base, p.inputs["Base Color"])
    tl = nodo(t, "ShaderNodeBsdfTranslucent")
    L(base, tl.inputs["Color"])
    mt = nodo(t, "ShaderNodeMixShader")
    mt.inputs[0].default_value = f("tela_luz", 0.22)
    L(p.outputs[0], mt.inputs[1])
    L(tl.outputs[0], mt.inputs[2])
    L(mt.outputs[0], o.inputs[0])
    sim = os.path.join(D, A.get("tela", "ropa_sim.npz"))
    if os.path.exists(sim) and A.get("ropa", "sim") != "quieta":
        z = np.load(sim)
        malla("ropa", z["V"], z["F"], z["U"], z["N"], m)
        return
    for n in ("remera", "manga", "cuello"):
        malla(n, Z[n + "_V"], Z[n + "_F"], Z[n + "_U"], Z[n + "_N"], m)


# ------------------------------------------------------------------ cancha, tribuna y cielo
def disco(n, r0, r1, z0, z1, m, seg=256):
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = np.r_[np.stack([r0 * np.sin(a), np.full(seg, z0), r0 * np.cos(a)], -1), np.stack([r1 * np.sin(a), np.full(seg, z1), r1 * np.cos(a)], -1)]
    i = np.arange(seg)
    j = (i + 1) % seg
    F = np.r_[np.stack([i, i + seg, j + seg], -1), np.stack([i, j + seg, j], -1)]
    U = np.r_[np.stack([i / seg, i * 0], -1), np.stack([i / seg, i * 0 + 1], -1)]
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return malla(n, P, F, U, N, m)


def lugar():
    m, t, o = material("pasto")
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    no = nodo(t, "ShaderNodeTexNoise")
    poner(no, Scale=1.4, Detail=8.0)
    tc = nodo(t, "ShaderNodeTexCoord")
    t.links.new(tc.outputs["Object"], no.inputs["Vector"])
    cr = nodo(t, "ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.052, 0.080, 0.032, 1)
    cr.color_ramp.elements[1].color = (0.088, 0.125, 0.052, 1)
    t.links.new(no.outputs[0], cr.inputs[0])
    t.links.new(cr.outputs[0], p.inputs["Base Color"])
    poner(p, Roughness=0.8)
    t.links.new(p.outputs[0], o.inputs[0])
    disco("cancha", 0.0, 75.0, 0.0, 0.0, m)
    m, t, o = material("tribuna")            # publico: manchas de color del tamano de una persona, con pasillos y sombra del techo
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    tc = nodo(t, "ShaderNodeTexCoord")
    v = nodo(t, "ShaderNodeTexVoronoi")
    poner(v, Scale=f("publico", 3.6))
    t.links.new(tc.outputs["Object"], v.inputs["Vector"])
    cr = nodo(t, "ShaderNodeValToRGB")
    cr.color_ramp.interpolation = "CONSTANT"
    e = cr.color_ramp.elements
    e[0].color = (0.30, 0.31, 0.32, 1)
    e[1].position, e[1].color = 0.20, (0.09, 0.19, 0.32, 1)
    for x, c in ((0.36, (0.02, 0.025, 0.04, 1)), (0.56, (0.20, 0.12, 0.08, 1)), (0.68, (0.04, 0.035, 0.03, 1)), (0.86, (0.16, 0.05, 0.04, 1)), (0.91, (0.22, 0.20, 0.16, 1))):
        q = e.new(x)
        q.color = c
    t.links.new(separar(t, v.outputs["Color"])[0], cr.inputs[0])
    t.links.new(cr.outputs[0], p.inputs["Base Color"])
    poner(p, Roughness=0.9)
    t.links.new(p.outputs[0], o.inputs[0])
    disco("tribuna", 62.0, 100.0, 1.6, 30.0, m)
    m, t, o = material("cartel")
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (0.10, 0.20, 0.42, 1)
    t.links.new(p.outputs[0], o.inputs[0])
    disco("cartel", 60.0, 60.0, 0.0, 1.0, m)
    m, t, o = material("techo")
    p = nodo(t, "ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (0.55, 0.55, 0.55, 1)
    t.links.new(p.outputs[0], o.inputs[0])
    disco("techo", 78.0, 108.0, 37.0, 40.0, m)


def cielo():
    w = bpy.data.worlds.new("cielo")
    sc.world = w
    w.use_nodes = True
    t = w.node_tree
    k = t.nodes.new("ShaderNodeTexSky")
    try:
        k.sky_type = "NISHITA"                  # Blender 4.5
    except TypeError:
        k.sky_type = "SINGLE_SCATTERING"        # el mismo cielo con el nombre de Blender 5
    k.sun_disc = False
    k.altitude = 20
    k.air_density, k.ozone_density = 1.0, 1.0
    setattr(k, "dust_density" if hasattr(k, "dust_density") else "aerosol_density", 1.4)
    b = next(n for n in t.nodes if n.type == "BACKGROUND")
    g = t.nodes.new("ShaderNodeMix")            # cielo cubierto: blanco parejo, un poco mas claro arriba
    g.name = "gris"
    g.data_type = "RGBA"
    g.inputs[0].default_value = 0.0
    tc = t.nodes.new("ShaderNodeTexCoord")
    s3 = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(tc.outputs["Generated"], s3.inputs[0])
    cr = t.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (0.36, 0.38, 0.41, 1)
    cr.color_ramp.elements[1].color = (1.0, 1.02, 1.06, 1)
    t.links.new(s3.outputs[2], cr.inputs[0])
    t.links.new(k.outputs[0], g.inputs[6])
    t.links.new(cr.outputs[0], g.inputs[7])
    e = t.nodes.new("ShaderNodeTexEnvironment")  # luz medida en una cancha de verdad (luz_estadio.py): cielo, tribunas y rebote del pasto con sus colores
    e.name, e.interpolation = "estadio", "Cubic"
    ma = t.nodes.new("ShaderNodeMapping")
    ma.name = "giro"
    t.links.new(tc.outputs["Generated"], ma.inputs[0])
    t.links.new(ma.outputs[0], e.inputs[0])
    g2 = t.nodes.new("ShaderNodeMix")
    g2.name, g2.data_type = "real", "RGBA"
    g2.inputs[0].default_value = 0.0
    t.links.new(g.outputs[2], g2.inputs[6])
    # fondo que ve la camara: la misma captura, girada hacia una tribuna que quede bien y abierta 3 veces (a 7 m con teleobjetivo entraban 5 grados y salia un gris liso). No cambia la luz
    vm = [t.nodes.new("ShaderNodeVectorMath") for _ in range(3)]
    for v_, op, no_ in zip(vm, ("SUBTRACT", "SCALE", "ADD"), ("eje1", "abrir", "eje2")):
        v_.operation, v_.name = op, no_
    vm[1].inputs["Scale"].default_value = 3.0
    t.links.new(tc.outputs["Generated"], vm[0].inputs[0])
    t.links.new(vm[0].outputs[0], vm[1].inputs[0])
    t.links.new(vm[1].outputs[0], vm[2].inputs[0])
    m2 = t.nodes.new("ShaderNodeMapping")
    m2.name = "giro2"
    t.links.new(vm[2].outputs[0], m2.inputs[0])
    e2 = t.nodes.new("ShaderNodeTexEnvironment")
    e2.name, e2.interpolation = "estadio2", "Cubic"
    t.links.new(m2.outputs[0], e2.inputs[0])
    os_ = t.nodes.new("ShaderNodeVectorMath")
    os_.operation, os_.name = "SCALE", "fondo_luz"
    t.links.new(e2.outputs[0], os_.inputs[0])
    lp = t.nodes.new("ShaderNodeLightPath")
    g3 = t.nodes.new("ShaderNodeMix")
    g3.data_type = "RGBA"
    t.links.new(lp.outputs["Is Camera Ray"], g3.inputs[0])
    t.links.new(e.outputs[0], g3.inputs[6])
    t.links.new(os_.outputs[0], g3.inputs[7])
    t.links.new(g3.outputs[2], g2.inputs[7])
    t.links.new(g2.outputs[2], b.inputs[0])
    s = bpy.data.lights.new("sol", "SUN")
    s.angle = math.radians(0.53)
    s.color = (1.0, 0.945, 0.87)
    s.energy = math.pi          # un papel blanco al sol = 1.0
    if A.get("caustica", "1") == "1":
        s.cycles.is_caustics_light = True          # solo cuenta para la cornea sobre el iris (ojos())
    so = bpy.data.objects.new("sol", s)
    sc.collection.objects.link(so)
    return k, b, so


def placa():
    pr = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            pr.compute_device_type = tipo
        except TypeError:
            continue
        pr.refresh_devices()
        dv = [d for d in pr.devices if d.type == tipo]
        if dv:
            for d in pr.devices:
                d.use = d.type == tipo or (d.type == "CPU" and A.get("cpu", "1") == "1")
            sc.cycles.device = "GPU"
            print("PLACA", tipo, [d.name for d in pr.devices if d.use])
            return
    print("PLACA ninguna: solo procesador")


t0 = time.time()
sc.render.engine = "CYCLES"
placa()
if A.get("boca"):
    import dientes as di
    from mathutils.kdtree import KDTree

    ABRE = f("abre", 0.0 if ENOJO else 2.7)
    v0 = gc.boca_sana(dict(np.load(os.path.join(D, "messi.npz")))["piel_V"], Z["piel_F"])
    PARCHE = ICT = None
    if ENOJO:
        dv = di.sonrisa(v0, Z["piel_F"], ABRE, f("risa", 1.75), ENOJO)
    elif A.get("boca") != "v10":               # version 11: la sonrisa, los labios y los dientes salen de caras escaneadas (ICT-FaceKit) ajustadas a la de Messi: sonrisa_ict.py
        import sonrisa_ict as si

        ICT = si.Ict(D)
        PESOS_ICT = {k_: x_ * f("risa_ict", 1.0) for k_, x_ in si.SONRISA.items()}
        dg_ = ICT.mezcla(PESOS_ICT)
        dv = ICT.alisar(v0, Z["piel_F"], ICT.mover(v0, dg_)) * (1 - gc.parpados(v0))[:, None]      # los parpados los mueve gesto_cuello, girando sobre el ojo
        PARCHE = si.armar(v0, Z["piel_F"], Z["piel_U"], Z["piel_N"], ICT, dg_, dv=dv)
        dv = dv.astype(np.float32)
    else:                                      # version 10: la boca del juego se recorta y se modela una nueva (boca_nueva.py)
        import boca_nueva as bn

        campo_, leer_, _ = bn.piel_que_sigue(v0, Z["piel_F"], ABRE, f("risa", 1.75))
        PARCHE = bn.armar(v0, Z["piel_F"], Z["piel_U"], Z["piel_N"], campo_, f("abertura", 0.0160))
        dv = leer_()
    raiz_, dr_ = Z["piel_V"], dv               # donde nace cada pelo y cuanto se corre
    if PARCHE:
        viejos_ = np.unique(Z["piel_F"][PARCHE["queda"]])
        el_ = PARCHE["fila"] < PARCHE["filas"]
        cam_ = gc.campo(PARCHE["V0"], f("cuello", 0.55), f("gesto", 1.0), CE)                  # el mismo gesto que ya lleva la cara
        w_ = (1 - PARCHE["fila"] / 8.0).clip(0, 1)[:, None]                                     # en el contorno coincide justo con la piel de al lado
        c_ = PARCHE["contorno"]
        col_ = np.tile(np.arange(PARCHE["n"]), PARCHE["fila"].max() + 1)
        cam_ = cam_ + ((Z["piel_V"] - v0)[c_] - cam_[: PARCHE["n"]])[col_] * w_
        PARCHE["V1"] = (PARCHE["V1"] + cam_).astype(np.float32)
        PARCHE["V1"][: PARCHE["n"]] = (Z["piel_V"] + dv)[c_]
        raiz_ = np.concatenate([Z["piel_V"][viejos_], (PARCHE["V0"] + cam_)[el_]])
        dr_ = np.concatenate([dv[viejos_], PARCHE["V1"][el_] - (PARCHE["V0"] + cam_)[el_]])
    kd_ = KDTree(len(raiz_))
    for i_, q_ in enumerate(raiz_):
        kd_.insert(q_, i_)
    kd_.balance()
    for n in ("barba", "barba2", "nuca", "ceja", "pestana", "pelusa"):         # cada pelo se mueve con la piel donde nace
        if n + "_X" in Z:
            k_ = np.array([[q_[1] for q_ in kd_.find_n(x_, 3)] for x_ in Z[n + "_X"][:, 0]])
            Z[n + "_X"] = Z[n + "_X"] + dr_[k_].mean(1)[:, None]
    GESTO = GESTO + dv
    v1 = Z["piel_V"] + dv
    Z["piel_N"] = gc.normales(Z["piel_V"], Z["piel_F"], v1, Z["piel_N"])
    CARA_ENTERA = Z["piel_F"]                                                  # el forro de la boca sale del agujero original
    if di.CORTE is not None:
        Z["piel_F"] = Z["piel_F"][~di.CORTE]
    Z["piel_V"] = v1
    if PARCHE:                                 # se suma el parche a la malla de la cara: una sola piel, con el mismo material
        nv_, no_ = len(v1), Z["piel_N"][c_]
        q_ = PARCHE["fila"]
        h_ = (1 - q_ / 4.0).clip(0, 1)[:, None]
        n1_ = di.normales(PARCHE["V1"].astype(np.float64), PARCHE["F"])
        n1_ = n1_ * np.sign((n1_ * PARCHE["N1"]).sum())
        n1_ = n1_ * (1 - h_) + no_[col_] * h_
        n1_ /= np.maximum(np.linalg.norm(n1_, axis=1, keepdims=True), 1e-9)
        cer_ = KDTree(len(viejos_))
        for i_, j_ in enumerate(viejos_):
            cer_.insert(v0[j_], int(j_))
        cer_.balance()
        kd2 = KDTree(nv_)
        for i_, x_ in enumerate(v0):
            kd2.insert(x_, i_)
        kd2.balance()
        ve_ = np.array([kd2.find(x_)[1] for x_ in PARCHE["V0"]])                              # de que punto de la piel vieja hereda los datos
        de_ = (el_ * 1.0) * (1 - ((q_ - PARCHE["filas"] + 4) / 4.0).clip(0, 1))              # el labio no lleva sombra de barba
        SOMBRA = np.concatenate([SOMBRA, SOMBRA[ve_] * de_]).astype(np.float32)
        SOMBRA_CEJA = np.concatenate([SOMBRA_CEJA, 0 * de_]).astype(np.float32)
        UV_CEJA = np.concatenate([UV_CEJA, UV_CEJA[ve_]]).astype(np.float32)
        POROS_NARIZ = np.concatenate([POROS_NARIZ, 0 * de_]).astype(np.float32)
        GESTO = np.concatenate([GESTO, (PARCHE["V1"] - PARCHE["V0"]).astype(np.float32)])
        PARCHE["F_vieja"] = Z["piel_F"]
        Z["piel_F"] = np.concatenate([Z["piel_F"][PARCHE["queda"]], PARCHE["F"] + nv_]).astype(np.int32)
        PARCHE["N_vieja"], PARCHE["U_vieja"], PARCHE["v0"] = Z["piel_N"], Z["piel_U"], v0
        Z["piel_V"] = np.concatenate([v1, PARCHE["V1"]]).astype(np.float32)
        Z["piel_U"] = np.concatenate([Z["piel_U"], PARCHE["U"]]).astype(np.float32)
        Z["piel_N"] = np.concatenate([Z["piel_N"], n1_]).astype(np.float32)

    def esmalte():
        """diente: dentina amarillenta en el cuello, esmalte que deja pasar la luz y tira a gris azulado en el borde; ondas finisimas (periquimatas) y saliva"""
        m, t, o = material("esmalte")
        L = t.links.new
        p = nodo(t, "ShaderNodeBsdfPrincipled")
        p.subsurface_method = "RANDOM_WALK"
        uv = separar(t, nodo(t, "ShaderNodeUVMap").outputs[0])
        no = nodo(t, "ShaderNodeTexNoise")
        poner(no, Scale=260.0, Detail=4.0)
        tc = nodo(t, "ShaderNodeTexCoord").outputs["Object"]
        L(tc, no.inputs["Vector"])
        cr = nodo(t, "ShaderNodeValToRGB")
        e = cr.color_ramp.elements
        e[0].position, e[0].color = 0.0, (0.74, 0.55, 0.42, 1)
        e[1].position, e[1].color = 1.0, (0.56, 0.545, 0.52, 1)
        for po_, co_ in ((0.28, (0.88, 0.73, 0.56, 1)), (0.62, (0.92, 0.80, 0.64, 1)), (0.86, (0.82, 0.74, 0.63, 1))):
            q = e.new(po_)
            q.color = co_
        L(cuenta(t, "ADD", uv[0], cuenta(t, "MULTIPLY_ADD", no.outputs[0], 0.16, -0.08)), cr.inputs[0])
        hs = nodo(t, "ShaderNodeHueSaturation")
        L(cr.outputs[0], hs.inputs["Color"])
        L(cuenta(t, "MULTIPLY_ADD", uv[1], 0.16, 0.72), hs.inputs["Value"])
        L(cuenta(t, "MULTIPLY_ADD", uv[1], -0.25, 1.12), hs.inputs["Saturation"])
        L(hs.outputs[0], p.inputs["Base Color"])
        p.inputs["Subsurface Radius"].default_value = (1.0, 0.80, 0.62)
        poner(p, Subsurface_Weight=1.0, Subsurface_Scale=0.0011, IOR=1.62, Roughness=0.32, Coat_Weight=1.0, Coat_Roughness=0.11, Coat_IOR=1.34)
        wa = nodo(t, "ShaderNodeTexWave")
        wa.bands_direction = "Z"
        poner(wa, Scale=900.0, Distortion=3.0, Detail=2.0)
        L(tc, wa.inputs["Vector"])
        n2 = nodo(t, "ShaderNodeTexNoise")
        poner(n2, Scale=700.0, Detail=3.0)
        L(tc, n2.inputs["Vector"])
        bu = nodo(t, "ShaderNodeBump")
        poner(bu, Strength=1.0, Distance=1.0)
        L(cuenta(t, "ADD", cuenta(t, "MULTIPLY", wa.outputs[1], 1.5e-6), cuenta(t, "MULTIPLY", n2.outputs[0], 5e-5)), bu.inputs["Height"])
        L(bu.outputs[0], p.inputs["Normal"])
        L(bu.outputs[0], p.inputs["Coat Normal"])
        L(p.outputs[0], o.inputs[0])
        return m

    def mucosa(n, a, b, sss, esc_, prof, brillo, lengua=None):
        m, t, o = material(n)
        L = t.links.new
        p = nodo(t, "ShaderNodeBsdfPrincipled")
        p.subsurface_method = "RANDOM_WALK"
        tc = nodo(t, "ShaderNodeTexCoord").outputs["Object"]
        n1, n2 = nodo(t, "ShaderNodeTexNoise"), nodo(t, "ShaderNodeTexNoise")
        poner(n1, Scale=190.0, Detail=5.0)
        poner(n2, Scale=esc_, Detail=3.0)
        L(tc, n1.inputs["Vector"])
        L(tc, n2.inputs["Vector"])
        mx = nodo(t, "ShaderNodeMix", data_type="RGBA")
        L(cuenta(t, "MULTIPLY_ADD", n1.outputs[0], 2.2, -0.6, tope=True), mx.inputs[0])
        mx.inputs[6].default_value, mx.inputs[7].default_value = a + (1,), b + (1,)
        if lengua:                            # la lengua viene en la misma malla que las encias: su peso va en el UV y aca toma su color, mas claro y rosado
            ml = nodo(t, "ShaderNodeMix", data_type="RGBA")
            L(separar(t, nodo(t, "ShaderNodeUVMap").outputs[0])[0], ml.inputs[0])
            L(mx.outputs[2], ml.inputs[6])
            ml.inputs[7].default_value = lengua + (1,)
            L(ml.outputs[2], p.inputs["Base Color"])
        else:
            L(mx.outputs[2], p.inputs["Base Color"])
        p.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.25)
        poner(p, Subsurface_Weight=sss, Subsurface_Scale=0.0016, Roughness=0.45, Coat_Weight=1.0, Coat_Roughness=brillo, Coat_IOR=1.34)
        bu = nodo(t, "ShaderNodeBump")
        poner(bu, Strength=1.0, Distance=prof)
        L(n2.outputs[0], bu.inputs["Height"])
        L(bu.outputs[0], p.inputs["Normal"])
        L(bu.outputs[0], p.inputs["Coat Normal"])
        L(p.outputs[0], o.inputs[0])
        return m

    def esmalte_ict():
        """diente de la version 11. 25/12, Agustin sobre la prueba 2: "los dientes no parecen dientes", "tienen mas roughness", "se ven todos muy perfectos". Eran marfil liso y
        parejo con barniz encima: porcelana. Ahora: dentina marfil debajo (en su foto el diente da 0.51, 0.36, 0.26 en lineal: marfil calido, ni blanco ni amarillo), cuello mas
        oscuro, borde que deja pasar la luz, un tono por pieza, esmalte con rugosidad 0.30 y relieve fino (lobulos a lo largo y lineas de crecimiento a lo ancho, decimas de
        micra), y la saliva como capa pareja pero no espejo"""
        m, t, o = material("esmalte_ict")
        L = t.links.new
        p = nodo(t, "ShaderNodeBsdfPrincipled")
        p.subsurface_method = "RANDOM_WALK"
        uv = separar(t, nodo(t, "ShaderNodeUVMap").outputs[0])
        cr = nodo(t, "ShaderNodeValToRGB")
        e = cr.color_ramp.elements
        e[0].position, e[0].color = 0.0, (0.64, 0.40, 0.20, 1)                                # cuello: mas oscuro y amarillo, se ve la dentina
        e[1].position, e[1].color = 1.0, (0.60, 0.60, 0.60, 1)                                # el ultimo milimetro no tiene dentina detras: gris, deja pasar la luz
        for po_, co_ in ((0.20, (0.80, 0.60, 0.38, 1)), (0.55, (0.86, 0.68, 0.47, 1)), (0.84, (0.84, 0.69, 0.50, 1)), (0.94, (0.74, 0.66, 0.55, 1))):
            q = e.new(po_)
            q.color = co_
        L(uv[0], cr.inputs[0])
        tc = nodo(t, "ShaderNodeTexCoord").outputs["Object"]
        ma1, ma2 = nodo(t, "ShaderNodeMapping"), nodo(t, "ShaderNodeMapping")
        ma1.inputs["Scale"].default_value = (2600.0, 2600.0, 260.0)                           # lobulos: vetas a lo largo del diente (en Blender el alto es Z)
        ma2.inputs["Scale"].default_value = (500.0, 500.0, 9000.0)                            # lineas de crecimiento: a lo ancho, muy finas
        L(tc, ma1.inputs["Vector"])
        L(tc, ma2.inputs["Vector"])
        n1, n2, n3 = nodo(t, "ShaderNodeTexNoise"), nodo(t, "ShaderNodeTexNoise"), nodo(t, "ShaderNodeTexNoise")
        poner(n1, Scale=1.0, Detail=2.0)
        poner(n2, Scale=1.0, Detail=1.0)
        poner(n3, Scale=5200.0, Detail=3.0)
        L(ma1.outputs[0], n1.inputs["Vector"])
        L(ma2.outputs[0], n2.inputs["Vector"])
        L(tc, n3.inputs["Vector"])
        hs = nodo(t, "ShaderNodeHueSaturation")
        L(cr.outputs[0], hs.inputs["Color"])
        # un tono por pieza (uv[1]) y una mancha suave dentro de cada una: ninguna es de un solo color
        L(cuenta(t, "ADD", cuenta(t, "MULTIPLY_ADD", uv[1], 0.20, 0.70), cuenta(t, "MULTIPLY_ADD", n1.outputs[0], 0.10, -0.05)), hs.inputs["Value"])
        L(cuenta(t, "MULTIPLY_ADD", uv[1], -0.40, 1.34), hs.inputs["Saturation"])
        L(hs.outputs[0], p.inputs["Base Color"])
        p.inputs["Subsurface Radius"].default_value = (1.0, 0.86, 0.70)
        poner(p, Subsurface_Weight=1.0, Subsurface_Scale=0.0018, IOR=1.62, Roughness=0.30, Coat_Weight=0.55, Coat_Roughness=0.14, Coat_IOR=1.34)
        L(cuenta(t, "MULTIPLY_ADD", n3.outputs[0], 0.16, 0.22), p.inputs["Roughness"])
        bu = nodo(t, "ShaderNodeBump")
        poner(bu, Strength=1.0, Distance=f("diente_relieve", 0.000030))
        L(cuenta(t, "ADD", cuenta(t, "ADD", n1.outputs[0], cuenta(t, "MULTIPLY", n2.outputs[0], 0.35)), cuenta(t, "MULTIPLY", n3.outputs[0], 0.25)), bu.inputs["Height"])
        L(bu.outputs[0], p.inputs["Normal"])
        L(p.outputs[0], o.inputs[0])
        return m

    es_ = esmalte_ict() if ICT else esmalte()
    en_ = mucosa("encia", (0.56, 0.24, 0.22), (0.66, 0.33, 0.30), 0.8, 1500.0, 0.00016, 0.10, lengua=(0.70, 0.34, 0.33)) if ICT else mucosa("encia", (0.58, 0.29, 0.26), (0.66, 0.39, 0.35), 0.0, 1500.0, 0.00012, 0.13)
    if ICT:
        for n_, p_, f_, u_ in ICT.piezas(PESOS_ICT):
            p_ = p_.astype(np.float32)
            malla("encia_ict" if n_ == "encia" else "diente_" + n_, p_, f_, u_, di.normales(p_.astype(np.float64), f_), en_ if n_ == "encia" else es_)
    for la_, args in () if ICT else ((1, (0.1612, 30.2, 42, 1.6335, 2.4)), (-1, (0.1583, 25.5, 42, 1.6312, -2.2))) if ENOJO else ((1, (0.1625, 30.2, 42, 1.6320, 2.4)), (-1, (0.1595, 26.5, 42, 1.6335, 2.6))):
        ds_, ge_ = di.dentadura(la_, *args)
        mu_ = (lambda x: di.girar(x, ABRE).astype(np.float32)) if la_ < 0 else (lambda x: x)
        for i_, (p_, f_, u_) in enumerate(ds_):
            malla("diente%d_%d" % (la_, i_), mu_(p_), f_, u_, di.normales(mu_(p_).astype(np.float64), f_), es_)
        malla("encia%d" % la_, mu_(ge_[0]), ge_[1], ge_[2], di.normales(mu_(ge_[0]).astype(np.float64), ge_[1]), en_)
    if not ICT:                               # la del ICT viene con las encias
        p_, f_, u_ = di.bulto((0.0008, 1.6215 if ENOJO else 1.6240, 0.1290), (0.0225, 0.0085 if ENOJO else 0.0100, 0.0270))
        p_[:, 1] -= 0.0022 * np.exp(-((p_[:, 0] / 0.0035) ** 2)) * (p_[:, 1] > 1.6215)      # surco del medio de la lengua
        p_ = di.girar(p_, ABRE).astype(np.float32)
        malla("lengua", p_, f_, u_, di.normales(p_.astype(np.float64), f_), mucosa("lengua", (0.55, 0.23, 0.21), (0.66, 0.36, 0.33), 1.0, 1100.0, 0.00045, 0.16))
    if ENOJO:                                 # la boca nueva ya trae su forro
        p_, f_, u_ = di.saco(Z["piel_V"], CARA_ENTERA)
        malla("fondo_boca", p_, f_, u_, di.normales(p_.astype(np.float64), f_), mucosa("paladar", (0.42, 0.13, 0.12), (0.52, 0.21, 0.19), 0.0, 700.0, 0.0002, 0.20))
ob = malla("piel", Z["piel_V"], Z["piel_F"], Z["piel_U"], Z["piel_N"], piel())
if A.get("arcilla") == "1":                  # para mirar el modelo solo: gris parejo, sin pelo ni textura
    ma_, ta_, oa_ = material("arcilla")
    pa_ = nodo(ta_, "ShaderNodeBsdfPrincipled")
    poner(pa_, Roughness=0.55)
    pa_.inputs["Base Color"].default_value = (0.42, 0.37, 0.34, 1)
    ta_.links.new(pa_.outputs[0], oa_.inputs[0])
    ob.data.materials[0] = ma_
if LABIOS:
    labios_nuevos(ob, None if globals().get("PARCHE") else gc.boca_sana(dict(np.load(os.path.join(D, "messi.npz")))["piel_V"], Z["piel_F"]))
if V4:
    from mathutils.kdtree import KDTree

    x_ = np.concatenate([Z["pelo_X"][:, 0], Z["nuca_X"][:, 0]])
    kd_ = KDTree(len(x_))
    for i_, q_ in enumerate(x_):
        kd_.insert(q_, i_)
    kd_.balance()
    d_ = np.zeros(len(Z["piel_V"]), np.float32)
    for i_ in np.flatnonzero(Z["piel_V"][:, 1] > 1.60):
        d_[i_] = kd_.find_n(Z["piel_V"][i_], 6)[-1][2]                # distancia a la sexta raiz: poca = zona con pelo
    ra_ = 0.85 * np.clip((0.0034 - d_) / 0.0024, 0, 1) * (Z["piel_V"][:, 1] > 1.60)
    e_ = np.concatenate([Z["piel_F"][:, [0, 1]], Z["piel_F"][:, [1, 2]], Z["piel_F"][:, [2, 0]]])
    n_ = np.maximum(np.bincount(e_.ravel(), minlength=len(ra_)), 1)
    for _ in range(14):                       # se pierde de a poco: con el corte directo se veian escalones en la sien
        ra_ = 0.4 * ra_ + 0.6 * (np.bincount(e_[:, 0], ra_[e_[:, 1]], len(ra_)) + np.bincount(e_[:, 1], ra_[e_[:, 0]], len(ra_))) / n_
    y_ = Z["piel_V"]          # en el nacimiento de la frente el cuero se ve claro entre los pelos: pintado oscuro parecia una vincha
    ra_ = ra_ * np.where(y_[:, 2] > 0.108, np.interp(y_[:, 1], (1.776, 1.788), (0.40, 1.0)), 1.0)
    ob.data.attributes.new("raices", "FLOAT", "POINT").data.foreach_set("value", ra_.astype(np.float32))
    ob.data.attributes.new("nariz", "FLOAT", "POINT").data.foreach_set("value", POROS_NARIZ)
    q_ = Z["piel_V"].astype(np.float64)
    ax_ = np.abs(q_[:, 0])
    b_ = lambda c, r, x=ax_: np.exp(-(((np.stack([x, q_[:, 1], q_[:, 2]], 1) - np.array(c)) / np.array(r)) ** 2).sum(1))  # noqa: E731
    gr_ = np.max([b_((0.0, 1.742, 0.150), (0.036, 0.020, 0.04)), b_((0.0, 1.688, 0.175), (0.0085, 0.026, 0.05)), b_((0.0, 1.668, 0.185), (0.016, 0.010, 0.03)),
                  0.70 * b_((0.0, 1.600, 0.155), (0.018, 0.012, 0.03)), 0.62 * b_((0.041, 1.686, 0.138), (0.013, 0.009, 0.03)), 0.55 * b_((0.030, 1.712, 0.150), (0.016, 0.006, 0.03))], 0)
    rj_ = np.max([b_((0.0, 1.668, 0.185), (0.020, 0.012, 0.03)), 0.85 * b_((0.040, 1.668, 0.140), (0.017, 0.016, 0.03)), 0.4 * b_((0.0, 1.605, 0.155), (0.020, 0.012, 0.03))], 0)
    lib_ = np.ones(len(q_))
    if globals().get("PARCHE"):
        lib_[-len(PARCHE["fila"]):] = (PARCHE["fila"] < PARCHE["filas"] - 3) * 1.0
    else:
        lib_ = 1 - np.clip(1.6 - np.hypot(q_[:, 0] / 0.030, (q_[:, 1] - 1.6330) / 0.0105) * 1.1, 0, 1)
    vie_ = np.ones(len(q_))
    if globals().get("PARCHE"):
        vie_[-len(PARCHE["fila"]):] = np.clip(1 - PARCHE["fila"] / 6.0, 0, 1)
    for n_, v_ in (("cara_vieja", vie_), ("grasa", gr_), ("zona_roja", rj_), ("zona_amarilla", b_((0.0, 1.750, 0.150), (0.055, 0.026, 0.06))), ("piel_libre", lib_),
                   ("ojera", np.maximum(b_((0.0300, 1.6945, 0.150), (0.0185, 0.0080, 0.02)), 0.6 * b_((0.0190, 1.7000, 0.150), (0.0060, 0.0080, 0.02))))):
        ob.data.attributes.new(n_, "FLOAT", "POINT").data.foreach_set("value", v_.astype(np.float32))
    q_ = Z["piel_V"]          # oreja: en sus fotos es 1.35 veces mas roja que la mejilla (poca grasa y mucha sangre)
    ob.data.attributes.new("oreja", "FLOAT", "POINT").data.foreach_set("value", (np.clip((np.abs(q_[:, 0]) - 0.068) / 0.010, 0, 1) * np.clip((q_[:, 1] - 1.640) / 0.010, 0, 1)
        * np.clip((1.750 - q_[:, 1]) / 0.010, 0, 1) * np.clip((0.092 - q_[:, 2]) / 0.012, 0, 1)).astype(np.float32))
    ob.data.attributes.new("sombra_barba", "FLOAT", "POINT").data.foreach_set("value", SOMBRA.clip(0, 1))
    ob.data.attributes.new("sombra_ceja", "FLOAT", "POINT").data.foreach_set("value", SOMBRA_CEJA.clip(0, 1))
    ob.data.attributes.new("uv_ceja", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", UV_CEJA.ravel())
borde_parpado(ob)
if A.get("lagrima", "1") == "1":          # lagrima=0 y lagrimal=0: para revisar que pieza da un brillo raro en la esquina del ojo
    malla("lagrima", Z["lagrima_V"], Z["lagrima_F"], Z["lagrima_U"], Z["lagrima_N"], agua())
ojos()
if A.get("lagrimal", "1") == "1":
    lagrimal()
if A.get("pelo", "1") == "1":
    mo = CLIMA == "lluvia"
    for n in ("pelo", "nuca"):
        pelo(n, f("mel_pelo", 0.80 if mo else 0.76), f("rojo", 0.14), rug=0.15 if mo else 0.20, var=0.30)
    pelo("barba", f("mel_barba", 0.70), f("rojo_barba", 0.36), rug=0.36, var=0.45, afina=0.85)
    if V4:
        pelo("barba2", 0.6, 0.5, rug=0.21, var=0.0, afina=0.55)
    pelo("ceja", f("mel_ceja", 0.50), f("rojo_ceja", 0.05), rug=0.20, var=0.35, afina=0.9)
    pelo("pestana", 0.92, 0.25, afina=0.95)
    pelo("pelusa", 0.10, 0.40, rug=0.35, afina=0.6)
if CLIMA:
    pv, pf, pn = Z["piel_V"], Z["piel_F"], Z["piel_N"]
    sud = CLIMA == "sudor"
    gm, gt, go = vidrio("gota", 1.333, f("gota_rug", 0.10 if sud else 0.05))      # con 0 el reflejo del sol en una gota de 1 mm mide micras: el limpiador lo borraba y no se veia ninguna
    # una gota de verdad es una lente: del lado del sol queda oscura y del otro junta la luz en una medialuna. Cycles no calcula eso sobre piel con SSS: se dibuja en la sombra de la gota
    luz = direccion(*TOMAS[CLIMA]["sol"]) if sud else np.array([0.0, 1.0, 0.3])
    uv_ = separar(gt, nodo(gt, "ShaderNodeUVMap").outputs[0])
    q_ = cuenta(gt, "ADD", cuenta(gt, "POWER", cuenta(gt, "ABSOLUTE", cuenta(gt, "SUBTRACT", uv_[0], 0.28)), 2.0), cuenta(gt, "POWER", cuenta(gt, "ABSOLUTE", uv_[1]), 2.0))
    k_ = cuenta(gt, "MULTIPLY_ADD", cuenta(gt, "EXPONENT", cuenta(gt, "MULTIPLY", q_, -7.0)), 2.0 if sud else 1.2, 0.48 if sud else 0.50)
    cg = nodo(gt, "ShaderNodeCombineColor")
    for c_ in range(3):
        gt.links.new(k_, cg.inputs[c_])
    gt.links.new(cg.outputs[0], next(x for x in gt.nodes if x.type == "BSDF_TRANSPARENT").inputs[0])
    b_ = next(x for x in gt.nodes if x.type == "BSDF_PRINCIPLED")          # el brillo del sol en una gota chica no llega a un pixel: se refuerza
    b_.inputs["Specular IOR Level"].default_value = 1.0
    bri, su_ = nodo(gt, "ShaderNodeBsdfGlossy"), nodo(gt, "ShaderNodeAddShader")
    bri.inputs["Color"].default_value = (0.10, 0.10, 0.10, 1) if sud else (0.062, 0.062, 0.062, 1)        # nublado refleja el cielo entero: con 0.10 eran perlas blancas y con 0.03 no se veian
    bri.inputs["Roughness"].default_value = 0.14
    de_ = b_.outputs[0].links[0].to_socket
    gt.links.new(b_.outputs[0], su_.inputs[0])
    gt.links.new(bri.outputs[0], su_.inputs[1])
    gt.links.new(su_.outputs[0], de_)
    v_, f_, n_, u_ = cl.gotas(pv, pf, pn, OJOS, CLIMA, *((2600, 0.00045, 0.00170) if sud else (2600, 0.00050, 0.0024)), luz)
    malla("gotas", v_, f_, u_, n_, gm)
    v_, f_, n_, u_ = cl.hilos(pv, pn, OJOS, CLIMA, *((26, 0.0010) if sud else (46, 0.0010)), luz)
    malla("hilos", v_, f_, u_, n_, gm)
    if not sud:
        x_, r_ = cl.lluvia(np.array([0.015, 1.665, 0.06]), direccion(24, -1), 1500)
        cu = bpy.data.hair_curves.new("lluvia")
        cu.add_curves([3] * len(x_))
        cu.attributes["position"].data.foreach_set("vector", g2b(x_).ravel())
        (cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")).data.foreach_set("value", np.repeat(r_, 3))
        cu.materials.append(gm)
        sc.collection.objects.link(bpy.data.objects.new("lluvia", cu))
malla("brazos", Z["brazo_V"], Z["brazo_F"], Z["brazo_U"], Z["brazo_N"], piel_brazo())
ropa()
lugar()
LUGAR = [bpy.data.objects[n] for n in ("cancha", "tribuna", "cartel", "techo") if n in bpy.data.objects]
sky, fondo, sol = cielo()
LUZ = json.load(open(os.path.join(D, "luz.json"))) if os.path.exists(os.path.join(D, "luz.json")) and A.get("estadio", "1") == "1" else {}
c = sc.cycles
c.use_adaptive_sampling = True
c.adaptive_threshold = f("ruido", 0.01)
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 16, 6, 6, 16, 32          # con 16 rebotes de brillo el pelo da lo mismo que con 6 (probado a contraluz)
c.sample_clamp_indirect = 8.0
c.caustics_reflective = c.caustics_refractive = False
c.blur_glossy = 0.5
sc.cycles_curves.shape = "THICK"
sc.render.use_persistent_data = True
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = A.get("look", "AgX - Punchy")
except TypeError as e:
    print("look:", e)
sc.render.image_settings.file_format = "PNG"
cam = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.sensor_width = 36.0
cam.data.clip_end = 1000


def medir_cielo():
    """cuanta luz da el cielo solo sobre un papel blanco acostado, para fijar cielo / sol como un dia despejado real (~15 %)"""
    oc = [o for o in sc.objects if o.type not in ("CAMERA",)]
    for o in oc:
        o.hide_render = True
    me = bpy.data.meshes.new("papel")
    me.from_pydata([(-5, -5, 500), (5, -5, 500), (5, 5, 500), (-5, 5, 500)], [], [(0, 1, 2, 3)])
    m, t, o = material("papel")
    b = nodo(t, "ShaderNodeBsdfDiffuse")
    b.inputs[0].default_value = (1, 1, 1, 1)
    t.links.new(b.outputs[0], o.inputs[0])
    me.materials.append(m)
    p = bpy.data.objects.new("papel", me)
    sc.collection.objects.link(p)
    cam.matrix_world = Matrix.Translation((0, 0, 505))
    cam.data.lens = 200
    cam.data.dof.use_dof = False
    sc.render.resolution_x = sc.render.resolution_y = 16
    c.samples, c.use_denoising = 256, False
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.filepath = os.path.join(S, "_cielo.exr")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath, check_existing=False)
    v = np.array(im.pixels[:]).reshape(-1, 4)[:, :3].mean(0)
    bpy.data.images.remove(im)
    bpy.data.objects.remove(p)
    for o in oc:
        o.hide_render = False
    sc.render.image_settings.file_format = "PNG"
    return v


MUNDO, FOCOS = sc.world, []


def vista_tecnica(modo):
    """vistas para revisar (Agustin 24/12 18:59: "podrias agregar vistas de tension. normales y sombras"). normales = relieve con poros y arrugas, visto desde la camara; sombras = todo del
    mismo gris, queda solo la luz; tension = cuanto cambia la superficie contra la cara sin gesto: rojo se estira, azul se junta, gris no cambia"""
    e = np.concatenate([Z["piel_F"][:, [0, 1]], Z["piel_F"][:, [1, 2]], Z["piel_F"][:, [2, 0]]])
    F_ = Z["piel_F"]
    ar = lambda P: np.linalg.norm(np.cross(P[F_[:, 1]] - P[F_[:, 0]], P[F_[:, 2]] - P[F_[:, 0]]), axis=1)  # noqa: E731
    a0, a1 = np.zeros(len(Z["piel_V"])), np.zeros(len(Z["piel_V"]))
    base = Z["piel_V"] - GESTO
    for k in range(3):
        np.add.at(a0, F_[:, k], ar(base.astype(np.float64)))
        np.add.at(a1, F_[:, k], ar(Z["piel_V"].astype(np.float64)))
    te = np.log2(np.maximum(a1, 1e-12) / np.maximum(a0, 1e-12)).clip(-1, 1)
    n_ = np.maximum(np.bincount(e.ravel(), minlength=len(te)), 1)
    for _ in range(4):
        te = 0.5 * te + 0.5 * (np.bincount(e[:, 0], te[e[:, 1]], len(te)) + np.bincount(e[:, 1], te[e[:, 0]], len(te))) / n_
    print("tension: se estira hasta %.0f %%, se junta hasta %.0f %%" % (100 * (2 ** np.percentile(te, 99.8) - 1), 100 * (1 - 2 ** np.percentile(te, 0.2))))
    ob.data.attributes.new("tension", "FLOAT", "POINT").data.foreach_set("value", te.astype(np.float32))
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        t = m.node_tree
        p = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
        o = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if o is None:
            continue
        nr = p.inputs["Normal"].links[0].from_socket if p is not None and p.inputs["Normal"].links else None
        pelo_ = any(n.type == "BSDF_HAIR_PRINCIPLED" for n in t.nodes)
        if modo == "sombras":
            b = nodo(t, "ShaderNodeBsdfDiffuse")
            b.inputs[0].default_value = (0.42, 0.42, 0.42, 1) if not pelo_ else (0.30, 0.30, 0.30, 1)
            if nr:
                t.links.new(nr, b.inputs["Normal"])
            t.links.new(b.outputs[0], o.inputs[0])
            continue
        ge = nodo(t, "ShaderNodeNewGeometry")
        vt = nodo(t, "ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
        t.links.new(nr or ge.outputs["Normal"], vt.inputs[0])
        em = nodo(t, "ShaderNodeEmission")
        if modo == "normales":
            ma = nodo(t, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
            ma.inputs[1].default_value, ma.inputs[2].default_value = (0.5, 0.5, -0.5), (0.5, 0.5, 0.5)
            t.links.new(vt.outputs[0], ma.inputs[0])
            t.links.new(ma.outputs[0], em.inputs[0])
        else:
            sx = nodo(t, "ShaderNodeSeparateXYZ")
            t.links.new(vt.outputs[0], sx.inputs[0])
            luz_ = cuenta(t, "MULTIPLY_ADD", sx.outputs[2], -0.75, 0.25, tope=True)
            cr = nodo(t, "ShaderNodeValToRGB")
            el = cr.color_ramp.elements
            pa_ = ((0.0, (0.01, 0.05, 0.75)), (0.28, (0.05, 0.40, 0.95)), (0.5, (0.42, 0.42, 0.42)), (0.72, (0.98, 0.42, 0.04)), (1.0, (0.80, 0.01, 0.01)))
            for k, (po_, co) in enumerate(pa_):
                q = el[0] if k == 0 else (el[1] if k == 1 else el.new(po_))
                q.position, q.color = po_, co + (1,)
            t.links.new(cuenta(t, "MULTIPLY_ADD", _atributo(t, "tension").outputs["Fac"], 0.5 / 0.45, 0.5, tope=True), cr.inputs[0])
            mx = nodo(t, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
            mx.inputs[0].default_value = 1.0
            t.links.new(cr.outputs[0], mx.inputs[6])
            t.links.new(luz_, mx.inputs[7])
            t.links.new(mx.outputs[2], em.inputs[0])
        t.links.new(em.outputs[0], o.inputs[0])


def estudio(lista, mi):
    """focos cuadrados: (giro, alto, distancia, lado, vatios). El fondo que ve la camara es gris liso y casi no alumbra"""
    w = bpy.data.worlds.get("estudio") or bpy.data.worlds.new("estudio")
    w.use_nodes = True
    t = w.node_tree
    b = next(n for n in t.nodes if n.type == "BACKGROUND")
    lp = t.nodes.new("ShaderNodeLightPath")
    m = t.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.inputs[6].default_value, m.inputs[7].default_value = (0.030, 0.031, 0.033, 1), (0.024, 0.024, 0.024, 1)
    t.links.new(lp.outputs["Is Camera Ray"], m.inputs[0])
    t.links.new(m.outputs[2], b.inputs[0])
    sc.world = w
    for g, a, d, l, v in lista:
        q = bpy.data.lights.new("foco", "AREA")
        q.size, q.energy = l, v
        o = bpy.data.objects.new("foco", q)
        P, M = Vector(g2b(mi + direccion(g, a) * d)), Vector(g2b(mi))
        o.matrix_world = Matrix.Translation(P) @ (P - M).to_track_quat("Z", "Y").to_matrix().to_4x4()
        o.visible_camera = False
        sc.collection.objects.link(o)
        FOCOS.append(o)


if A.get("vista"):
    vista_tecnica(A["vista"])
print("escena lista en %.1f s" % (time.time() - t0))
for nom in A.get("tomas", "retrato").split(","):
    T = TOMAS[nom]
    sc.world = MUNDO
    while FOCOS:
        bpy.data.objects.remove(FOCOS.pop())
    gs, as_ = T["sol"]
    d = Vector(g2b(direccion(gs, as_)))
    sol.rotation_mode = "QUATERNION"
    sol.rotation_quaternion = d.to_track_quat("Z", "Y")
    sky.sun_elevation = math.radians(as_)
    sky.sun_rotation = math.atan2(d.x, d.y)
    sol.data.energy = math.pi * T.get("fuerza", 1.0)
    sol.data.color = T.get("color", (1.0, 0.945, 0.87))
    sc.world.node_tree.nodes["gris"].inputs[0].default_value = T.get("gris", 0.0)
    bpy.data.materials["piel"].node_tree.nodes["sss_escala"].outputs[0].default_value = 0.00367 * f("sss", T.get("sss", 1.0))
    bpy.data.materials["piel"].node_tree.nodes["piel_sat"].inputs["Saturation"].default_value = f("sat", 0.96) * T.get("sat", 1.0)
    bpy.data.materials["piel"].node_tree.nodes["piel_tostado"].inputs[7].default_value = tuple(np.array([0.94, 0.73, 0.63]) ** f("tostado", T.get("tostado", 1.0))) + (1,)
    q = LUZ.get(T.get("luz", ""))
    w_ = sc.world.node_tree.nodes
    w_["real"].inputs[0].default_value = 1.0 if q else 0.0
    for o_ in LUGAR:
        o_.hide_render = bool(q)
    if q:                                 # el sol de la captura queda en la misma direccion que el de la escena; un papel blanco de frente al sol sigue valiendo 1
        w_["estadio"].image = bpy.data.images.load(os.path.join(D, "luz_%s.exr" % T["luz"]), check_existing=True)
        w_["giro"].inputs["Rotation"].default_value = (0, 0, q["azimut"] - math.atan2(d.y, d.x))
        lum = np.array([0.2126, 0.7152, 0.0722])
        if "sol" in q:
            c_ = np.array(q["sol"])
            sol.data.color = tuple(c_ / c_.max() * np.array(T.get("color", (1, 1, 1))))
            esc = math.pi / float(c_ @ lum)
        else:
            esc = math.pi * T.get("cielo", 0.30) / float(np.array(q["cielo"]) @ lum)
        fondo.inputs[1].default_value = esc * T.get("abre", 1.0) * f("cielo_real", 1.0)
        print("luz de", T["luz"], "fuerza %.3f" % fondo.inputs[1].default_value)
    else:
        fondo.inputs[1].default_value = 1.0
        e = medir_cielo()
        fondo.inputs[1].default_value = f("cielo", 0.42) * math.sin(math.radians(as_)) / float(e @ np.array([0.2126, 0.7152, 0.0722]))
        print("cielo sin ajustar", e, "-> fuerza", fondo.inputs[1].default_value)
    dist = f("dist", T.get("dist", 7.0))
    if f("cerca", 0) > 0:                 # recorte de prueba: misma luz y mismo angulo, cuadro mas chico
        T = dict(T, ancho=f("cerca", 0), mira=(f("cx", T["mira"][0]), f("cy", T["mira"][1]), T["mira"][2]))
    mi = np.array(T["mira"])
    po = mi + direccion(T["giro"], T["alto"]) * dist
    P, M = Vector(g2b(po)), Vector(g2b(mi))
    cam.matrix_world = Matrix.Translation(P) @ (M - P).to_track_quat("-Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(math.radians(f("rol", T.get("rol", 0.0))), 4, "Z")
    cam.data.lens = 36.0 * dist / T["ancho"]
    if q:
        ax = (M - P).normalized()
        w_["estadio2"].image = w_["estadio"].image
        w_["eje1"].inputs[1].default_value = w_["eje2"].inputs[1].default_value = ax
        w_["giro2"].inputs["Rotation"].default_value = (0, 0, math.pi * (1 - 2 * T.get("fondo", 0.42)) - math.atan2(ax.y, ax.x))
        w_["fondo_luz"].inputs["Scale"].default_value = T.get("fondo_luz", 1.0)
    cam.data.dof.use_dof = True
    oj = OJOS[1] if T["giro"] > 0 else OJOS[0]
    cam.data.dof.focus_distance = (Vector(g2b(np.array(T.get("foco", oj + np.array([0, 0, 0.011]))))) - P).dot((M - P).normalized())      # foco = punto nitido; si no, el ojo mas cercano
    cam.data.dof.aperture_fstop = f("f", T.get("f", 4.0)) * (1.0 if T["ancho"] > 0.3 else 2.2)
    cam.data.dof.aperture_blades = 9
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = AN, int(AN * T.get("forma", 9 / 16)) // 2 * 2, 100
    cam.data.sensor_fit = "HORIZONTAL"
    if "estudio" in T:
        estudio(T["estudio"], mi)
        for o_ in LUGAR:
            o_.hide_render = True
    elif f("rebote", 1.0) > 0:            # lo que en la cancha devuelven el pasto y la camiseta desde abajo, y el cielo abierto por encima de la tribuna de atras de la camara. Sin esto las cuencas de los ojos quedaban negras
        for (g_, a_, d_, l_), fr_, co_ in (((T["giro"] - 6, -38, 2.2, 2.6), 0.085, (1.0, 0.97, 0.74)), ((T["giro"] + 14, 34, 5.0, 1.1), 0.070, (0.86, 0.94, 1.0))):
            q_ = bpy.data.lights.new("rebote", "AREA")
            q_.shape = "DISK"                                  # redondo: en el ojo se reflejaba como dos cuadrados
            q_.size, q_.energy, q_.color = l_, fr_ * f("rebote", 1.0) * T.get("rebote", 1.0 if T.get("fuerza", 1.0) else 0.35) * math.pi**2 * d_**2, co_
            o_ = bpy.data.objects.new("rebote", q_)
            P_, M_ = Vector(g2b(mi + direccion(g_, a_) * d_)), Vector(g2b(mi))
            o_.matrix_world = Matrix.Translation(P_) @ (P_ - M_).to_track_quat("Z", "Y").to_matrix().to_4x4()
            o_.visible_camera = False
            sc.collection.objects.link(o_)
            FOCOS.append(o_)
    sol.data.angle = math.radians(f("blando", T.get("blando", 0.53)))
    c.samples = MU
    c.use_denoising = A.get("limpiar", "1") == "1"
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    try:
        c.denoising_use_gpu = True
    except AttributeError:
        pass
    sc.view_settings.exposure = T["expo"] + f("expo", 0.0)
    try:                          # revelado: con sol, High Contrast es lo mas parecido a las fotos reales (24/12); a la sombra y nublado, un punto menos. Balance de blancos de cada luz
        sc.view_settings.look = T.get("look", A.get("look", "AgX - Medium High Contrast" if T.get("fuerza", 1.0) == 0 else "AgX - Medium High Contrast"))
        sc.view_settings.use_white_balance = True
        sc.view_settings.white_balance_temperature = T.get("wb", 6300)
        sc.view_settings.white_balance_tint = 10
    except (TypeError, AttributeError) as x:
        print("revelado:", x)
    if A.get("vista") in ("normales", "tension"):          # sin revelado: el color es un dato
        sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "Standard", "None", 0.0
        sc.view_settings.use_white_balance = False
    sc.render.filepath = os.path.join(S, "%s%s%s.png" % (nom, "_" + A["vista"] if A.get("vista") else "", A.get("sufijo", "")))
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print("TOMA %s %dx%d %d muestras: %.1f s -> %s" % (nom, AN, sc.render.resolution_y, MU, time.time() - t1, sc.render.filepath))
    if A.get("mapa") == "1":              # donde cae cada pixel sobre la cara, en metros del juego: sirve para pasar a la malla los puntos que una IA lee en la imagen (medir_foto.py)
        dg_m = bpy.context.evaluated_depsgraph_get()
        H_ = sc.render.resolution_y
        tr_, _, bl_, tl_ = [cam.matrix_world @ v_ for v_ in cam.data.view_frame(scene=sc)]
        o_m = cam.matrix_world.translation
        mapa = np.full((H_, AN, 3), np.nan, np.float32)
        for j_ in range(H_):
            fila_ = tl_ + (bl_ - tl_) * ((j_ + 0.5) / H_)
            for i_ in range(AN):
                ok_, loc_, *_ = sc.ray_cast(dg_m, o_m, (fila_ + (tr_ - tl_) * ((i_ + 0.5) / AN) - o_m).normalized())
                if ok_:
                    mapa[j_, i_] = (loc_.x, loc_.z, -loc_.y)
        np.save(sc.render.filepath[:-4] + "_mapa.npy", mapa)
        print("mapa de posiciones: %d de %d pixeles sobre la cara" % (np.isfinite(mapa[..., 0]).sum(), H_ * AN))
    for q in A.get("vistas", "").split(","):          # la misma cuenta revelada de otra forma: transformacion:look:exposicion
        if q:
            tr, lo, ex = q.split(":")
            an = sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure
            sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = tr, lo.replace("_", " "), T["expo"] + float(ex)
            bpy.data.images["Render Result"].save_render(sc.render.filepath[:-4] + "_" + q.replace(":", "_").replace(" ", "") + ".png")
            sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = an
    if A.get("chica", "1") == "1":
        im = bpy.data.images.load(sc.render.filepath, check_existing=False)
        im.scale(min(AN, 1600), int(sc.render.resolution_y * min(AN, 1600) / AN))
        im.file_format = "JPEG"
        im.save(filepath=sc.render.filepath[:-4] + "_vista.jpg", quality=88)
        bpy.data.images.remove(im)
if A.get("guardar"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(S, A["guardar"]))
print("FIN %.1f s" % (time.time() - t0))
