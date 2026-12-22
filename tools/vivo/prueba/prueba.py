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
LUZ = '0x' + Q.get(timeout=20).split()[1]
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
    a = pide('ver'); v0 = next(m for m in a['vivo']['modulos'] if m['nombre'] == 'prueba')['versiones']
    for i in range(40): pide('http POST /api/vivo/recargar m=prueba'); time.sleep(.05)
    r, _ = espera(lambda r: next(m for m in r['vivo']['modulos'] if m['nombre'] == 'prueba')['versiones'] >= v0 + 35 and cerca(r['luz'], .8))
    assert r['raras'] == 0; paso('40 recargas seguidas con otro hilo adentro', '(%d llamadas, 0 valores raros)' % r['llamadas'])
    os.remove(os.path.join(V, 'prueba.dll')); espera(lambda r: cerca(r['luz'], 1.0)); paso('borrar el archivo descarga el modulo y vuelve lo original')
    P.stdin.write('salir\n'); P.stdin.flush(); assert P.wait(10) == 0; paso('el juego cerro normal')
    print('TODO OK (%d)' % n)
finally:
    if P.poll() is None: P.kill()
    elif P.returncode: print('EL JUEGO SE CERRO: codigo', hex(P.returncode & 0xffffffff))
    P.wait(); shutil.rmtree(T, ignore_errors=True)
