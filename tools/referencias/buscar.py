#!/usr/bin/env python3
"""Buscador de referencias para modelar (24/12, Agustin: "seas capaz de buscar referencias, de buscar imagenes, de modelar").
Junta imagenes con licencia libre de varias fuentes en una carpeta y arma una lamina numerada con autor y licencia.

  python3 buscar.py <carpeta> "forearm muscles" "flexed arm" [--fuentes commons,wellcome,openverse,sketchfab,polyhaven,ambientcg] [--n 12]
  python3 buscar.py <carpeta> --lamina 3,7,12        rehace la lamina solo con las elegidas (despues de mirarlas)

Salida: imagenes NNN.jpg, creditos.json (titulo, autor, licencia, pagina, fuente, busqueda) y lamina.jpg.
Reglas: solo licencias que dejan usar y citar; lo que no declara licencia queda afuera. Si un sitio pide esperar (429) se lo deja y se
sigue con los demas: no se insiste. Las imagenes son para MIRAR y medir proporciones; para sacar forma o textura de una hay que
respetar su licencia (BY: poner el autor; NC / ND: solo mirar)."""
import argparse, html, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageOps
UA = {'User-Agent': 'ReferenceSearch/1.0'}
LIBRES = re.compile(r'(cc|creative commons|public domain|pdm|cc0|attribution)', re.I)

class Espera(Exception): pass
def bajar(u, seg=30):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=seg).read()
    except urllib.error.HTTPError as e:
        if e.code == 429: raise Espera('pide esperar (429)')
        raise
def js(u, **q): return json.loads(bajar(u + ('?' + urllib.parse.urlencode(q) if q else '')))
def limpio(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', str(s or '')))).strip()

# cada fuente devuelve dicts: titulo, autor, licencia, pagina, img
def commons(q, n):
    d = js('https://commons.wikimedia.org/w/api.php', action='query', format='json', maxlag=5, generator='search', gsrnamespace=6, gsrlimit=n,
           gsrsearch=q + ' filetype:bitmap', prop='imageinfo', iiprop='url|size|extmetadata', iiurlwidth=1280, iiextmetadatafilter='LicenseShortName|Artist')
    for p in sorted(d.get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)):
        i = p['imageinfo'][0]; m = i.get('extmetadata', {})
        yield dict(titulo=p['title'][5:], autor=limpio(m.get('Artist', {}).get('value')), licencia=limpio(m.get('LicenseShortName', {}).get('value')), pagina=i['descriptionurl'], img=i.get('thumburl') or i['url'])
def openverse(q, n):
    for r in js('https://api.openverse.org/v1/images/', q=q, page_size=min(n, 20))['results']:
        yield dict(titulo=r['title'], autor=r.get('creator') or '', licencia='CC ' + r['license'].upper() + ' ' + (r.get('license_version') or ''), pagina=r['foreign_landing_url'], img=r['url'])
def wellcome(q, n):
    for r in js('https://api.wellcomecollection.org/catalogue/v2/images', query=q, pageSize=n)['results']:
        s = r['source']; b = r['thumbnail']['url'].replace('/info.json', ''); yield dict(titulo=s['title'], autor='Wellcome Collection', licencia=r['thumbnail']['license']['label'], pagina='https://wellcomecollection.org/works/%s/images?id=%s' % (s['id'], r['id']), img=b + '/full/1280,/0/default.jpg')
def sketchfab(q, n):
    for r in js('https://sketchfab.com/v3/search', type='models', q=q, downloadable='true', count=min(n, 24))['results']:
        t = max(r['thumbnails']['images'], key=lambda x: x['width'])
        yield dict(titulo='[3D] %s (%s caras)' % (r['name'], r.get('faceCount')), autor=r['user']['username'], licencia=(r.get('license') or {}).get('label', ''), pagina=r['viewerUrl'], img=t['url'])
def polyhaven(q, n):
    pal = q.lower().split(); k = 0
    for a, r in js('https://api.polyhaven.com/assets').items():
        tx = ' '.join([r['name']] + r.get('tags', []) + r.get('categories', [])).lower()
        if all(p in tx for p in pal) and k < n: k += 1; yield dict(titulo='[%s] %s' % (('HDRI', 'textura', '3D')[r['type']], r['name']), autor=', '.join(r.get('authors', {})), licencia='CC0', pagina='https://polyhaven.com/a/' + a, img='https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=1024' % a)
def ambientcg(q, n):
    for r in js('https://ambientcg.com/api/v2/full_json', q=q, limit=n, include='imageData')['foundAssets']:
        im = r.get('previewImage') or {}
        if im: yield dict(titulo='[textura] ' + r['assetId'], autor='ambientCG', licencia='CC0', pagina=r.get('shortLink', ''), img=im.get('1024-PNG') or im.get('512-PNG') or list(im.values())[-1])
FUENTES = dict(commons=commons, wellcome=wellcome, openverse=openverse, sketchfab=sketchfab, polyhaven=polyhaven, ambientcg=ambientcg)

def abrir(b):
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(b)))
    if im.mode in ('RGBA', 'LA', 'P'): im = im.convert('RGBA'); f = Image.new('RGBA', im.size, (235, 235, 235, 255)); im = Image.alpha_composite(f, im)
    return im.convert('RGB')
def lamina(carpeta, cred, elegidas=None, col=5, w=420, h=400):
    c = [x for x in cred if elegidas is None or x['n'] in elegidas]
    if not c: print('sin imagenes para la lamina'); return
    fi = (len(c) + col - 1) // col; O = Image.new('RGB', (col * w, fi * (h + 48)), (24, 24, 26)); D = ImageDraw.Draw(O)
    for i, x in enumerate(c):
        im = Image.open(os.path.join(carpeta, x['archivo'])); im.thumbnail((w - 10, h - 6), Image.LANCZOS); X, Y = (i % col) * w, (i // col) * (h + 48)
        O.paste(im, (X + (w - im.width) // 2, Y + (h - im.height) // 2)); t = lambda s, k: s.encode('latin-1', 'replace').decode('latin-1')[:k]
        D.text((X + 6, Y + h + 2), '%d  %s' % (x['n'], t(x['titulo'], 58)), fill=(255, 226, 120)); D.text((X + 6, Y + h + 18), t(x['autor'], 62), fill=(200, 200, 200)); D.text((X + 6, Y + h + 32), t(x['licencia'], 62), fill=(150, 190, 150))
    O.save(os.path.join(carpeta, 'lamina.jpg'), quality=88); print('lamina.jpg con', len(c))
def main():
    a = argparse.ArgumentParser(); a.add_argument('carpeta'); a.add_argument('buscar', nargs='*'); a.add_argument('--fuentes', default=','.join(FUENTES)); a.add_argument('--n', type=int, default=12); a.add_argument('--min', type=int, default=500, help='lado mayor minimo en pixeles'); a.add_argument('--lamina')
    a = a.parse_args(); os.makedirs(a.carpeta, exist_ok=True); pc = os.path.join(a.carpeta, 'creditos.json'); cred = json.load(open(pc)) if os.path.exists(pc) else []
    if a.lamina: return lamina(a.carpeta, cred, {int(x) for x in a.lamina.split(',')})
    vistas = {x['pagina'] for x in cred}; caidas = {}
    for q in a.buscar:
        for f in a.fuentes.split(','):
            if f in caidas: continue
            k = 0
            try:
                for r in FUENTES[f](q, a.n):
                    if r['pagina'] in vistas or not LIBRES.search(r['licencia'] or ''): continue
                    try: im = abrir(bajar(r['img']))
                    except Espera: raise
                    except Exception as e:
                        if 'Tunnel' in str(e): raise
                        continue
                    if max(im.size) < a.min: continue
                    im.thumbnail((1600, 1600), Image.LANCZOS); n = 1 + max([x['n'] for x in cred], default=0); r.update(n=n, archivo='%03d.jpg' % n, fuente=f, busqueda=q); im.save(os.path.join(a.carpeta, r['archivo']), quality=90)
                    cred.append(r); vistas.add(r['pagina']); k += 1; time.sleep(1.0)
            except Exception as e: caidas[f] = str(e)[:110]
            print('%-10s %-34s %d' % (f, q, k), ('(%s)' % caidas[f]) if f in caidas else '')
            json.dump(cred, open(pc, 'w'), ensure_ascii=False, indent=1)
    lamina(a.carpeta, cred)
if __name__ == '__main__': main()
