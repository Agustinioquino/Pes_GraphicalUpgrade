"""PES21 FX - agrega al PES21FX.ini VIVO (y sus dos menus traducidos) las 2 lineas del menu Insert de la vista de debug de los
musculos de la pierna (31/12, hilo vcc50i): w884 (que vista) y w758 (que musculo), justo despues de "choice = w879".
No agrega ni cambia valores: las dos opciones arrancan en 0 (apagadas). Los textos salen del ini del repo. Se puede correr dos veces.
Con el JUEGO CERRADO.

Uso:  python patch_ini_musculos_20261231.py "<...>\\PES21FX" [--salida carpeta] [--repo <...>\\package\\PES21FX]
"""
import argparse, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_ini_remera_20261231 import ARCH, crc, leer, menu_de

CLAVES = ('w884', 'w758')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vivo'); ap.add_argument('--salida', default=None)
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'PES21FX'))
    a = ap.parse_args()
    for f in ARCH:
        out, eol, crudo = leer(os.path.join(a.vivo, f))
        repo, _, _ = leer(os.path.join(a.repo, f))
        bloque = [next(l for l in repo if menu_de(l) == k) for k in CLAVES]
        viejos = [i for i, l in enumerate(out) if menu_de(l) in CLAVES]
        hecho = 'sin cambios'
        if [out[i] for i in viejos] != bloque:
            for i in reversed(viejos):
                del out[i]
            an = [i for i, l in enumerate(out) if menu_de(l) == 'w879']
            assert len(an) == 1, 'no encuentro la linea del menu de w879 en ' + f
            out[an[0] + 1:an[0] + 1] = bloque; hecho = 'menu de la vista de musculos (2 lineas)'
        nuevo = eol.join(out).encode('latin-1')
        dst = os.path.join(a.salida or a.vivo, f)
        if nuevo != crudo:
            if not a.salida and not os.path.exists(dst + '.antes_musculos_20261231'):
                shutil.copy2(dst, dst + '.antes_musculos_20261231')
            if a.salida:
                os.makedirs(a.salida, exist_ok=True)
            open(dst, 'wb').write(nuevo)
        print('%-22s %s -> %s  %s' % (f, crc(crudo), crc(nuevo), hecho))


if __name__ == '__main__':
    main()
