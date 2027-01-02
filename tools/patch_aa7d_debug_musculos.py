"""(31/12 vcc50i) Vista de debug de los musculos de la pierna en el PS de la piel (aa7d): UNA linea despues de las vistas z519.
Parcha el archivo que se le pase (el VIVO de la PC o el del repo), sin pisar otros parches (venas 758, etc.).
Uso: python3 patch_aa7d_debug_musculos.py <aa7d1833f6a11481-ps_replace.txt> [salida]   (sin salida: escribe encima)
Necesita al lado pes_debug_cuerpo.hlsli (PesDbgMusculo) y pes_limbs.hlsli (PesLegDbg) de este mismo commit."""
import sys, zlib
MARCA = 'PesDbgMusculo('
ANCLA = 'else if (dbm == 7) o0.xyz = float3(0.12, 0.12, 0.12);'
LINEA = ('  { float mdb = IniParams.Load(int2(884, 0)).w;   // (31/12 vcc50i) w884: vista de debug de los musculos de la pierna (pes_limbs.hlsli PesLegDbg manda el numero en v1.x)\n'
         '    if (mdb > 0.5) o0.xyz = PesDbgMusculo((int)round(mdb), lbOn && round((v1.z - 7.0) * 1200.0) > 527.5, v1.x, o0.xyz); }')
def main(src, dst=None):
    b = open(src, 'rb').read(); s = b.decode('latin-1'); nl = '\r\n' if '\r\n' in s else '\n'
    if MARCA in s: print('ya estaba parchado: %08X' % zlib.crc32(b)); return
    L = s.split(nl); i = [k for k, l in enumerate(L) if ANCLA in l]
    assert len(i) == 1, 'no encuentro la linea de z519 = 7 (archivo distinto del esperado)'
    j = i[0] + 1
    while L[j].strip() != '}': j += 1; assert j < i[0] + 6, 'no encuentro el cierre del bloque de vistas'
    L[j + 1:j + 1] = LINEA.split('\n')
    out = nl.join(L).encode('latin-1'); open(dst or src, 'wb').write(out)
    print('%08X -> %08X' % (zlib.crc32(b), zlib.crc32(out)))
if __name__ == '__main__': main(*sys.argv[1:3])
