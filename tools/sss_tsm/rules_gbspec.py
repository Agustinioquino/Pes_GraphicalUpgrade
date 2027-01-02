# (12/12 tc7k1c b) agrega a un PES21FX_rules.ini (vivo o del repo) el G-buffer de material para la luz global del estadio:
#  - en las reglas de las 5 pasadas del sol (a748 b8a2 d514 de64 e9c1): "ref_srv = 1 GbSpec" despues de "ref_srv = 3 ShadowMap"
#  - en la regla fda6da09737592b1: "srv = 9 GbSpec" despues de su primera linea
# Uso: python3 rules_gbspec.py <rules.ini>. Conserva latin-1 y fines de linea; no repite.
import sys
fn=sys.argv[1]; b=open(fn,'rb').read(); nl=b"\r\n" if b"\r\n" in b else b"\n"; L=b.split(nl)
sun=[b"a748f426e9b978cc",b"b8a29991599380d3",b"d51409f5f8d54cbd",b"de643fcb8d6a6bea",b"e9c13241d7bc9625"]
def block(h):
    i=[k for k,l in enumerate(L) if l.strip()==b"[rule "+h+b"]"]; assert len(i)==1, h
    j=i[0]+1
    while j<len(L) and not L[j].startswith(b"["): j+=1
    return i[0],j
for h in sun:
    a,z=block(h)
    if any(L[k].strip()==b"ref_srv = 1 GbSpec" for k in range(a,z)): continue
    k=[k for k in range(a,z) if L[k].strip()==b"ref_srv = 3 ShadowMap"]; assert k, h
    L.insert(k[0]+1,b"ref_srv = 1 GbSpec"); print("GbSpec en", h.decode())
a,z=block(b"fda6da09737592b1")
if not any(L[k].strip()==b"srv = 9 GbSpec" for k in range(a,z)):
    L.insert(a+1,b"srv = 9 GbSpec"); print("srv 9 en fda6")
open(fn,'wb').write(nl.join(L))
