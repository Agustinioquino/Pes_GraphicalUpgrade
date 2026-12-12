# (12/12 tc7k1c) agrega la opcion z618 (como se mide el grosor de la contraluz) a la tarjeta [MenuSkinTrans] de un ini (es / en / pt).
# Uso: python3 menu_z618.py <ini> <es|en|pt> [--z64 1]   (--z64 cambia el valor de z64 si esta en el archivo). Conserva latin-1 y los fines de linea.
import sys
T={"es":"choice = z618 | Cómo se mide el grosor | En el modelo, punto por punto;Como antes (un promedio) | En el modelo = para cada punto de piel a la sombra se leen 19 puntos del lado que recibe el sol y la distancia real por dentro hasta cada uno: orejas, aletas de la nariz y dedos se encienden según su grosor en cada lugar, sin manchas, y se ve más mirando hacia el sol. Como antes = un solo grosor promediado, para comparar.",
   "en":"choice = z618 | How thickness is measured | On the model, point by point;As before (one average) | On the model = for each skin point in shadow, 19 points on the sunlit side are read with the real distance through the flesh to each one: ears, nose wings and fingers light up according to their thickness at every spot, without blotches, and more when looking towards the sun. As before = a single averaged thickness, to compare.",
   "pt":"choice = z618 | Como a espessura é medida | No modelo, ponto por ponto;Como antes (uma média) | No modelo = para cada ponto de pele na sombra são lidos 19 pontos do lado que recebe o sol e a distância real por dentro até cada um: orelhas, asas do nariz e dedos acendem conforme a espessura em cada lugar, sem manchas, e mais olhando para o sol. Como antes = uma só espessura média, para comparar."}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b"\r\n" in b else b"\n"
L=b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuSkinTrans]"]
assert len(i0)==1, "sin tarjeta MenuSkinTrans"
j=i0[0]+1; iz=None
while j<len(L) and not L[j].startswith(b"["):
    if L[j].startswith(b"choice = z618"): print("ya estaba"); iz=-1
    if L[j].startswith(b"slider = z64") and iz is None: iz=j
    j+=1
assert iz is not None, "sin slider z64"
if iz>=0: L.insert(iz+1, T[lang].encode("latin1")); print("agregada en la linea", iz+2)
if "--z64" in sys.argv:
    v=sys.argv[sys.argv.index("--z64")+1].encode()
    k=[i for i,l in enumerate(L) if l.startswith(b"z64 =") or l.startswith(b"z64=")]
    assert len(k)>=1, "sin z64"
    print("z64:", L[k[0]].decode(), "->", v.decode()); L[k[0]]=b"z64 = "+v
open(fn,'wb').write(nl.join(L))
