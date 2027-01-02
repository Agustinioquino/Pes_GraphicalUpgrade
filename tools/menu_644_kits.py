# (14/12 tc7k1c) fila 644: kits HD por parte (escudo, detalles, dorsal) y desplazamiento. Tarjeta nueva [MenuKitHdParts] en Kits,
# antes de [MenuKitShade] (justo despues de "Dorsales, escudos y sponsors con relieve"). En el ini principal agrega la fila en
# [Constants] despues de w643 (o w642). Uso: python3 menu_644_kits.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T = {
 "es": ["[MenuKitHdParts]", "section = Kits", "title = Escudo, detalles y dorsal: fuerza y desplazamiento",
  "desc = Para los kits con archivos propios (kits_hd). Cada parte con su fuerza y el desplazamiento: el estampado se ve levantado sobre la tela y tapa la tela de al lado al mirarlo de costado. Solo en los jugadores cerca.",
  "slider = x644 | Escudo | 0 | 3 | Relieve del escudo. 1 = como viene, 0 = sin relieve propio, 2 = doble. | %.2f",
  "slider = y644 | Detalles | 0 | 3 | Sponsor, marca, parches y ribetes. 1 = como viene, 0 = sin relieve propio. | %.2f",
  "slider = z644 | Dorsal | 0 | 3 | Número y nombre. 1 = como viene, 0 = sin relieve propio. | %.2f",
  "slider = w644 | Desplazamiento (mm) | 0 | 6 | Cuánto sobresale lo más alto. 1.5 = bordado real; 0 = sin desplazamiento (solo la normal). | %.1f", ""],
 "en": ["[MenuKitHdParts]", "section = Kits", "title = Crest, details and back print: strength and displacement",
  "desc = For kits with their own files (kits_hd). Each part has its own strength, plus displacement: the print looks raised above the fabric and hides the fabric next to it when seen from the side. Only on nearby players.",
  "slider = x644 | Crest | 0 | 3 | Crest relief. 1 = as shipped, 0 = no own relief, 2 = double. | %.2f",
  "slider = y644 | Details | 0 | 3 | Sponsor, brand, patches and trims. 1 = as shipped, 0 = no own relief. | %.2f",
  "slider = z644 | Back print | 0 | 3 | Number and name. 1 = as shipped, 0 = no own relief. | %.2f",
  "slider = w644 | Displacement (mm) | 0 | 6 | How far the highest part sticks out. 1.5 = real embroidery; 0 = no displacement (normal only). | %.1f", ""],
 "pt": ["[MenuKitHdParts]", "section = Uniformes", "title = Escudo, detalhes e costas: força e deslocamento",
  "desc = Para os uniformes com arquivos próprios (kits_hd). Cada parte com sua força e o deslocamento: a estampa parece levantada sobre o tecido e cobre o tecido ao lado quando vista de lado. Só nos jogadores perto.",
  "slider = x644 | Escudo | 0 | 3 | Relevo do escudo. 1 = como vem, 0 = sem relevo próprio, 2 = o dobro. | %.2f",
  "slider = y644 | Detalhes | 0 | 3 | Patrocínio, marca, patches e frisos. 1 = como vem, 0 = sem relevo próprio. | %.2f",
  "slider = z644 | Costas | 0 | 3 | Número e nome. 1 = como vem, 0 = sem relevo próprio. | %.2f",
  "slider = w644 | Deslocamento (mm) | 0 | 6 | Quanto sobressai o mais alto. 1.5 = bordado real; 0 = sem deslocamento (só a normal). | %.1f", ""],
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)
if any(l.strip() == b"[MenuKitHdParts]" for l in L):
    print("tarjeta ya estaba")
else:
    i0 = [i for i, l in enumerate(L) if l.strip() == b"[MenuKitShade]"]; assert len(i0) == 1, "sin [MenuKitShade]"
    L[i0[0]:i0[0]] = [x.encode("latin1") for x in T[lang]]
    print("tarjeta agregada antes de [MenuKitShade], linea", i0[0] + 1)
if lang == "es" and not any(l.startswith(b"x644 =") for l in L):
    k = [i for i, l in enumerate(L) if l.startswith(b"w643 =")] or [i for i, l in enumerate(L) if l.startswith(b"w642 =")]
    assert k, "sin w643 / w642 en el ini"
    for n, t in enumerate([b"; (14/12 tc7k1c) KITS HD POR PARTE (fila 644; pes_prints.hlsli): x escudo, y detalles, z dorsal (fuerza de su normal",
                           b"; y altura propias, 1 = como venia), w desplazamiento en mm (parallax con la altura en B de las normales; 0 = sin)",
                           b"x644 = 1", b"y644 = 1", b"z644 = 1", b"w644 = 1.5"]): L.insert(k[0] + 1 + n, t)
    print("fila 644 agregada")
open(fn, 'wb').write(nl.join(L))
