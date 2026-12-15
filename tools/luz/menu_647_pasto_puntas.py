# (15/12 tc7k1c) fila 647: luz en las puntas del cesped (619b). Cuatro lineas despues de "Brillo con el sol a la espalda" (x444) y, en el
# ini principal, la fila en [Constants] despues de w646. Uso: python3 menu_647_pasto_puntas.py <ini> <es|en|pt>. Latin-1; no repite.
import sys
T={"es":["choice = x647 | Luz en las puntas (sombra propia del césped) | Prendido;Apagado | El sol pega en las puntas y casi no llega al fondo entre las hojas: las puntas al sol salen más claras y doradas y el fondo más oscuro, más marcado con el sol bajo. Solo en el césped al sol, de día. Apagado = como antes.",
         "slider = y647 | Fuerza de la luz en las puntas | 0.1 | 2 | 1 = natural. Cuánta diferencia hay entre la punta al sol y el fondo entre las hojas. | %.2f",
         "slider = z647 | Dorado de la punta | 0.1 | 2 | 1 = natural. Cuánto toma la punta el tono dorado de la luz que la atraviesa. | %.2f",
         "slider = w647 | Sombra entre las hojas con el sol | 0.1 | 2 | 1 = natural. De cerca (hasta 20 m) cada hoja le hace sombra a las de al lado: más larga con el sol bajo y más honda. Necesita \"Sombras de contacto entre hojas\" prendida. | %.2f"],
   "en":["choice = x647 | Light on the tips (turf self-shadow) | On;Off | The sun hits the blade tips and barely reaches the bottom between blades: sunlit tips come out brighter and more golden and the bottom darker, stronger with a low sun. Only on sunlit turf, by day. Off = as before.",
         "slider = y647 | Tip light strength | 0.1 | 2 | 1 = natural. How much difference there is between the sunlit tip and the bottom between blades. | %.2f",
         "slider = z647 | Golden tip | 0.1 | 2 | 1 = natural. How much the tip takes the golden tone of the light going through it. | %.2f",
         "slider = w647 | Shadow between blades with the sun | 0.1 | 2 | 1 = natural. Up close (up to 20 m) each blade shadows its neighbours: longer with a low sun and deeper. Needs \"Contact shadows between blades\" on. | %.2f"],
   "pt":["choice = x647 | Luz nas pontas (sombra própria do gramado) | Ligado;Desligado | O sol bate nas pontas e quase não chega ao fundo entre as folhas: as pontas ao sol saem mais claras e douradas e o fundo mais escuro, mais marcado com o sol baixo. Só no gramado ao sol, de dia. Desligado = como antes.",
         "slider = y647 | Força da luz nas pontas | 0.1 | 2 | 1 = natural. Quanta diferença há entre a ponta ao sol e o fundo entre as folhas. | %.2f",
         "slider = z647 | Dourado da ponta | 0.1 | 2 | 1 = natural. Quanto a ponta toma o tom dourado da luz que a atravessa. | %.2f",
         "slider = w647 | Sombra entre as folhas com o sol | 0.1 | 2 | 1 = natural. De perto (até 20 m) cada folha faz sombra nas vizinhas: mais longa com o sol baixo e mais funda. Precisa das sombras de contato entre folhas ligadas. | %.2f"]}
p,lang=sys.argv[1],sys.argv[2]; raw=open(p,"rb").read(); nl=b"\r\n" if raw.count(b"\r\n")>raw.count(b"\n")/2 else b"\n"; L=raw.split(nl)
if not any(l.startswith(b"choice = x647") for l in L):
    i=[n for n,l in enumerate(L) if l.startswith(b"slider = x444")]
    if not i: print("no encuentro la linea de x444"); sys.exit(1)
    for n,t in enumerate(T[lang]): L.insert(i[0]+1+n,t.encode("latin-1"))
    print("menu 647 agregado")
if lang=="es" and not any(l.startswith(b"x647 =") for l in L):
    k=[n for n,l in enumerate(L) if l.startswith(b"w646 =")]
    if k:
        for n,t in enumerate([b"; (15/12 tc7k1c) LUZ EN LAS PUNTAS DEL CESPED (fila 647; 619b): x = 1 apaga, y fuerza (0 = 1), z dorado de la punta (0 = 1), w sombra entre hojas (0 = 1)", b"x647 = 0", b"y647 = 1", b"z647 = 1", b"w647 = 1"]): L.insert(k[0]+1+n,t)
        print("fila 647 agregada")
    else: print("OJO: sin w646 en el ini")
open(p,"wb").write(nl.join(L))
