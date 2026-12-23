# (23/12 mhop1p) agrega a [MenuEyesV2], despues de x650, w650 (tope del corrimiento de lo negro), y650 (claridad del iris contraria a la luz) y z650
# (mirada viva cortada como antes, para comparar). Uso: python3 menu_650yz.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T = {
 "es": ["slider = w650 | Lo negro se corre al ver el ojo de costado | -1 | 1 | Cuánto se mueve la pupila dentro del iris cuando el ojo se ve de costado. 0 = poco, con tope (recomendado); 1 = como antes, sin tope (se va contra el borde); negativo = siempre en el centro. | %.2f",
        "slider = y650 | Claridad del iris contra la luz | -1 | 1 | Cuánto se aclara más el lado del iris contrario al sol. 0 = 0.3 (recomendado); 1 = como antes (lo negro parece correrse hacia el sol); negativo = pareja en todo el iris. | %.2f",
        "choice = z650 | Mirada viva continua | Sí;No | Sí = la mirada no se corta cuando gira la cabeza (el ojo no salta). No = como antes, para comparar."],
 "en": ["slider = w650 | Pupil shift when the eye is seen from the side | -1 | 1 | How much the pupil moves inside the iris when the eye is seen from the side. 0 = a little, limited (recommended); 1 = as before, no limit (it reaches the edge); negative = always centered. | %.2f",
        "slider = y650 | Iris brightness away from the light | -1 | 1 | How much brighter the side of the iris away from the sun gets. 0 = 0.3 (recommended); 1 = as before (the black seems to move toward the sun); negative = even over the whole iris. | %.2f",
        "choice = z650 | Continuous living gaze | Yes;No | Yes = the gaze does not cut off when the head turns (the eye does not jump). No = as before, to compare."],
 "pt": ["slider = w650 | A pupila se desloca com o olho de lado | -1 | 1 | Quanto a pupila se move dentro da íris quando o olho é visto de lado. 0 = pouco, com limite (recomendado); 1 = como antes, sem limite (vai até a borda); negativo = sempre no centro. | %.2f",
        "slider = y650 | Claridade da íris contra a luz | -1 | 1 | Quanto clareia mais o lado da íris contrário ao sol. 0 = 0.3 (recomendado); 1 = como antes (o preto parece ir para o sol); negativo = igual em toda a íris. | %.2f",
        "choice = z650 | Olhar vivo contínuo | Sim;Não | Sim = o olhar não é cortado quando a cabeça gira (o olho não salta). Não = como antes, para comparar."],
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
at = [i for i, l in enumerate(L) if l.startswith(b"choice = x650 ")]; assert len(at) == 1, "sin la linea x650"
new = [x for x in T[lang] if not any(l.startswith(x.encode("latin1")[:14]) for l in L)]
if not new: print("ya estaba"); sys.exit(0)
L[at[0] + 1:at[0] + 1] = [x.encode("latin1") for x in new]
open(fn, 'wb').write(nl.join(L)); print("agregadas", len(new), "despues de la linea", at[0] + 1)
