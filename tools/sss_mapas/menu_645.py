# (14/12 q6o44g) fila 645: mapas de piel propios de una cara (skinown.cpp): 2 opciones al final de la tarjeta [MenuSkinTrans].
# Uso: python3 menu_645.py <ini> <es|en|pt>. Conserva latin-1; fin de linea por mayoria; no repite.
import sys
T={"es":["choice = x645 | Mapas propios de la cara | Prendido;Apagado | Prendido = si la cara tiene su archivo en PES21FX\\mapas_piel (grosor, curvatura y oclusion horneados afuera con su malla, a 1024), se usa en lugar del grosor que la DLL hornea sola. Hoy solo Messi. Apagado = todas las caras con el horneado automatico.",
         "slider = y645 | Oclusion de la cara | -1 | 1 | Sombra de detalle horneada (aletas y base de la nariz, cuenca del ojo, pliegue de la oreja, comisuras) sobre la luz del sol, solo en caras con mapa propio. 0 cuenta como 0.55; negativo = sin oclusion. | %.2f"],
   "en":["choice = x645 | Face's own maps | On;Off | On = if the face has its file in PES21FX\\mapas_piel (thickness, curvature and occlusion baked offline from its own mesh, 1024), it is used instead of the thickness the DLL bakes by itself. Only Messi today. Off = every face uses the automatic bake.",
         "slider = y645 | Face occlusion | -1 | 1 | Baked detail shadow (nose wings and base, eye socket, ear fold, mouth corners) on sunlight, only on faces with their own map. 0 counts as 0.55; negative = no occlusion. | %.2f"],
   "pt":["choice = x645 | Mapas proprios do rosto | Ligado;Desligado | Ligado = se o rosto tem seu arquivo em PES21FX\\mapas_piel (espessura, curvatura e oclusao assadas fora com sua malha, 1024), ele e usado no lugar da espessura que a DLL assa sozinha. Hoje so o Messi. Desligado = todos os rostos com o automatico.",
         "slider = y645 | Oclusao do rosto | -1 | 1 | Sombra de detalhe assada (asas e base do nariz, orbita do olho, dobra da orelha, cantos da boca) sobre a luz do sol, so em rostos com mapa proprio. 0 conta como 0.55; negativo = sem oclusao. | %.2f"]}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b.count(b"\r\n")*2>b.count(b"\n") else b"\n"
L=[l[:-1] if l.endswith(b"\r") else l for l in b.split(b"\n")] if nl==b"\n" else b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuSkinTrans]"]; assert len(i0)==1, "sin la tarjeta [MenuSkinTrans]"
j=i0[0]+1; last=None; have=set()
while j<len(L) and not L[j].startswith(b"["):
    for t in T[lang]:
        if L[j].startswith(t.split(" | ")[0].encode("latin1")): have.add(t.split(" | ")[0])
    if L[j].startswith(b"slider =") or L[j].startswith(b"choice =") or L[j].startswith(b"toggle ="): last=j
    j+=1
assert last is not None
nuevas=[t for t in T[lang] if t.split(" | ")[0] not in have]
for k,t in enumerate(nuevas): L.insert(last+1+k,t.encode("latin1"))
print("agregadas", len(nuevas), "lineas en la linea", last+2) if nuevas else print("ya estaban")
if lang=="es" and not any(l.startswith(b"x645 =") for l in L):   # solo el ini principal lleva [Constants]
    k=[i for i,l in enumerate(L) if l.startswith(b"w644 =") or l.startswith(b"w643 =") or l.startswith(b"w642 =")]
    assert k, "sin w642 en el ini (instalar antes el grosor horneado)"
    for n,t in enumerate([b"; (14/12 q6o44g) MAPAS DE PIEL PROPIOS DE UNA CARA (fila 645; skinown.cpp, PES21FX\\mapas_piel\\<id>.dds): x = 1 apaga,",
                          b"; y fuerza de la oclusion horneada (0 = 0.55; negativo = sin oclusion)",
                          b"x645 = 0", b"y645 = 0", b"z645 = 0", b"w645 = 0"]): L.insert(max(k)+1+n, t)
    print("fila 645 agregada")
open(fn,'wb').write(nl.join(L))
