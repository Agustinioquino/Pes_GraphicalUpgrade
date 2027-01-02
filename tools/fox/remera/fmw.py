"""Escribe posiciones / normales / tangentes nuevas en un fmdl (misma cantidad de vertices; el resto del archivo igual)."""
import sys,struct,numpy as np
sys.path.insert(0,'/home/user/repo/tools/fox'); from fmdl import Fmdl
def offsets(path):
    f=Fmdl(path); d=f.d; out=[]
    cnt,off=f.b0[3]; mfa_cnt,mfa_off=f.b0[9]; mf_cnt,mf_off=f.b0[10]; vf_cnt,vf_off=f.b0[11]; bo_cnt,bo_off=f.b0[14]
    buf_base,_=f.b1[2]; bufs=[struct.unpack_from("<IIII",d,bo_off+16*i) for i in range(bo_cnt)]
    for m in range(cnt):
        e=d[off+0x30*m:off+0x30*(m+1)]
        matinst,bgroup,index,nvert=struct.unpack_from("<HHHH",e,4)
        nmf,nvf,_,_,fmf,fvf=struct.unpack_from("<BBBBHH",d,mfa_off+8*index)
        vfs=[struct.unpack_from("<BBH",d,vf_off+4*(fvf+i)) for i in range(nvf)]
        A={}; vi=0
        for k in range(nmf):
            bidx,nf,stride,typ,moff=struct.unpack_from("<BBBBI",d,mf_off+8*(fmf+k))
            base=buf_base+bufs[bidx][2]+moff
            for usage,fmt,voff in vfs[vi:vi+nf]: A[usage]=(base,voff,stride,fmt,nvert)
            vi+=nf
        out.append(A)
    return bytearray(d),out
def write(src,dst,newP=None,newN=None,newT=None):
    d,offs=offsets(src)
    for mi,A in enumerate(offs):
        for u,arr in ((0,newP),(2,newN),(14,newT)):
            if arr is None or arr[mi] is None or u not in A: continue
            base,voff,stride,fmt,nv=A[u]; a=np.asarray(arr[mi])
            assert len(a)==nv
            for i in range(nv):
                o=base+stride*i+voff
                if fmt==1: d[o:o+12]=np.asarray(a[i,:3],np.float32).tobytes()
                elif fmt==6: d[o:o+8]=np.asarray(a[i,:4],np.float16).tobytes()
                else: raise ValueError(fmt)
    open(dst,'wb').write(bytes(d))
