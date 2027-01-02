"""PES21 FX - agrega al PES21FX.ini VIVO (y sus dos menus traducidos) la fila 764 "arrugas falsas" (31/12, hilo vcc50i):
  valores x764 = 1, y764 = 1 (con su comentario, despues de w762), 2 lineas de menu despues de "slider = z762" y la opcion nueva
  de la vista "Diagnostico" (x80 = 2: de donde sale cada arruga).
Correr DESPUES de patch_ini_remera_20261231.py (usa sus filas como ancla). Los textos salen del ini del repo. Se puede correr dos veces.
Con el JUEGO CERRADO.

Uso:  python patch_ini_arrugas_20261231.py "<...>\\PES21FX" [--salida carpeta] [--repo <...>\\package\\PES21FX]
"""
import argparse, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_ini_remera_20261231 import ARCH, crc, leer, menu_de

CLAVES = ('x764', 'y764')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vivo'); ap.add_argument('--salida', default=None)
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'PES21FX'))
    a = ap.parse_args()
    for f in ARCH:
        out, eol, crudo = leer(os.path.join(a.vivo, f))
        repo, _, _ = leer(os.path.join(a.repo, f))
        hecho = []
        if f == ARCH[0] and not any(re.match(r'\s*x764\s*=', l) for l in out):
            ra = next(i for i, l in enumerate(repo) if re.match(r'\s*w762\s*=', l)) + 1
            rb = next(i for i, l in enumerate(repo) if re.match(r'\s*w764\s*=', l)) + 1
            assert 0 < rb - ra < 12
            i = [i for i, l in enumerate(out) if re.match(r'\s*w762\s*=', l)]
            assert len(i) == 1, 'falta la fila 762: correr antes patch_ini_remera_20261231.py'
            out[i[0] + 1:i[0] + 1] = repo[ra:rb]; hecho.append('fila 764 (%d lineas)' % (rb - ra))
        bloque = [next(l for l in repo if menu_de(l) == k) for k in CLAVES]
        viejos = [i for i, l in enumerate(out) if menu_de(l) in CLAVES]
        if [out[i] for i in viejos] != bloque:
            for i in reversed(viejos):
                del out[i]
            an = [i for i, l in enumerate(out) if menu_de(l) == 'z762']
            assert len(an) == 1, 'falta el menu de z762 en %s: correr antes patch_ini_remera_20261231.py' % f
            out[an[0] + 1:an[0] + 1] = bloque; hecho.append('menu arrugas falsas (2 lineas)')
        x80 = next(l for l in repo if menu_de(l) == 'x80')
        j = [i for i, l in enumerate(out) if menu_de(l) == 'x80']
        assert len(j) == 1, 'no encuentro el menu de x80 en ' + f
        if out[j[0]] != x80:
            out[j[0]] = x80; hecho.append('vista de diagnostico con la opcion nueva')
        nuevo = eol.join(out).encode('latin-1')
        dst = os.path.join(a.salida or a.vivo, f)
        if nuevo != crudo:
            if not a.salida and not os.path.exists(dst + '.antes_arrugas_20261231'):
                shutil.copy2(dst, dst + '.antes_arrugas_20261231')
            if a.salida:
                os.makedirs(a.salida, exist_ok=True)
            open(dst, 'wb').write(nuevo)
        print('%-22s %s -> %s  %s' % (f, crc(crudo), crc(nuevo), '; '.join(hecho) if hecho else 'sin cambios'))


if __name__ == '__main__':
    main()
