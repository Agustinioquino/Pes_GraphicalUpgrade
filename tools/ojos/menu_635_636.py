# (14/12 68b8mw, Agustin 08:01: "donde estan las opciones de ojos en el menu insert") tarjeta nueva [MenuEyesV2] en la seccion Cara
# (antes de [MenuBrows]) con las filas 636 (ojos v2, fccd955f) y 635 (pestanas 3D: perfil de la original y luz que las atraviesa).
# Uso: python3 menu_635_636.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T = {
 "es": ["[MenuEyesV2]", "section = Cara", "title = Ojos v2 y pestañas 3D",
  "desc = Lo nuevo del ojo (iris que sigue la luz, sombra del párpado, anillo del iris) y de las pestañas con pelos 3D. En 0 todo queda como viene.",
  "choice = x636 | Ojos v2 | Sí;No | No = vuelve al ojo anterior (sin la claridad del iris según la luz, sin la sombra del párpado nueva, sin anillo).",
  "slider = y636 | Sombra del párpado sobre el ojo | 0 | 2 | 0 o 1 = normal; 2 = el doble. | %.2f",
  "slider = z636 | Claridad del iris con luz | 0 | 2 | Cuánto se aclara y se ve el color del iris cuando le da la luz. 0 o 1 = normal. | %.2f",
  "slider = w636 | Anillo del iris | -1 | 3 | Borde suave y oscuro del iris. 0 o 1 = normal, 2 = doble, negativo = apagado. | %.2f",
  "choice = y635 | Pestañas copian la original | Sí;No | Sí = cada cara pone sus pelos donde su textura original pinta pestañas (cantidad, largo y mechones). No = parejas en todas las caras.",
  "slider = z635 | Luz que atraviesa las pestañas | -1 | 2 | A contraluz el pelo deja pasar la luz (punta más clara y cálida). 0 o 1 = normal, negativo = apagado. | %.2f", ""],
 "en": ["[MenuEyesV2]", "section = Face", "title = Eyes v2 and 3D eyelashes",
  "desc = The new eye (iris that follows the light, eyelid shadow, limbal ring) and eyelashes made of 3D hairs. At 0 everything stays as shipped.",
  "choice = x636 | Eyes v2 | Yes;No | No = back to the previous eye (no iris clarity by light, no new eyelid shadow, no ring).",
  "slider = y636 | Eyelid shadow on the eye | 0 | 2 | 0 or 1 = normal; 2 = double. | %.2f",
  "slider = z636 | Iris clarity in light | 0 | 2 | How much the iris brightens and shows its colour when lit. 0 or 1 = normal. | %.2f",
  "slider = w636 | Limbal ring | -1 | 3 | Soft dark edge of the iris. 0 or 1 = normal, 2 = double, negative = off. | %.2f",
  "choice = y635 | Eyelashes copy the original | Yes;No | Yes = each face places its hairs where its original texture paints lashes (amount, length, clumps). No = the same on every face.",
  "slider = z635 | Light through the eyelashes | -1 | 2 | Backlit hair lets light through (lighter, warmer tips). 0 or 1 = normal, negative = off. | %.2f", ""],
 "pt": ["[MenuEyesV2]", "section = Rosto", "title = Olhos v2 e cílios 3D",
  "desc = O novo do olho (íris que segue a luz, sombra da pálpebra, anel da íris) e dos cílios com pelos 3D. Em 0 tudo fica como vem.",
  "choice = x636 | Olhos v2 | Sim;Não | Não = volta ao olho anterior (sem a claridade da íris pela luz, sem a sombra nova da pálpebra, sem anel).",
  "slider = y636 | Sombra da pálpebra no olho | 0 | 2 | 0 ou 1 = normal; 2 = o dobro. | %.2f",
  "slider = z636 | Claridade da íris com luz | 0 | 2 | Quanto a íris clareia e mostra a cor quando recebe luz. 0 ou 1 = normal. | %.2f",
  "slider = w636 | Anel da íris | -1 | 3 | Borda suave e escura da íris. 0 ou 1 = normal, 2 = dobro, negativo = desligado. | %.2f",
  "choice = y635 | Cílios copiam o original | Sim;Não | Sim = cada rosto põe os pelos onde a textura original pinta cílios (quantidade, comprimento, tufos). Não = iguais em todos os rostos.",
  "slider = z635 | Luz que atravessa os cílios | -1 | 2 | Contra a luz o pelo deixa a luz passar (ponta mais clara e quente). 0 ou 1 = normal, negativo = desligado. | %.2f", ""],
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)   # (14/12) los menu_en / pt vivos son LF con alguna linea CRLF suelta
if any(l.strip() == b"[MenuEyesV2]" for l in L): print("ya estaba"); sys.exit(0)
i0 = [i for i, l in enumerate(L) if l.strip() == b"[MenuBrows]"]; assert len(i0) == 1, "sin [MenuBrows]"
L[i0[0]:i0[0]] = [x.encode("latin1") for x in T[lang]]
open(fn, 'wb').write(nl.join(L)); print("agregada antes de [MenuBrows], linea", i0[0] + 1)
