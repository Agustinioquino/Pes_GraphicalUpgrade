"""PES21 FX - agrega al PES21FX.ini VIVO (y sus dos menus traducidos) la fila 765 "la luz sigue al musculo" (31/12, hilo vcc50i):
  valores x765 = 1, y765 = 0 (con su comentario; despues de la ultima fila que exista de 764 / 762 / 763 / 911), 2 lineas de menu
  despues de "choice = w758" y la opcion nueva de la vista de musculos (w884 = 8: luz del musculo).
Necesita el menu de la vista de musculos ya puesto (patch_ini_musculos_20261231.py). No depende del paquete de la remera.
Los textos salen del ini del repo. Se puede correr dos veces. Con el JUEGO CERRADO.

Uso:  python patch_ini_luz_musculo_20261231.py "<...>\\PES21FX" [--salida carpeta] [--repo <...>\\package\\PES21FX]
"""
import argparse, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_ini_remera_20261231 import ARCH, crc, leer, menu_de

CLAVES = ('x765', 'y765')
ANCLAS = ('w764', 'w762', 'w763', 'w911')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vivo'); ap.add_argument('--salida', default=None)
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'PES21FX'))
    a = ap.parse_args()
    for f in ARCH:
        out, eol, crudo = leer(os.path.join(a.vivo, f))
        repo, _, _ = leer(os.path.join(a.repo, f))
        hecho = []
        if f == ARCH[0] and not any(re.match(r'\s*x765\s*=', l) for l in out):
            ra = next(i for i, l in enumerate(repo) if re.match(r'\s*w764\s*=', l)) + 1
            rb = next(i for i, l in enumerate(repo) if re.match(r'\s*w765\s*=', l)) + 1
            assert 0 < rb - ra < 12
            for k in ANCLAS:
                i = [i for i, l in enumerate(out) if re.match(r'\s*%s\s*=' % k, l)]
                if len(i) == 1:
                    break
            else:
                raise AssertionError('no encuentro ninguna de las filas ancla (764, 762, 763, 911) en ' + f)
            out[i[0] + 1:i[0] + 1] = repo[ra:rb]; hecho.append('fila 765 (%d lineas, despues de %s)' % (rb - ra, k))
        bloque = [next(l for l in repo if menu_de(l) == k) for k in CLAVES]
        viejos = [i for i, l in enumerate(out) if menu_de(l) in CLAVES]
        if [out[i] for i in viejos] != bloque:
            for i in reversed(viejos):
                del out[i]
            an = [i for i, l in enumerate(out) if menu_de(l) == 'w758']
            assert len(an) == 1, 'falta el menu de w758 en %s: correr antes patch_ini_musculos_20261231.py' % f
            out[an[0] + 1:an[0] + 1] = bloque; hecho.append('menu de la luz del musculo (2 lineas)')
        w884 = next(l for l in repo if menu_de(l) == 'w884')
        j = [i for i, l in enumerate(out) if menu_de(l) == 'w884']
        assert len(j) == 1, 'no encuentro el menu de w884 en ' + f
        if out[j[0]] != w884:
            out[j[0]] = w884; hecho.append('vista de musculos con la opcion nueva')
        nuevo = eol.join(out).encode('latin-1')
        dst = os.path.join(a.salida or a.vivo, f)
        if nuevo != crudo:
            if not a.salida and not os.path.exists(dst + '.antes_luz_musculo_20261231'):
                shutil.copy2(dst, dst + '.antes_luz_musculo_20261231')
            if a.salida:
                os.makedirs(a.salida, exist_ok=True)
            open(dst, 'wb').write(nuevo)
        print('%-22s %s -> %s  %s' % (f, crc(crudo), crc(nuevo), '; '.join(hecho) if hecho else 'sin cambios'))


if __name__ == '__main__':
    main()
