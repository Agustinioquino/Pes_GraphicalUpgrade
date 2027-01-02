# -*- coding: utf-8 -*-
# (15/12 tc7k1c) agrega la tarjeta LUZ DE AMBIENTE POR JUGADOR (fila 655) antes de [MenuSkyVis] (despues de "Cielo como luz").
# Uso: python menu_655_ambiente_jugador.py <ini> <es|en|pt>     (no hace nada si ya esta; el ini es latin-1)
import sys
L = {
 'es': ["[MenuAmbJugador]", "section = Iluminación", "title = Luz de ambiente por jugador",
        "desc = Cada jugador cerca de la cámara (hasta 8) recibe la luz de ambiente desde donde está parado: el cielo arriba, el pasto al sol abajo (verde y más claro donde le da el sol a sus pies, más oscuro si está parado en sombra) y las tribunas a los costados. No suma luz: reparte la que ya pone el juego según hacia dónde mira cada parte del cuerpo. Reemplaza al SSGI y al caché del estadio, que en primer plano no hacían nada. Sólo de día con sol (usa el cielo físico).",
        "choice = w655 | Luz de ambiente por jugador | Prendido=0;Apagado=1 | Apagado = como antes (cielo y pasto parejos para todos).",
        "slider = x655 | Fuerza del reparto | 0 | 2 | Cuánto cambia la luz de ambiente según hacia dónde mira (0 = 1). | %.2f",
        "slider = y655 | Tribunas a los costados | 0 | 2 | Cuánto tapan las tribunas el cielo de los costados (0 = 1). | %.2f",
        "choice = z655 | Dejar también lo de antes | No=0;Sí=1 | Sí = además suma la luz del cielo (47), el rebote del pasto (42) y la piel (259) como antes (puede quedar más clara)."],
 'en': ["[MenuAmbJugador]", "section = Lighting", "title = Per-player ambient light",
        "desc = Each player near the camera (up to 8) gets ambient light from where they stand: the sky above, the sunlit grass below (green and brighter where the sun hits their feet, darker if they stand in shadow) and the stands to the sides. It adds no light: it spreads the ambient the game already gives according to where each part of the body faces. Replaces SSGI and the stadium cache, which did nothing in close-ups. Daytime with sun only (uses the physical sky).",
        "choice = w655 | Per-player ambient light | On=0;Off=1 | Off = as before (same sky and grass for everyone).",
        "slider = x655 | Spread strength | 0 | 2 | How much ambient light changes with where it faces (0 = 1). | %.2f",
        "slider = y655 | Stands to the sides | 0 | 2 | How much the stands block the side sky (0 = 1). | %.2f",
        "choice = z655 | Keep the old ones too | No=0;Yes=1 | Yes = also adds sky light (47), grass bounce (42) and skin (259) as before (may get brighter)."],
 'pt': ["[MenuAmbJugador]", "section = Iluminação", "title = Luz ambiente por jogador",
        "desc = Cada jogador perto da câmera (até 8) recebe a luz ambiente de onde está: o céu em cima, a grama ao sol embaixo (verde e mais clara onde o sol bate nos pés, mais escura se ele está na sombra) e as arquibancadas dos lados. Não soma luz: reparte a que o jogo já põe conforme para onde olha cada parte do corpo. Substitui o SSGI e o cache do estádio, que em primeiro plano não faziam nada. Só de dia com sol (usa o céu físico).",
        "choice = w655 | Luz ambiente por jogador | Ligado=0;Desligado=1 | Desligado = como antes (céu e grama iguais para todos).",
        "slider = x655 | Força da distribuição | 0 | 2 | Quanto a luz ambiente muda conforme para onde olha (0 = 1). | %.2f",
        "slider = y655 | Arquibancadas dos lados | 0 | 2 | Quanto as arquibancadas tapam o céu dos lados (0 = 1). | %.2f",
        "choice = z655 | Manter os antigos também | Não=0;Sim=1 | Sim = também soma a luz do céu (47), o reflexo da grama (42) e a pele (259) como antes (pode ficar mais clara)."],
}
def main():
    path, lang = sys.argv[1], sys.argv[2]
    raw = open(path, 'rb').read(); nl = b'\r\n' if b'\r\n' in raw else b'\n'
    lines = raw.split(nl)
    if any(l.strip() == b'[MenuAmbJugador]' for l in lines): print('ya estaba'); return
    at = [i for i, l in enumerate(lines) if l.strip() == b'[MenuSkyVis]']
    if len(at) != 1: print('ERROR: no encuentro [MenuSkyVis] (una sola)'); sys.exit(1)
    blk = [t.encode('latin-1') for t in L[lang]] + [b'']
    lines[at[0]:at[0]] = blk
    open(path, 'wb').write(nl.join(lines)); print('tarjeta agregada en la linea', at[0] + 1)
if __name__ == '__main__': main()
