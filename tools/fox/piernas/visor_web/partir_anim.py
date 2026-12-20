# (19/12) el visor publicado no admite archivos de mas de 32 MiB: anim.json (55 clips) se parte en anim.json (lo comun + parte de los
# clips) y anim2.json, anim3.json ... (el resto), cada uno de menos de 24 MB. index.html los junta al cargar (a.partes).
# Uso: partir_anim.py <carpeta del visor>   (correrlo UNA vez despues de animar.py / armar_datos.py: parte un anim.json entero)
import json, sys, os
O = sys.argv[1]; a = json.load(open(O + 'anim.json')); assert 'partes' not in a, 'anim.json ya estaba partido: volver a correr animar'
ks = list(a['clips']); tam = {k: len(json.dumps(a['clips'][k], separators=(',', ':'))) for k in ks}
n = max(2, -(-sum(tam.values()) // 22_000_000)); grupos = [{} for _ in range(n)]; ac = 0; tot = sum(tam.values())
for k in ks:
    grupos[min(n - 1, int(ac / tot * n))][k] = a['clips'][k]; ac += tam[k]
a['clips'] = grupos[0]; a['partes'] = n
json.dump(a, open(O + 'anim.json', 'w'), separators=(',', ':'))
for i in range(1, n): json.dump({'clips': grupos[i]}, open(O + 'anim%d.json' % (i + 1), 'w'), separators=(',', ':'))
print(', '.join('%s %.1f MB (%d clips)' % (f, os.path.getsize(O + f) / 1e6, len(g)) for f, g in zip(['anim.json'] + ['anim%d.json' % (i + 1) for i in range(1, n)], grupos)))
