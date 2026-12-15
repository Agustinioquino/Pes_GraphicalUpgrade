# (12/12 tc7k1c) fila 622: relieve fino fuera de la luz difusa de la piel. Agrega a un ini (es / en / pt) los sliders x622 / y622 en la
# tarjeta [MenuSkinMicro] (despues de "slider = x94") y, en el ini principal (es), los valores x622 / y622 / w622 despues de "w620 =".
# Uso: python3 menu_622.py <ini> <es|en|pt> [--valores]. Conserva latin-1 y los fines de linea. No repite si ya esta.
import sys
T={"es":["slider = x622 | Relieve fino fuera de la luz difusa | 0 | 2 | En la piel real la luz difusa entra y sale a milímetros: los surcos y poros se ven en el brillo, no como rayas grises en la luz. 1 = como la piel real; 0 = la luz difusa con todo el relieve (como antes). Solo de cerca.",
          "slider = y622 | Ancho del suavizado (mm) | 0.5 | 6 | Hasta qué tamaño de relieve sale de la luz difusa. 2 mm = surcos y poros; la forma de la cara y las arrugas grandes quedan."],
   "en":["slider = x622 | Fine relief out of the diffuse light | 0 | 2 | In real skin diffuse light enters and exits millimetres away: furrows and pores show in the highlight, not as grey lines in the light. 1 = like real skin; 0 = diffuse light with all the relief (as before). Close up only.",
          "slider = y622 | Smoothing width (mm) | 0.5 | 6 | Up to which relief size is taken out of the diffuse light. 2 mm = furrows and pores; the face shape and large wrinkles stay."],
   "pt":["slider = x622 | Relevo fino fora da luz difusa | 0 | 2 | Na pele real a luz difusa entra e sai a milímetros: sulcos e poros aparecem no brilho, não como riscos cinza na luz. 1 = como a pele real; 0 = a luz difusa com todo o relevo (como antes). Só de perto.",
          "slider = y622 | Largura da suavização (mm) | 0.5 | 6 | Até que tamanho de relevo sai da luz difusa. 2 mm = sulcos e poros; a forma do rosto e as rugas grandes ficam."]}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b"\r\n" in b else b"\n"
L=b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuSkinMicro]"]
assert len(i0)==1, "sin tarjeta MenuSkinMicro"
j=i0[0]+1; ix=None; ya=False
while j<len(L) and not L[j].startswith(b"["):
    if L[j].startswith(b"slider = x622"): ya=True
    if L[j].startswith(b"slider = x94"): ix=j
    j+=1
assert ix is not None, "sin slider x94"
if not ya:
    for k,t in enumerate(T[lang]): L.insert(ix+1+k, t.encode("latin1"))
    print("sliders agregados en la linea", ix+2)
else: print("sliders ya estaban")
if "--valores" in sys.argv:
    if any(l.startswith(b"x622 =") for l in L): print("valores ya estaban")
    else:
        k=[i for i,l in enumerate(L) if l.startswith(b"w620 =")]
        assert len(k)>=1, "sin w620"
        add=[b"; (12/12 tc7k1c) 622 relieve fino fuera de la luz difusa de la piel (pes_skindiffn): x fuerza (0 = 1), y radio mm (0 = 2), w on; fila vacia = prendida",
             b"x622 = 1", b"y622 = 2", b"w622 = 1"]
        for m,a in enumerate(add): L.insert(k[0]+1+m, a)
        print("valores agregados despues de la linea", k[0]+1)
open(fn,'wb').write(nl.join(L))
