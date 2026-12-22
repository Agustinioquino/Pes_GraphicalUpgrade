# relieve esculpido de anatomia que el escaneo (pierna recta, relajada) no tiene: tendones de los isquios a los lados del hueco
# de la rodilla, pliegue de atras de la rodilla, separaciones de cuadriceps / banda iliotibial / sartorio, cabezas del gemelo,
# cresta de la tibia. Se define sobre la pierna (altura y en m, angulo th: 0 frente, +90 afuera, -90 adentro, 180 atras) y se
# hornea al mapa de relieve (normal) y un poco al color. Alturas en mm.
import numpy as np
def radio(y):                       # radio aproximado de la pierna nueva B a cada altura (m)
    return np.interp(y, [0.10, 0.30, 0.45, 0.55, 0.65, 0.80, 0.95], [0.035, 0.048, 0.050, 0.053, 0.060, 0.072, 0.080])
RASGOS = [  # (puntos [(y, th grados)], ancho mm, altura mm)
    ([(0.67, 138), (0.62, 128), (0.555, 118), (0.515, 108)], 7.0, +0.9),     # tendon del biceps femoral (isquio externo)
    ([(0.68, -148), (0.63, -140), (0.56, -128), (0.51, -115)], 8.0, +1.0),   # semitendinoso / semimembranoso (isquio interno)
    ([(0.548, 140), (0.545, 160), (0.543, 180), (0.545, -160), (0.548, -140)], 1.8, -0.45),  # pliegue de atras de la rodilla
    # (19/12, Agustin: atras de la rodilla "le falta detalle") pliegues cortos de la corva, arriba y abajo del principal
    ([(0.561, 150), (0.559, 172), (0.560, -165), (0.563, -148)], 1.2, -0.28),
    ([(0.532, 158), (0.530, 180), (0.532, -160)], 1.3, -0.30),
    ([(0.574, 165), (0.573, -175)], 1.0, -0.18),
    ([(0.600, 172), (0.560, 176)], 5.0, -0.35),                               # hueco entre los tendones
    ([(0.50, 180), (0.34, -178)], 4.0, -0.8),                                 # separacion de las dos cabezas del gemelo
    ([(0.40, 120), (0.33, 150)], 5.0, -0.5),                                  # borde bajo del gemelo externo
    ([(0.36, -120), (0.29, -150)], 5.0, -0.5),                                # borde bajo del gemelo interno
    ([(0.80, 112), (0.68, 108), (0.60, 102)], 5.0, -0.9),                    # surco banda iliotibial / biceps
    ([(0.78, 96), (0.60, 92)], 7.0, +0.5),                                    # banda iliotibial
    ([(0.82, 20), (0.72, 30), (0.64, 40)], 5.0, -0.6),                        # recto femoral / vasto externo
    ([(0.82, -12), (0.70, -25), (0.64, -35)], 5.0, -0.4),                     # recto femoral / vasto interno
    ([(0.85, -60), (0.72, -85), (0.60, -110)], 6.0, -0.5),                    # sartorio
    ([(0.48, -8), (0.15, -5)], 2.5, +0.4),                                    # cresta de la tibia
    ([(0.46, 70), (0.20, 75)], 5.0, -0.5),                                    # tibial anterior / peroneos
]
def altura(y, th, rasgos=RASGOS):
    """y (m), th (rad) por texel -> altura (mm)"""
    h = np.zeros_like(y, dtype=np.float32); r = radio(y) * 1000.0
    for pts, w, a in rasgos:
        P = np.array(pts, float); best = np.full(y.shape, np.inf); tpar = np.zeros(y.shape)
        L = 0.0; segL = []
        for k in range(len(P) - 1):
            dth = (P[k + 1, 1] - P[k, 1] + 180) % 360 - 180
            segL.append(np.hypot((P[k + 1, 0] - P[k, 0]) * 1000, np.radians(dth) * r.mean() if np.ndim(r) else 0)); 
        tot = max(sum(segL), 1e-6); acc = 0.0
        for k in range(len(P) - 1):
            y0, t0 = P[k]; y1, t1 = P[k + 1]; dth = (t1 - t0 + 180) % 360 - 180
            # coordenadas locales en mm respecto del punto k (angulo envuelto)
            du = (np.degrees(th) - t0 + 180) % 360 - 180
            qx = np.radians(du) * r; qy = (y - y0) * 1000
            ex = np.radians(dth) * r; ey = (y1 - y0) * 1000
            s = np.clip((qx * ex + qy * ey) / np.maximum(ex * ex + ey * ey, 1e-9), 0, 1)
            d = np.hypot(qx - s * ex, qy - s * ey)
            m = d < best; best[m] = d[m]; tpar[m] = (acc + s[m] * segL[k]) / tot
            acc += segL[k]
        taper = np.clip(np.minimum(tpar, 1 - tpar) / 0.18, 0, 1); taper = taper * taper * (3 - 2 * taper)
        h += a * np.exp(-(best / w) ** 2) * taper
    return h
