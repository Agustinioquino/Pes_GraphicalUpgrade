# (19/12) el visor publicado no admite archivos de mas de 32 MiB: anim.json (55 clips, 45 MB) se parte en anim.json (lo comun + la
# primera mitad de los clips) y anim2.json (el resto). index.html los junta al cargar. Uso: partir_anim.py <carpeta del visor>
import json, sys, os
O = sys.argv[1]; a = json.load(open(O + 'anim.json')); ks = list(a['clips']); tam = {k: len(json.dumps(a['clips'][k])) for k in ks}
tot = sum(tam.values()); ac = 0; uno = {}; dos = {}
for k in ks:
    (uno if ac < tot / 2 else dos)[k] = a['clips'][k]; ac += tam[k]
a['clips'] = uno; a['partes'] = 2
json.dump(a, open(O + 'anim.json', 'w'), separators=(',', ':')); json.dump({'clips': dos}, open(O + 'anim2.json', 'w'), separators=(',', ':'))
print('anim.json %.1f MB (%d clips), anim2.json %.1f MB (%d clips)' % (os.path.getsize(O + 'anim.json') / 1e6, len(uno), os.path.getsize(O + 'anim2.json') / 1e6, len(dos)))
