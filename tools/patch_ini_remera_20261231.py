"""PES21 FX - pone en el PES21FX.ini VIVO (y sus dos menus traducidos) las filas del paquete de la remera del 31/12 (hilo vcc50i):
  911 tira del cuello (1 / 0 / 2 / 0) ; 762 relieve y material de la tela + tope de las arrugas (1 / 1 / 0.3 / 1) ; 763 camiseta mojada (1 / 1 / 1 / 1)
y sus lineas del menu Insert. Los textos salen del ini del repo (package/PES21FX): no se escriben aca dos veces.
NO toca ningun otro valor del ini vivo. Se puede correr dos veces: la segunda no cambia nada. Con el JUEGO CERRADO (el juego reescribe el ini).

Uso:  python patch_ini_remera_20261231.py "<...>\\PES21FX" [--salida carpeta] [--repo <...>\\package\\PES21FX]
      sin --salida escribe en el lugar y deja copia *.antes_remera_20261231
"""
import argparse, os, re, shutil, sys, zlib

ARCH = ('PES21FX.ini', 'PES21FX_menu_en.ini', 'PES21FX_menu_pt.ini')
VALORES = {'x911': '1', 'y911': '0', 'z911': '2', 'w911': '0'}
M911 = ('x911', 'y911', 'z911', 'w911', 'x762', 'y762')         # bloque del cuello y la tela (va junto)
M763 = ('x763', 'y763', 'z763', 'w763')                         # despues de "slider = w458"
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff)
menu_de = lambda l: (re.match(r'\s*(?:slider|choice|toggle)\s*=\s*([xyzw]\d+)\b', l) or [None, None])[1]


def leer(p):
    b = open(p, 'rb').read()
    eol = '\r\n' if b.count(b'\r\n') > b.count(b'\n') // 2 else '\n'
    return b.decode('latin-1').replace('\r\n', '\n').split('\n'), eol, b


def parchar(vivo, repo, principal):
    """vivo / repo: listas de lineas. -> (lineas nuevas, lista de lo hecho)"""
    hecho = []
    rmenu = {}
    for l in repo:
        k = menu_de(l)
        if k:
            rmenu.setdefault(k, l)
    out = list(vivo)
    if principal:
        for k, v in VALORES.items():                                              # fila 911: solo el valor
            idx = [i for i, l in enumerate(out) if re.match(r'\s*%s\s*=' % k, l)]
            assert len(idx) == 1, 'esperaba una sola linea de valor %s, hay %d' % (k, len(idx))
            nuevo = '%s = %s' % (k, v)
            if out[idx[0]].strip() != nuevo:
                out[idx[0]] = nuevo; hecho.append('valor ' + nuevo)
        if not any(re.match(r'\s*x763\s*=', l) for l in out):                     # filas 763 y 762: bloque con comentarios, tal cual el repo
            a = next(i for i, l in enumerate(repo) if re.match(r'\s*w911\s*=', l)) + 1
            b = next(i for i, l in enumerate(repo) if re.match(r'\s*w762\s*=', l)) + 1
            assert 0 < b - a < 30
            i = next(i for i, l in enumerate(out) if re.match(r'\s*w911\s*=', l)) + 1
            assert not any(re.match(r'\s*[xyzw]762\s*=', l) for l in out), 'el ini vivo ya trae la fila 762 sin la 763: revisar a mano'
            out[i:i] = repo[a:b]; hecho.append('filas 763 y 762 (%d lineas)' % (b - a))
    # menu: bloque del cuello y la tela
    bloque = [rmenu[k] for k in M911]
    viejos = [i for i, l in enumerate(out) if menu_de(l) in M911]
    if [out[i] for i in viejos] != bloque:
        if viejos:
            pos = viejos[0]
            for i in reversed(viejos):
                del out[i]
        else:                                                                     # menu traducido que todavia no tenia el cuello
            ancla = [i for i, l in enumerate(out) if menu_de(l) == 'x910'] or [i for i, l in enumerate(out) if menu_de(l) == 'w458']
            assert ancla, 'no encuentro donde poner el menu del cuello'
            pos = ancla[0] + 1
        out[pos:pos] = bloque; hecho.append('menu cuello y tela (6 lineas)')
    for claves, ancla, nombre in ((M763, 'w458', 'menu camiseta mojada (4 lineas)'), (('z762',), 'x69', 'menu tope de las arrugas')):
        bloque = [rmenu[k] for k in claves]
        viejos = [i for i, l in enumerate(out) if menu_de(l) in claves]
        if [out[i] for i in viejos] == bloque:
            continue
        for i in reversed(viejos):
            del out[i]
        an = [i for i, l in enumerate(out) if menu_de(l) == ancla]
        assert len(an) >= 1, 'no encuentro la linea del menu de ' + ancla
        out[an[0] + 1:an[0] + 1] = bloque; hecho.append(nombre)
    return out, hecho


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vivo'); ap.add_argument('--salida', default=None)
    ap.add_argument('--repo', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'PES21FX'))
    a = ap.parse_args()
    for f in ARCH:
        vivo, eol, crudo = leer(os.path.join(a.vivo, f))
        repo, _, _ = leer(os.path.join(a.repo, f))
        out, hecho = parchar(vivo, repo, f == ARCH[0])
        nuevo = eol.join(out).encode('latin-1')
        dst = os.path.join(a.salida or a.vivo, f)
        if nuevo != crudo:
            if not a.salida and not os.path.exists(dst + '.antes_remera_20261231'):
                shutil.copy2(dst, dst + '.antes_remera_20261231')
            if a.salida:
                os.makedirs(a.salida, exist_ok=True)
            open(dst, 'wb').write(nuevo)
        print('%-22s %s -> %s  %s' % (f, crc(crudo), crc(nuevo), '; '.join(hecho) if hecho else 'sin cambios'))


if __name__ == '__main__':
    main()
