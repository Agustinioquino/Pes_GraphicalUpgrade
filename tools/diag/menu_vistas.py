# (14/12 tc7k1c, Agustin: "las vistas debug deberian ser extensas, informativas con texto", "incluye mas vistas") rehace la tarjeta
# [MenuDebugView] (Diagnostico > Vista de diagnostico) con las vistas nuevas de w12 (8 angulo del sol, 9 luz que cruza la piel, 10 luz del
# sol sin texturas, 11 luz volumetrica, 12 / 13 coberturas, -3 pixeles por texel), las vistas de ojos (x641) y del pelo con hebras (y641) y la tabla de
# huesos de la cara (z641). Uso: python3 menu_vistas.py <ini> <es|en|pt>. Conserva latin-1 y los fines de linea; se puede repetir.
import sys
T = {
 "es": ["[MenuDebugView]", "section = Diagnóstico", "title = Vista de diagnóstico",
  "desc = Vistas para entender qué está pasando. Con una vista prendida aparece arriba a la izquierda un cartel con su nombre, qué muestra, la leyenda de colores con el porcentaje de la pantalla que ocupa cada uno y los números del cuadro (sol, mapa de sombras y cascadas, por qué no se mide el grosor de la piel). Las vistas se ven sin texturas: el color es el dato y el gris es la forma. Las de «Cobertura» usan colores planos para contar cuánto ocupa cada efecto. También con Ctrl+Alt+F11 (sol y piel) y Ctrl+Shift+F3 (rebote).",
  "choice = w12 | Vista | Ninguna=0;Solo rebote de luz=2;Sol y grosor de piel=3;Sombras de contacto=4;Nubes (ejes y opacidad)=5;Cascadas del sol en colores=6;Solo la sombra del sol (con penumbra)=7;Ángulo del sol sobre cada superficie=8;Luz que cruza la piel=9;Luz del sol sin texturas=10;Solo la luz volumétrica=11;Cobertura: sombras=12;Cobertura: piel=13;Resolución de sombras (píxeles por texel)=-3 | Se aplica al instante; volvé a «Ninguna» para jugar.",
  "choice = x641 | Ojos | Ninguna=0;Pupila e iris=1;Luz de cada ojo=2;Sombra del párpado=3 | Vistas del shader del ojo (se ven sobre el ojo, de cerca). No se guarda prendida.",
  "choice = y641 | Pelo con hebras | Ninguna=0;Dirección de cada hebra=1;Pigmento y hebra=2;Solo la luz de fibras=3 | Vistas del pelo de la cabeza con hebras reales. No se guarda prendida.",
  "choice = z641 | Expresiones: huesos de la cara en texto | No;Sí | Tabla en pantalla del personaje más cercano a la cámara: cuánto mueve cada hueso de la cara el juego, cuánto le suma el mod (mm y grados), el tope y cuáles llegaron al tope (párpados, mandíbula, cejas, labios). No se guarda prendida.", ""],
 "en": ["[MenuDebugView]", "section = Debug", "title = Debug view",
  "desc = Views to understand what's going on. With a view on, a panel appears top left with its name, what it shows, the colour key with the share of the screen each colour covers, and this frame's numbers (sun, shadow map and cascades, why skin thickness is not measured). Views are shown without textures: colour is the data and grey is the shape. «Coverage» views use flat colours to count how much each effect covers. Also Ctrl+Alt+F11 (sun and skin) and Ctrl+Shift+F3 (bounce).",
  "choice = w12 | View | None=0;Light bounce only=2;Sun and skin thickness=3;Contact shadows=4;Clouds (axes and opacity)=5;Sun cascades in colors=6;Sun shadow only (with penumbra)=7;Sun angle on every surface=8;Light through the skin=9;Sunlight without textures=10;Volumetric light only=11;Coverage: shadows=12;Coverage: skin=13;Shadow resolution (pixels per texel)=-3 | Applies instantly; go back to «None» to play.",
  "choice = x641 | Eyes | None=0;Pupil and iris=1;Light on each eye=2;Eyelid shadow=3 | Eye shader views (seen on the eye, up close). Never saved on.",
  "choice = y641 | Hair strands | None=0;Direction of each strand=1;Pigment and strand=2;Fibre light only=3 | Views of the head hair with real strands. Never saved on.",
  "choice = z641 | Expressions: face bones as text | No;Yes | On-screen table for the character nearest the camera: how much the game moves each face bone, how much the mod adds (mm and degrees), the limit and which bones hit it (eyelids, jaw, brows, lips). Never saved on.", ""],
 "pt": ["[MenuDebugView]", "section = Diagnóstico", "title = Vista de diagnóstico",
  "desc = Vistas para entender o que está acontecendo. Com uma vista ligada aparece no canto superior esquerdo um painel com o nome, o que mostra, a legenda de cores com a porcentagem da tela que cada uma ocupa e os números do quadro (sol, mapa de sombras e cascatas, por que a espessura da pele não é medida). As vistas aparecem sem texturas: a cor é o dado e o cinza é a forma. As de «Cobertura» usam cores chapadas para contar quanto cada efeito ocupa. Também com Ctrl+Alt+F11 (sol e pele) e Ctrl+Shift+F3 (rebote).",
  "choice = w12 | Vista | Nenhuma=0;Só rebote de luz=2;Sol e espessura da pele=3;Sombras de contato=4;Nuvens (eixos e opacidade)=5;Cascatas do sol em cores=6;Só a sombra do sol (com penumbra)=7;Ângulo do sol em cada superfície=8;Luz que atravessa a pele=9;Luz do sol sem texturas=10;Só a luz volumétrica=11;Cobertura: sombras=12;Cobertura: pele=13;Resolução de sombras (pixels por texel)=-3 | Aplica na hora; volte para «Nenhuma» para jogar.",
  "choice = x641 | Olhos | Nenhuma=0;Pupila e íris=1;Luz de cada olho=2;Sombra da pálpebra=3 | Vistas do shader do olho (vistas sobre o olho, de perto). Nunca fica salva ligada.",
  "choice = y641 | Cabelo com fios | Nenhuma=0;Direção de cada fio=1;Pigmento e fio=2;Só a luz de fibras=3 | Vistas do cabelo com fios reais. Nunca fica salva ligada.",
  "choice = z641 | Expressões: ossos do rosto em texto | Não;Sim | Tabela na tela do personagem mais próximo da câmera: quanto o jogo move cada osso do rosto, quanto o mod soma (mm e graus), o limite e quais chegaram ao limite (pálpebras, mandíbula, sobrancelhas, lábios). Nunca fica salva ligada.", ""],
}
fn, lang = sys.argv[1], sys.argv[2]
b = open(fn, 'rb').read(); nl = b"\r\n" if b.count(b"\r\n") * 2 > b.count(b"\n") else b"\n"; L = b.split(nl)   # (14/12) los menu_en / pt vivos son LF con alguna linea CRLF suelta
i0 = [i for i, l in enumerate(L) if l.strip() == b"[MenuDebugView]"]; assert len(i0) == 1, "sin [MenuDebugView] (o repetida)"
j = i0[0] + 1
while j < len(L) and not L[j].strip().startswith(b"["): j += 1
L[i0[0]:j] = [x.encode("latin1") for x in T[lang]]
open(fn, 'wb').write(nl.join(L)); print("[MenuDebugView] rehecha: lineas", i0[0] + 1, "a", i0[0] + len(T[lang]))
