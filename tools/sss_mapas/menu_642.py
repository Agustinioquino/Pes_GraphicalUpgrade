# (14/12 tc7k1c) fila 642: grosor y curvatura horneados de la piel, 4 opciones al final de la tarjeta [MenuSkinTrans] ("Contraluz de la piel").
# Uso: python3 menu_642.py <ini> <es|en|pt>. Conserva latin-1; fin de linea por mayoria (los menu_en / pt vivos son LF); no repite.
import sys
T={"es":["choice = x642 | Grosor horneado del modelo | Prendido;Apagado | Prendido = un mapa horneado de la cara del juego (rayos hacia adentro desde cada punto de la piel: oreja 3 a 6 mm, aleta de la nariz 5, labios 10, mejilla mas de 3 cm) da el grosor donde la luz no lo puede medir (sol libre, Editar, lejos de la camara) y no salta al mover la camara. Apagado = solo la medida del sol, como antes.",
         "slider = y642 | Horneado contra medido | 0 | 1 | Cuanto pesa el mapa horneado donde tambien hay medida del sol. 0.5 = mitad y mitad; 1 = solo el horneado (lo mas estable); 0 cuenta como 0.5. | %.2f",
         "slider = z642 | Curvatura del modelo | 0 | 1 | La difusion del borde de sombra depende de la curvatura (nariz, labios y orejas difunden mas). 1 = curvatura horneada del modelo (sin el temblor de los poros); 0 cuenta como 1. | %.2f",
         "choice = w642 | Grosor de cada cara | Prendido;Apagado | Prendido = la DLL hornea en el juego el grosor y la curvatura de CADA cara con su propia malla (Dream Patch, convertidas, editadas): orejas, nariz y labios de esa cara, no los de la plantilla. Tarda menos de un segundo por cara en un hilo aparte; mientras tanto usa el mapa de la plantilla. Apagado = solo el mapa de la plantilla de Konami."],
   "en":["choice = x642 | Baked thickness from the model | On;Off | On = a map baked from the game's face model (rays inward from each skin point: ear 3 to 6 mm, nose wing 5, lips 10, cheek over 3 cm) gives the thickness where light cannot measure it (free sun, Edit mode, far from the camera) and does not jump when the camera moves. Off = only the sun measurement, as before.",
         "slider = y642 | Baked vs measured | 0 | 1 | How much the baked map counts where there is also a sun measurement. 0.5 = half and half; 1 = baked only (most stable); 0 counts as 0.5. | %.2f",
         "slider = z642 | Curvature from the model | 0 | 1 | Shadow-edge scattering depends on curvature (nose, lips and ears scatter more). 1 = baked model curvature (no pore flicker); 0 counts as 1. | %.2f",
         "choice = w642 | Per-face thickness | On;Off | On = the DLL bakes in game the thickness and curvature of EACH face from its own mesh (Dream Patch, converted, edited faces): that face's ears, nose and lips, not the template's. Takes under a second per face on a background thread; meanwhile the template map is used. Off = only the Konami template map."],
   "pt":["choice = x642 | Espessura assada do modelo | Ligado;Desligado | Ligado = um mapa assado do modelo de rosto do jogo (raios para dentro a partir de cada ponto da pele: orelha 3 a 6 mm, asa do nariz 5, labios 10, bochecha mais de 3 cm) da a espessura onde a luz nao consegue medir (sol livre, Editar, longe da camera) e nao pula ao mover a camera. Desligado = so a medida do sol, como antes.",
         "slider = y642 | Assado contra medido | 0 | 1 | Quanto pesa o mapa assado onde tambem ha medida do sol. 0.5 = metade e metade; 1 = so o assado (mais estavel); 0 conta como 0.5. | %.2f",
         "slider = z642 | Curvatura do modelo | 0 | 1 | A difusao da borda da sombra depende da curvatura (nariz, labios e orelhas difundem mais). 1 = curvatura assada do modelo (sem o tremor dos poros); 0 conta como 1. | %.2f",
         "choice = w642 | Espessura de cada rosto | Ligado;Desligado | Ligado = a DLL assa no jogo a espessura e a curvatura de CADA rosto com a sua propria malha (Dream Patch, convertidos, editados): orelhas, nariz e labios desse rosto, nao os do modelo base. Leva menos de um segundo por rosto numa linha separada; enquanto isso usa o mapa do modelo base. Desligado = so o mapa do modelo base da Konami."]}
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
nuevas=[t for t in T[lang] if t.split(" | ")[0] not in have]   # no repite (14/12 v2: la linea de w642 se agrega sola si faltaba)
for k,t in enumerate(nuevas): L.insert(last+1+k,t.encode("latin1"))
print("agregadas", len(nuevas), "lineas en la linea", last+2) if nuevas else print("ya estaban")
if lang=="es" and not any(l.startswith(b"x642 =") for l in L):   # solo el ini principal lleva [Constants]
    k=[i for i,l in enumerate(L) if l.startswith(b"w640 =")]
    assert k, "sin w640 en el ini (instalar antes el menu de hebras desde tarjetas)"
    for n,t in enumerate([b"; (14/12 tc7k1c) GROSOR Y CURVATURA HORNEADOS DE LA PIEL (fila 642; skinthk.cpp + pes_skinthk.hlsli): x = 1 apaga, y horneado contra",
                          b"; medido (0.5 mitad y mitad, 1 solo horneado), z curvatura del modelo (1 = horneada, negativo = la de pantalla), w = 1 sin el",
                          b"; horneado de cada cara en el juego (skinbake.cpp: solo el mapa de la plantilla)",
                          b"x642 = 0", b"y642 = 0.5", b"z642 = 1", b"w642 = 0"]): L.insert(k[0]+1+n, t)
    print("fila 642 agregada")
open(fn,'wb').write(nl.join(L))
