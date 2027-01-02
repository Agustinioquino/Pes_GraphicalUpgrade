"""(31/12 vcc50i) La luz sigue al musculo: UNA linea en el VS de la piel del cuerpo (1c02a92a), justo despues de la mezcla de variantes
(PesVariantMorph con PesLegMorphT): inclina la normal de reposo con la pendiente del empuje de los musculos, antes del skinning.
Parcha el archivo que se le pase (el VIVO de la PC o el del repo), sin pisar otros cambios.
Uso: python3 patch_1c02_luz_musculo.py <1c02a92ab4ae3362-vs_replace.txt> [salida]   (sin salida: escribe encima)
Necesita al lado pes_limbs.hlsli de este mismo commit (PesLegTilt). Con x765 = 0 o sin los datos nuevos no cambia nada.
El VS de las sombras (c6ef) NO se toca: la sombra solo usa la posicion."""
import sys, zlib
MARCA = 'PesLegTilt('
ANCLA = 'PesVariantMorph(vid, PesLegMorphT(vid, v0.xyz, PesVariantT(se)), mP, mN, mT);'
LINEA = '  PesLegTilt(vid, v0.xyz, v1.xyz, mN);   // (31/12 vcc50i) la luz sigue al musculo: la normal se inclina con la pendiente del empuje (fila 765)'
def main(src, dst=None):
    b = open(src, 'rb').read(); s = b.decode('latin-1'); nl = '\r\n' if '\r\n' in s else '\n'
    if MARCA in s: print('ya estaba parchado: %08X' % zlib.crc32(b)); return
    L = s.split(nl); i = [k for k, l in enumerate(L) if ANCLA in l]
    assert len(i) == 1, 'no encuentro la linea de PesVariantMorph con PesLegMorphT (archivo distinto del esperado)'
    L[i[0] + 1:i[0] + 1] = [LINEA]
    out = nl.join(L).encode('latin-1'); open(dst or src, 'wb').write(out)
    print('%08X -> %08X' % (zlib.crc32(b), zlib.crc32(out)))
if __name__ == '__main__': main(*sys.argv[1:3])
