#!/usr/bin/env python3
"""Prueba automatica del codigo en vivo: un "juego" que nunca se cierra mientras el modulo se recompila, falla y se arregla.
Linux:   python3 tools/vivo/prueba/prueba.py            (g++ para todo)
Windows: python tools/vivo/prueba/prueba.py juego.exe   (juego falso compilado con MSVC + MinHook; modulo compilado con zig)"""
import json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..')); WIN = os.name == 'nt'
sys.path.insert(0, os.path.dirname(AQUI)); import vivo as cli
T = tempfile.mkdtemp(prefix='vivo_'); V = os.path.join(T, 'vivo'); os.mkdir(V)
if WIN: exe = os.path.abspath(sys.argv[1])
else:
    exe = os.path.join(T, 'juego')
    subprocess.check_call(['g++', '-std=c++17', '-O1', '-Wall', os.path.join(AQUI, 'juego_falso.cpp'), os.path.join(AQUI, 'plataforma_posix.cpp'), os.path.join(RAIZ, 'src', 'vivo_base.cpp'), '-o', exe, '-ldl', '-pthread'])
P = subprocess.Popen([exe, V], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); Q = queue.Queue()
def leer():
    for l in P.stdout:
        l = l.rstrip()
        if l.startswith('R ') or l.startswith('LISTO'): Q.put(l)
        elif l and not re.search(r'version ([2-9]\d|1\d)', l): print('   ', l, flush=True)
def leer2():
    leer(); Q.put(None)
threading.Thread(target=leer2, daemon=True).start()
_l = Q.get(timeout=20).split(); LUZ = '0x' + _l[1]; ABRIR = '0x' + _l[2]
def pide(o): P.stdin.write(o + '\n'); P.stdin.flush(); l = Q.get(timeout=20); assert l, 'el juego se cerro'; return json.loads(l[2:])
FUENTE = open(os.path.join(AQUI, 'modulo_prueba.cpp')).read()
def compilar(txt, *defs, nombre='prueba'):
    f = os.path.join(T, nombre + '.cpp'); open(f, 'w').write(txt); t = time.time()
    ok, err = cli.compilar(f, os.path.join(V, nombre + '.dll'), ['-DVIVO_LUZ=' + LUZ, *defs]); return ok, err, time.time() - t
def espera(cond, seg=6):
    t = time.time()
    while time.time() - t < seg:
        r = pide('ver')
        if cond(r): return r, time.time() - t
        time.sleep(0.05)
    raise AssertionError('no paso en %.0f s: %s' % (seg, json.dumps(r)))
mod = lambda r: r['vivo']['modulos'][0]
n = 0
def paso(q, extra=''): global n; n += 1; print('OK %d. %s %s' % (n, q, extra), flush=True)
cerca = lambda a, b: abs(a - b) < 0.002
try:
    assert cerca(pide('ver')['luz'], 1.0)
    ok, err, dt = compilar(FUENTE); assert ok, err
    print('    primera compilacion %.1f s' % dt)
    r, t = espera(lambda r: cerca(r['luz'], .8) and r['texto'] == 'v1'); paso('prende con el juego abierto', '(en pantalla a los %.2f s)' % t)
    F2 = FUENTE.replace('0.80f', '0.30f'); ok, err, dt = compilar(F2); assert ok, err
    r, t = espera(lambda r: cerca(r['luz'], .3) and r['texto'] == 'v2'); paso('una linea cambiada', '(compilar %.2f s + cambiar %.2f s)' % (dt, t))
    ok, err, dt = compilar(F2.replace('return LuzOriginal(hora) *', 'return NoExiste(hora) *')); assert not ok and 'NoExiste' in err
    time.sleep(1.2); r = pide('ver'); assert cerca(r['luz'], .3) and r['texto'] == 'v2'; paso('error de compilacion: sigue la version anterior')
    pide('http POST /api/vivo/var n=prueba.brillo&v=2'); assert cerca(pide('ver')['luz'], .6)
    ok, err, dt = compilar(FUENTE.replace('0.80f', '0.50f')); assert ok, err
    espera(lambda r: cerca(r['luz'], 1.0) and r['texto'] == 'v3'); paso('la variable del panel sigue tras recargar')
    pide('http POST /api/vivo/deshacer -'); assert cerca(pide('ver')['luz'], .5); paso('deshacer')
    pide('http POST /api/vivo/var n=prueba.brillo&v=99'); assert cerca(pide('ver')['luz'], 2.0); pide('http POST /api/vivo/deshacer -'); paso('valor fuera de rango: queda en el tope')
    r = pide('http POST /api/vivo/var n=prueba.brillo&v=nan'); assert 'error' in r and cerca(pide('ver')['luz'], .5); paso('valor que no es numero: rechazado')
    ok, err, _ = compilar(FUENTE.replace('g_brillo = 1.0f', 'g_brillo = 1.5f')); assert ok, err; espera(lambda r: cerca(r['luz'], 1.2)); paso('numero inicial cambiado en el codigo: manda el codigo')
    ok, err, _ = compilar(FUENTE, '-DFALLA_CUADRO'); assert ok, err
    r, _ = espera(lambda r: 'apagado' in mod(r)['estado']); assert cerca(r['luz'], 1.0); c = r['cuadro']; time.sleep(.3); assert pide('ver')['cuadro'] > c; paso('modulo que lee memoria nula: se apaga, el juego sigue', mod(r)['error'])
    ok, err, _ = compilar(FUENTE); assert ok, err
    espera(lambda r: cerca(r['luz'], .8) and mod(r)['estado'] == 'prendido'); paso('arreglado: vuelve solo')
    pide('modo 25'); espera(lambda r: cerca(r['luz'], 1.0) and 'online' in mod(r)['estado']); ok, err, _ = compilar(FUENTE.replace('0.80f', '0.70f')); assert ok, err; time.sleep(1.5); assert cerca(pide('ver')['luz'], 1.0)
    pide('modo 19'); espera(lambda r: cerca(r['luz'], .7)); ok, err, _ = compilar(FUENTE); assert ok, err; espera(lambda r: cerca(r['luz'], .8)); paso('modo online: todo apagado; al salir vuelve (Liga Master incluida)')
    if WIN:
        ok, err, _ = compilar(FUENTE, '-DFALLA_GANCHO'); assert ok, err
        r, _ = espera(lambda r: 'apagado' in mod(r)['estado']); assert cerca(r['luz'], 1.0); c = r['cuadro']; time.sleep(.3); assert pide('ver')['cuadro'] > c; paso('fallo dentro de un gancho, en un hilo del juego: se apaga, el juego sigue')
        ok, err, _ = compilar(FUENTE); assert ok, err; espera(lambda r: cerca(r['luz'], .8))
    ok, err, _ = compilar(FUENTE, nombre='otro'); assert ok, err
    r, _ = espera(lambda r: any(m['nombre'] == 'otro' and m['estado'] == 'no quiso prender' for m in r['vivo']['modulos'])); assert cerca(r['luz'], .8); paso('dos modulos a la misma funcion: el segundo no entra'); os.remove(os.path.join(V, 'otro.dll'))
    open(os.path.join(V, 'roto.dll'), 'wb').write(b'esto no es una DLL' * 9)
    espera(lambda r: any(m['nombre'] == 'roto' and m['estado'] == 'error' for m in r['vivo']['modulos'])); paso('archivo que no es una DLL: error anotado'); os.remove(os.path.join(V, 'roto.dll'))
    F = lambda c: pide('fila 0 %d' % c); cambios = lambda: {(c['quien'], c['que']): (c['antes'], c['ahora']) for c in pide('ver')['vivo']['cambios']}
    ok, err, _ = compilar(FUENTE, '-DFILAS'); assert ok, err; espera(lambda r: F(2)['viva'] == 30)
    assert F(0) == {'viva': 10, 'guardar': 1} and F(3) == {'viva': 4, 'guardar': 4}; assert cambios()[('prueba', 'opcion y0')] == (2, 20); paso('lista de cambios: que movio, como estaba, y el ini guarda el valor de antes')
    pide('fila 0 1 7'); assert F(1) == {'viva': 7, 'guardar': 7}   # movida a mano despues
    ok, err, _ = compilar(FUENTE, '-DFILAS', '-DFALLA_CUADRO'); assert ok, err; espera(lambda r: 'apagado' in mod(r)['estado']); assert [F(c)['viva'] for c in range(4)] == [1, 7, 3, 4], [F(c) for c in range(4)]; paso('un modulo que falla devuelve sus opciones; la movida a mano queda')
    ok, err, _ = compilar(FUENTE, '-DFILAS'); assert ok, err; espera(lambda r: F(2)['viva'] == 30); pide('panel 5 0 9'); pide('http POST /api/vivo/var n=prueba.brillo&v=2'); assert ('panel', 'opcion x5') in cambios() and cambios()[('prueba', 'variable prueba.brillo')] == (1, 2)
    pide('http POST /api/vivo/como_estaba -'); r, _ = espera(lambda r: mod(r)['estado'] == 'apagado a mano'); assert cerca(r['luz'], 1.0) and r['vivo']['cambios'] == [] and [F(c)['viva'] for c in range(4)] == [1, 7, 3, 4] and pide('fila 5 0')['viva'] == 0
    time.sleep(1.2); assert mod(pide('ver'))['estado'] == 'apagado a mano'; paso('dejar todo como estaba: modulos, opciones, variables y panel; no se prende solo')
    pide('http POST /api/vivo/recargar -'); r, _ = espera(lambda r: mod(r)['estado'] == 'prendido'); assert cerca(r['luz'], .8), r['luz']; pide('http POST /api/vivo/apagar m=prueba'); espera(lambda r: cerca(r['luz'], 1.0) and F(0)['viva'] == 1); paso('prender y apagar uno solo')
    ok, err, _ = compilar(FUENTE); assert ok, err; espera(lambda r: cerca(r['luz'], .8))
    a = pide('ver'); v0 = next(m for m in a['vivo']['modulos'] if m['nombre'] == 'prueba')['versiones']
    for i in range(40): pide('http POST /api/vivo/recargar m=prueba'); time.sleep(.05)
    r, _ = espera(lambda r: next(m for m in r['vivo']['modulos'] if m['nombre'] == 'prueba')['versiones'] >= v0 + 35 and cerca(r['luz'], .8))
    assert r['raras'] == 0; paso('40 recargas seguidas con otro hilo adentro', '(%d llamadas, 0 valores raros)' % r['llamadas'])
    os.remove(os.path.join(V, 'prueba.dll')); espera(lambda r: cerca(r['luz'], 1.0)); paso('borrar el archivo descarga el modulo y vuelve lo original')
    # ---- monitor de archivos (tools/vivo/modulos/archivos.cpp): los renglones que escribe contra lo que el juego abrio
    ini = os.path.join(T, 'sider.ini'); cpk = os.path.join(T, 'livecpk')
    for r_, f_, tam in (('Caras', 'Assets/pes16/a.ftex', 5000), ('Kits', 'Assets/pes16/a.ftex', 9), ('Kits', 'common/b.bin', 77), ('Kits', 'common/no_esta2.bin', 5)):
        p = os.path.join(cpk, r_, *f_.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(b'x' * tam)
    open(ini, 'w').write('[sider]\n;cpk.root = ".\\livecpk\\Apagado"\n' + ''.join('cpk.root = ".\\livecpk\\%s"\n' % x for x in ('Caras', 'Kits', 'NoExiste')))
    open(os.path.join(V, 'archivos_sider.txt'), 'w').write(ini + '\n')
    ARCH = open(os.path.join(os.path.dirname(AQUI), 'modulos', 'archivos.cpp')).read(); LISTA = os.path.join(V, 'archivos_abiertos.txt')
    def archivos(txt=ARCH): ok, err, _ = compilar(txt, '-DVIVO_ARCHIVOS_DIR=' + ABRIR, nombre='archivos'); assert ok, err
    def lista(cond, seg=8):
        t = time.time(); s = ''
        while time.time() - t < seg:
            try: s = open(LISTA, encoding='utf-8', errors='replace').read()
            except OSError: pass
            if cond(s): return s
            time.sleep(.05)
        raise AssertionError('la lista no llego: ' + s[-1500:])
    estado = lambda r, n_: next((m['estado'] for m in r['vivo']['modulos'] if m['nombre'] == n_), '')
    pide('modo 19'); archivos(); r, _ = espera(lambda r: estado(r, 'archivos') == 'prendido'); lista(lambda s: 'prendido' in s)
    for q, ret in (('/Assets/pes16/a.ftex', 0), ('common/b.bin', 0), ('/Assets/pes16/c.fmdl', 0), ('common/no_esta.bin', 0), ('common/no_esta2.bin', 0), ('common/roto.bin', 0xffffffff), ('C:/Juego/Data/dt10.cpk', 0), ('#42', 0)):
        a = pide('abrir ' + q); assert a == {'r': ret, 'veces': 1}, (q, a)
    s = lista(lambda s: 'numero 42' in s); g = lambda k: next(x for x in s.splitlines() if k in x)
    assert '=== Liga Master ===' in s and s.count('/Assets/pes16/a.ftex') == 1
    assert 'MOD Caras\ttextura\t5 KB' in g('a.ftex') and 'tambien en: Kits' in g('a.ftex') and 'OJO' not in g('a.ftex')
    assert 'MOD Kits (OJO: otro tamano' in g('b.bin') and 'juego dt36_g4.cpk\tmodelo' in g('c.fmdl') and 'NO ESTA EN LOS PAQUETES' in g('no_esta.')
    assert 'OJO: esta en el mod Kits y el juego no lo encontro' in g('no_esta2')
    assert 'NO SE PUDO ABRIR' in g('roto') and 'archivo de Windows' in g('dt10') and 'juego dt36_g4.cpk' in g('numero 42')
    assert pide('ver')['texto'].startswith('ARCHIVOS (todos)   8 distintos, 3 de mods, 3 con problema '), pide('ver')['texto']
    paso('monitor de archivos: mod, juego, tapado por otro mod, falta, roto y por numero', '(la original corre 1 vez cada vez)'); print('\n'.join('      ' + x for x in s.splitlines()))
    assert pide('rafaga 1500') == {'malos': 0}; s = lista(lambda s: sum('/Assets/rafaga/' in x for x in s.splitlines()) + sum(int(x) for x in re.findall(r'faltan (\d+)', s)) >= 6000 or 'h3/01499' in s and s.count('/Assets/rafaga/') == 6000)
    k = s.count('/Assets/rafaga/'); assert k == 6000 and len(set(re.findall(r'/Assets/rafaga/\S+', s))) == 6000, k; paso('6000 archivos desde 4 hilos: ni uno perdido ni repetido')
    archivos(ARCH.replace('0xB0101418', '0xB0101419')); espera(lambda r: next(m['versiones'] for m in r['vivo']['modulos'] if m['nombre'] == 'archivos') >= 2); lista(lambda s: s.count('monitor de archivos prendido') == 2)
    pide('abrir /Assets/pes16/tras.ftex'); lista(lambda s: 'tras.ftex' in s); x = pide('ver')['texto']; assert ' 6009 distintos, 3 de mods, 3 con problema' in x, x; paso('recargar el monitor: sigue en la misma lista y con la misma cuenta')
    pide('raro'); pide('abrir /Assets/pes16/trasraro.ftex'); s = lista(lambda s: 'trasraro.ftex' in s); assert '/Assets/raro_' in s; paso('nombre con letras invalidas: lo anota y sigue')
    archivos(ARCH.replace('E->leido++; algo = true;', 'E->leido++; algo = true; if (strstr(q.ruta, "explota")) throw 1;')); time.sleep(1.5); pide('abrir /Assets/explota.bin'); r, _ = espera(lambda r: next(m['versiones'] for m in r['vivo']['modulos'] if m['nombre'] == 'archivos') >= 3)
    time.sleep(.5); assert pide('abrir /Assets/pes16/tras2.ftex') == {'r': 0, 'veces': 1}; time.sleep(.3); assert 'tras2' not in lista(lambda s: True); archivos(); lista(lambda s: 'tras2.ftex' in s); paso('error de C++ en el hilo del monitor: se detiene solo el monitor')
    if WIN:
        archivos(ARCH.replace('    const char* pedido =', '    *(volatile int*)8 = 1;\n    const char* pedido =')); time.sleep(1.5); a = pide('abrir /Assets/pes16/x1.ftex'); assert a == {'r': 0, 'veces': 1}, a
        espera(lambda r: 'apagado' in estado(r, 'archivos')); a = pide('abrir /Assets/pes16/x2.ftex'); assert a == {'r': 0, 'veces': 1}; paso('fallo adentro del monitor: el archivo se abre igual, una sola vez, y el monitor se apaga')
        archivos(); espera(lambda r: estado(r, 'archivos') == 'prendido'); pide('abrir /Assets/pes16/x3.ftex'); lista(lambda s: 'x3.ftex' in s); paso('arreglado: vuelve a anotar (no queda trabado en el renglon que fallo)')
    pide('modo 25'); espera(lambda r: 'online' in estado(r, 'archivos')); pide('abrir /Assets/pes16/online.ftex'); time.sleep(.5); pide('modo 8'); espera(lambda r: estado(r, 'archivos') == 'prendido')
    pide('abrir /Assets/pes16/despues.ftex'); s = lista(lambda s: 'despues.ftex' in s); assert 'online.ftex' not in s; paso('en modo online no anota nada')
    os.remove(os.path.join(V, 'archivos.dll')); espera(lambda r: estado(r, 'archivos') == 'borrado'); s = open(os.path.join(V, 'archivos_por_mod.txt'), encoding='utf-8', errors='replace').read()
    print('\n'.join('      ' + x for x in s.splitlines() if x)); assert re.search(r'^60\d\d archivos', s, re.M) and '1\tCaras' in s and 'tapados: Kits' in s and 'NoExiste   <- LA CARPETA NO EXISTE' in s; paso('resumen por mod')
    P.stdin.write('salir\n'); P.stdin.flush(); assert P.wait(10) == 0; paso('el juego cerro normal')
    print('TODO OK (%d)' % n)
finally:
    if P.poll() is None: P.kill()
    elif P.returncode: print('EL JUEGO SE CERRO: codigo', hex(P.returncode & 0xffffffff))
    P.wait(); shutil.rmtree(T, ignore_errors=True)
