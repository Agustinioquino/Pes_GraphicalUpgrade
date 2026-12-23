"""Mide como cambia el color de la piel al pasar de la luz a la sombra, en una fila de una imagen.

    python3 borde_de_sombra.py imagen y x_luz x_sombra [alto]

Para cada fraccion de luz (0.90 ... 0.02 de la parte mas clara) escribe verde/rojo y azul/verde en relacion
con los de la piel iluminada, y a cuantos pixeles esta de x_luz. Colores en luz lineal (gamma 2.2).
Video de Unreal (22/12): 0.70: 0.83/0.97  0.50: 0.70/0.95  0.25: 0.58/0.95  0.08: 0.42/1.1  0.04: 0.31/1.2
"""
import sys
import cv2
import numpy as np


def medir(ruta, y, x0, x1, alto=6):
    im = (cv2.imread(ruta).astype(np.float32) / 255) ** 2.2
    xs = np.arange(x0, x1, -1 if x1 < x0 else 1)
    fila = im[y - alto:y + alto].mean(0)[:, ::-1]
    fila = cv2.GaussianBlur(fila[None], (0, 0), 2)[0][xs]
    luz = fila @ [.2126, .7152, .0722]
    maxima = np.percentile(luz, 97)
    sol = luz > 0.9 * maxima
    vr0, av0 = (fila[sol, 1] / fila[sol, 0]).mean(), (fila[sol, 2] / fila[sol, 1]).mean()
    print(f'al sol: luz {maxima:.2f}  verde/rojo {vr0:.2f}  azul/verde {av0:.2f}')
    for t in (.9, .7, .5, .35, .25, .15, .08, .04, .02):
        i = np.argmin(abs(luz / maxima - t))
        r, v, a = fila[i]
        print(f'{t:.2f}  {v / r / vr0:.2f} / {a / v / av0:.2f}  a {abs(int(xs[i]) - x0)} px')


if __name__ == '__main__':
    medir(sys.argv[1], *map(int, sys.argv[2:]))
