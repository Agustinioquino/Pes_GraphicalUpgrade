#!/usr/bin/env python3
"""vivo.py - compila los modulos en vivo de PES21FX y habla con el juego abierto.
  python vivo.py mirar  <carpeta PES21FX>     compila cada .cpp de PES21FX\\vivo\\fuente cuando se guarda (Ctrl+C corta)
  python vivo.py estado                       modulos y variables
  python vivo.py var <modulo.variable> <v>    cambia una variable      |  deshacer  |  recargar [modulo]
  python vivo.py cambios                      lo que esta movido y como estaba  |  apagar <modulo>  |  como_estaba
Compilador: zig (python -m pip install ziglang==0.13.0): una carpeta de Python, sin Visual Studio."""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
AQUI = os.path.dirname(os.path.abspath(__file__)); PANEL = 'http://127.0.0.1:21021'
def sdk():
    for d in (os.path.join(AQUI, 'sdk'), os.path.join(AQUI, '..', '..', 'src', 'vivo')):
        if os.path.exists(os.path.join(d, 'vivo_api.h')): return d
    sys.exit('falta vivo_api.h')
def compilar(fuente, salida, extra=()):
    """compila a un archivo aparte y recien si salio bien reemplaza la DLL: un error nunca toca la version que anda"""
    tmp = salida + '.nuevo'; base = ['-shared', '-O2', '-std=c++17', '-I', sdk(), *extra, fuente, '-o', tmp]
    cmd = [sys.executable, '-m', 'ziglang', 'c++', '-target', 'x86_64-windows-gnu', '-fms-extensions', '-fno-sanitize=undefined', '-s', *base] if os.name == 'nt' else ['g++', '-fPIC', *base]
    r = subprocess.run(cmd, capture_output=True, text=True, errors='replace')
    if r.returncode or not os.path.exists(tmp): return False, r.stderr + r.stdout
    for _ in range(40):
        try: os.replace(tmp, salida); return True, r.stderr
        except PermissionError: time.sleep(0.05)   # el juego la esta copiando
    return False, 'no se pudo reemplazar ' + salida
def mirar(fx):
    vivo = os.path.join(fx, 'vivo'); src = os.path.join(vivo, 'fuente')
    if not os.path.isdir(src): sys.exit('no existe ' + src)
    visto = {}; print('mirando', src, flush=True)
    while True:
        try: ms = {f: os.path.getmtime(os.path.join(src, f)) for f in os.listdir(src) if f.endswith(('.cpp', '.h'))}
        except OSError: time.sleep(0.3); continue
        h = max([m for f, m in ms.items() if f.endswith('.h')], default=0)
        for f, m in sorted(ms.items()):
            if not f.endswith('.cpp') or visto.get(f) == (m, h): continue
            visto[f] = (m, h); dll = os.path.join(vivo, f[:-4] + '.dll')
            if os.path.exists(dll) and os.path.getmtime(dll) > max(m, h): continue
            t = time.time(); ok, err = compilar(os.path.join(src, f), dll)
            print('%s %s: %s' % (time.strftime('%H:%M:%S'), f, 'listo en %.1f s' % (time.time() - t) if ok else 'NO COMPILA (sigue la version anterior)\n' + err), flush=True)
        time.sleep(0.2)
def panel(ruta, post=False):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(PANEL + ruta, data=b'' if post else None), timeout=5).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
    except OSError: sys.exit('el juego no contesta en ' + PANEL + ' (cerrado, o panel apagado en el ini)')
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['mirar'] and len(a) == 2:
        try: mirar(a[1])
        except KeyboardInterrupt: pass
    elif a == ['estado']: print(json.dumps(panel('/api/vivo'), indent=1, ensure_ascii=False))
    elif a[:1] == ['var'] and len(a) == 3: print(panel('/api/vivo/var?' + urllib.parse.urlencode({'n': a[1], 'v': a[2]}), True))
    elif a == ['deshacer']: print(panel('/api/vivo/deshacer', True))
    elif a == ['cambios']:
        for c in panel('/api/vivo')['cambios']: print('%s: %s  %g -> %g' % (c['quien'], c['que'], c['antes'], c['ahora']))
    elif a[:1] == ['apagar'] and len(a) == 2: print(panel('/api/vivo/apagar?m=' + a[1], True))
    elif a == ['como_estaba']: print(panel('/api/vivo/como_estaba', True))
    elif a[:1] == ['recargar']: print(panel('/api/vivo/recargar?m=' + (a[1] if len(a) > 1 else ''), True))
    else: print(__doc__)
