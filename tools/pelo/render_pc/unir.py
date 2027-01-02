# arma los archivos grandes que vienen en trozos (datos/partes) y revisa todo con md5 contra datos/lista.txt
import os, hashlib, sys
DAT=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'datos'); mal=0
for ln in open(os.path.join(DAT,'lista.txt')):
    if not ln.strip(): continue
    pr=ln.split(); md,rel,n=pr[:3]; n=int(n); pm=pr[3] if len(pr)>3 else '-'; dst=os.path.join(DAT,*rel.split('/'))
    if n>1 and not (os.path.exists(dst) and os.path.getsize(dst)>0):
        os.makedirs(os.path.dirname(dst),exist_ok=True)
        with open(dst+'.tmp','wb') as f:
            for k in range(n): f.write(open(os.path.join(DAT,'partes','%s.parte%02d'%(rel.replace('/','__'),k)),'rb').read())
        os.replace(dst+'.tmp',dst)
    h=hashlib.md5(open(dst,'rb').read()).hexdigest() if os.path.exists(dst) else 'falta'
    ok=h==md
    if not ok and pm!='-' and os.path.exists(dst):      # imagen que la copia volvio a comprimir: vale si los pixeles son los mismos
        from PIL import Image; import numpy as np
        ok=hashlib.md5(np.asarray(Image.open(dst)).tobytes()).hexdigest()==pm
    mal+=not ok; print('OK ' if ok else 'MAL',rel)
if mal: sys.exit('%d archivos con error: mandale a Claude esta lista'%mal)
print('Datos completos. Ya podes borrar la carpeta datos\\partes si queres.')
