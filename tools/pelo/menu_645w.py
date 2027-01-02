# (14/12 q6o44g) w645: translucidez real del pelo (pes_hair_bsdf.hlsli). Una linea al final de la tarjeta [MenuHairFiber].
# Uso: python3 menu_645w.py <ini> <es|en|pt>. Conserva latin-1 y el fin de linea; no repite.
import sys
T={"es":"choice = w645 | Translucidez real del pelo | Prendido;Apagado | Con el sol detrás o de costado la luz se dispersa entre muchas fibras y enciende el mechón entero del lado contrario al sol, no solo el contorno, y sale más cálida (dorada / cobriza) cuanto más pelo cruzó, como en el pelo real. Casi nada en el pelo negro. La fuerza es la de \"Luz que atraviesa el pelo\". Apagado = la cuenta de antes (solo el halo fino).",
   "en":"choice = w645 | Real hair translucency | On;Off | With the sun behind or to the side, light scatters through many fibres and lights the whole lock on the side away from the sun, not only the outline, and it comes out warmer (golden / copper) the more hair it crossed, like real hair. Almost nothing on black hair. Strength follows \"Light through the hair\". Off = previous math (thin halo only).",
   "pt":"choice = w645 | Translucidez real do cabelo | Ligado;Desligado | Com o sol atrás ou de lado a luz se espalha entre muitas fibras e acende a mecha inteira do lado oposto ao sol, não só o contorno, e sai mais quente (dourada / cobre) quanto mais cabelo atravessou, como no cabelo real. Quase nada no cabelo preto. A força é a de \"Luz que atravessa o cabelo\". Desligado = a conta de antes (só o halo fino)."}
p,lang=sys.argv[1],sys.argv[2]; raw=open(p,"rb").read(); nl=b"\r\n" if raw.count(b"\r\n")>raw.count(b"\n")/2 else b"\n"; L=raw.split(nl)
if any(l.startswith(b"choice = w645") for l in L): print("ya estaba"); sys.exit(0)
i=[n for n,l in enumerate(L) if l.strip()==b"[MenuHairFiber]"]
if not i: print("no encuentro [MenuHairFiber]"); sys.exit(1)
k=i[0]+1
while k<len(L) and L[k].strip() and not L[k].startswith(b"["): k+=1
L.insert(k,T[lang].encode("latin-1")); open(p,"wb").write(nl.join(L)); print("linea w645 agregada en",p)
