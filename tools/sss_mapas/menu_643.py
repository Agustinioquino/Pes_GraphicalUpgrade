# (14/12 tc7k1c) fila 643: SSS de pantalla, color que viaja con la luz y alcance por zona: 4 opciones al final de la tarjeta [MenuSSSS].
# Uso: python3 menu_643.py <ini> <es|en|pt>. Conserva latin-1; fin de linea por mayoria; no repite.
import sys
T={"es":["choice = x643 | Color que viaja con la luz | Prendido;Apagado | Prendido = parte de la textura de la cara entra con la luz y viaja bajo la piel (GPU Gems 3 de NVIDIA, Weyrich 2006): el rojo de la sangre de al lado tine el borde de la sombra y las manchas chicas se ablandan. El tono final de la piel no cambia. Apagado = la textura se pone entera al final, como antes.",
         "slider = y643 | Mezcla antes / despues | 0 | 1 | Cuanto de la textura entra con la luz. 0.5 = la capa fina de arriba que la luz cruza al entrar y al salir (lo fisico); mas = piel mas suave y con mas color corrido; 0 cuenta como 0.5. | %.2f",
         "choice = w643 | Alcance por zona | Prendido;Apagado | Prendido = el grosor y la curvatura horneados de cada cara dicen cuanto viaja la luz en cada zona (como el mapa DMFP de RenderMan): orejas y aletas de la nariz difunden mas, lo pegado al hueso (tabique, ceja, menton, pomulo) menos y mas nitido. Apagado = casi igual en toda la cara, como antes.",
         "slider = z643 | Fuerza del alcance por zona | 0 | 1 | 1 = completo; 0 cuenta como 1. | %.2f"],
   "en":["choice = x643 | Color travels with light | On;Off | On = part of the face texture enters with the light and travels under the skin (NVIDIA GPU Gems 3, Weyrich 2006): blood red from nearby tints the shadow edge and small blotches soften. The final skin tone does not change. Off = the texture is applied fully at the end, as before.",
         "slider = y643 | Pre / post mix | 0 | 1 | How much of the texture enters with the light. 0.5 = the thin top layer light crosses going in and out (physical); more = softer skin with more color bleed; 0 counts as 0.5. | %.2f",
         "choice = w643 | Scatter distance by area | On;Off | On = each face's baked thickness and curvature set how far light travels per area (like RenderMan's DMFP map): ears and nose wings scatter more, areas close to bone (nose bridge, brow, chin, cheekbone) less and sharper. Off = almost the same everywhere, as before.",
         "slider = z643 | Scatter by area strength | 0 | 1 | 1 = full; 0 counts as 1. | %.2f"],
   "pt":["choice = x643 | Cor que viaja com a luz | Ligado;Desligado | Ligado = parte da textura do rosto entra com a luz e viaja sob a pele (GPU Gems 3 da NVIDIA, Weyrich 2006): o vermelho do sangue ao lado tinge a borda da sombra e as manchas pequenas suavizam. O tom final da pele nao muda. Desligado = a textura entra inteira no final, como antes.",
         "slider = y643 | Mistura antes / depois | 0 | 1 | Quanto da textura entra com a luz. 0.5 = a camada fina de cima que a luz cruza ao entrar e ao sair (o fisico); mais = pele mais suave e com mais cor espalhada; 0 conta como 0.5. | %.2f",
         "choice = w643 | Alcance por zona | Ligado;Desligado | Ligado = a espessura e a curvatura assadas de cada rosto dizem quanto a luz viaja em cada zona (como o mapa DMFP do RenderMan): orelhas e asas do nariz difundem mais, o que esta perto do osso (septo, sobrancelha, queixo, maca do rosto) menos e mais nitido. Desligado = quase igual no rosto todo, como antes.",
         "slider = z643 | Forca do alcance por zona | 0 | 1 | 1 = completo; 0 conta como 1. | %.2f"]}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b.count(b"\r\n")*2>b.count(b"\n") else b"\n"
L=[l[:-1] if l.endswith(b"\r") else l for l in b.split(b"\n")] if nl==b"\n" else b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuSSSS]"]; assert len(i0)==1, "sin la tarjeta [MenuSSSS]"
j=i0[0]+1; last=None; have=set()
while j<len(L) and not L[j].startswith(b"["):
    for t in T[lang]:
        if L[j].startswith(t.split(" | ")[0].encode("latin1")): have.add(t.split(" | ")[0])
    if L[j].startswith(b"slider =") or L[j].startswith(b"choice =") or L[j].startswith(b"toggle ="): last=j
    j+=1
assert last is not None
nuevas=[t for t in T[lang] if t.split(" | ")[0] not in have]   # no repite (14/12 v2: la linea de w642 se agrega sola si faltaba)
for k,t in enumerate(nuevas): L.insert(last+1+k,t.encode("latin1"))
print("agregadas", len(nuevas), "lineas en la linea", last+2) if nuevas else print("ya estaban")
if lang=="es" and not any(l.startswith(b"x643 =") for l in L):   # solo el ini principal lleva [Constants]
    k=[i for i,l in enumerate(L) if l.startswith(b"w642 =")]
    assert k, "sin w642 en el ini (instalar antes el grosor horneado)"
    for n,t in enumerate([b"; (14/12 tc7k1c) SSS DE PANTALLA (fila 643; pes_sss_real.hlsli, GPU Gems 3 cap. 14 y RenderMan): x = 1 apaga el color que viaja",
                          b"; con la luz (textura antes y despues de difundir), y mezcla (0 = 0.5), z fuerza del alcance por zona (0 = 1), w = 1 apaga el",
                          b"; alcance por zona (grosor y curvatura horneados de cada cara)",
                          b"x643 = 0", b"y643 = 0.5", b"z643 = 1", b"w643 = 0"]): L.insert(k[0]+1+n, t)
    print("fila 643 agregada")
open(fn,'wb').write(nl.join(L))
