# Editor minimo de la seccion 0 de un FMDL: se agrega al final de cada bloque y se rearman los offsets. Detecta si los bloques
# van pegados (relleno a 4, bloque 13 a 16: Messi de Konami) o con relleno a 16 (Messi de Dream Patch) rearmando el archivo igual.
import struct
TAM={0:0x30,1:8,2:0x20,3:0x30,4:0x10,5:0x44,6:4,7:4,8:4,9:8,10:8,11:4,12:8,13:0x20,14:0x10,16:0x10,17:8,18:8,20:0x80}
class Fed:
    def __init__(s,d):
        s.d=d; s.info,=struct.unpack_from('<Q',d,8); s.n0,s.n1,s.s0,s.s0len,s.s1,s.s1len=struct.unpack_from('<IIIIII',d,32)
        s.order=[]; s.b0={}
        for i in range(s.n0):
            t,cnt,off=struct.unpack_from('<HHI',d,s.info+8*i); s.order.append(t); s.b0[t]=bytearray(d[s.s0+off:s.s0+off+cnt*TAM[t]])
        for s.ali in ({13:16},{t:16 for t in TAM}):
            if s.bytes()==d: break
        else: raise AssertionError('no se rearma igual')
    def cnt(s,t): return len(s.b0[t])//TAM[t]
    def bytes(s):
        d=s.d; sec0=bytearray(); tab=bytearray()
        for t in s.order:
            a=s.ali.get(t,4); sec0+=b'\0'*((-len(sec0))%a); tab+=struct.pack('<HHI',t,s.cnt(t),len(sec0)); sec0+=s.b0[t]
        sec0+=b'\0'*((-len(sec0))%16)
        hdr=bytearray(d[:s.s0]); hdr[s.info:s.info+8*s.n0]=tab
        struct.pack_into('<II',hdr,44,len(sec0),s.s0+len(sec0))
        return bytes(hdr)+bytes(sec0)+d[s.s1:]
