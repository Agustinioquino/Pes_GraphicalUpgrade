"""PES21 FX - pone en el PES21FX.ini VIVO (y sus dos menus traducidos) lo del cuello del 02/01/2027 (hilo vcc50i):
  770 sombra del collar de Konami apoyada sobre la piel (1 / 1.2 / 0 / 0) ; 771 tamano de la trama en la tira (1.6) ; y911 = 1 trama tambien en la tira
y sus lineas del menu Insert (salen del ini del repo). NO toca ningun otro valor. Se puede correr dos veces. Con el JUEGO CERRADO.
Uso:  python patch_ini_cuello_20270102.py "<...>\\PES21FX" [--salida carpeta] [--repo <...>\\package\\PES21FX]"""
import argparse, os, re, shutil
from patch_ini_remera_20261231 import ARCH, crc, leer, menu_de

CLAVES = ('x771', 'x770', 'y770', 'z770')


def parchar(vivo, repo, principal):
    out, hecho = list(vivo), []
    if principal:
        i = [k for k, l in enumerate(out) if re.match(r'\s*y911\s*=', l)]
        assert len(i) == 1, 'esperaba una sola linea de valor y911, hay %d' % len(i)
        if out[i[0]].strip() != 'y911 = 1':
            out[i[0]] = 'y911 = 1'; hecho.append('y911 = 1')
        if not any(re.match(r'\s*x770\s*=', l) for l in out):
            assert not any(re.match(r'\s*[xyzw]77[01]\s*=', l) for l in out), 'filas 770 / 771 a medias: revisar a mano'
            a = next(k for k, l in enumerate(repo) if re.match(r'\s*w911\s*=', l)) + 1
            b = next(k for k, l in enumerate(repo) if re.match(r'\s*w770\s*=', l)) + 1
            assert 0 < b - a < 20
            d = next(k for k, l in enumerate(out) if re.match(r'\s*w911\s*=', l)) + 1
            out[d:d] = repo[a:b]; hecho.append('filas 770 y 771')
    bloque = [l for k in CLAVES for l in repo if menu_de(l) == k]
    assert len(bloque) == len(CLAVES)
    if [l for l in out if menu_de(l) in CLAVES] != bloque:
        out = [l for l in out if menu_de(l) not in CLAVES]
        d = [k for k, l in enumerate(out) if menu_de(l) == 'w911']
        assert len(d) == 1, 'no encuentro la linea del menu de w911'
        out[d[0] + 1:d[0] + 1] = bloque; hecho.append('menu (4 lineas)')
    return out, hecho


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vivo'); ap.add_argument('--salida', default=None)
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'PES21FX'))
    a = ap.parse_args()
    listo = []
    for f in ARCH:   # primero todo en memoria: si algo no cierra no se escribe nada
        vivo, eol, crudo = leer(os.path.join(a.vivo, f))
        out, hecho = parchar(vivo, leer(os.path.join(a.repo, f))[0], f == ARCH[0])
        listo.append((f, crudo, eol.join(out).encode('latin-1'), hecho))
    for f, crudo, nuevo, hecho in listo:
        dst = os.path.join(a.salida or a.vivo, f)
        if a.salida:
            os.makedirs(a.salida, exist_ok=True)
        elif nuevo != crudo and not os.path.exists(dst + '.antes_cuello_20270102'):
            shutil.copy2(dst, dst + '.antes_cuello_20270102')
        if a.salida or nuevo != crudo:
            open(dst, 'wb').write(nuevo)
        print('%-22s %s -> %s  %s' % (f, crc(crudo), crc(nuevo), '; '.join(hecho) if hecho else 'sin cambios'))


if __name__ == '__main__':
    main()
