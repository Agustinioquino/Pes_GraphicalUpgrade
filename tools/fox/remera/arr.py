"""ftex con varias rebanadas (Texture2DArray, p.ej. uni_pattern 256x256 x 18): leer / escribir todas las entradas (rebanada x mip)."""
import struct,zlib,numpy as np,texture2ddecoder as t2d,etcpak
def read(d):
    hdr=bytearray(d[:64]); fmt,w,h,dep=struct.unpack('<HHHH',d[8:16]); nm=d[16]; ns=d[34]
    E=[]
    for i in range(nm*ns):
        off,usz,csz,idx,cc=struct.unpack('<IIIHH',d[64+16*i:80+16*i]); ch=[]
        for k in range(cc):
            c,u,o=struct.unpack('<HHI',d[off+8*k:off+8*k+8]); raw=o&0x80000000; o&=0x7fffffff; c=c or 65536; u=u or 65536
            b=d[off+o:off+o+c]; ch.append(bytes(b) if (raw or c==u) else zlib.decompress(b))
        m=b''.join(ch); assert len(m)==usz; E.append(m)
    return dict(hdr=hdr,fmt=fmt,w=w,h=h,nm=nm,ns=ns,E=E)
def dec(t,slice_,mip=0):
    w,h=max(1,t['w']>>mip),max(1,t['h']>>mip); b=t['E'][slice_*t['nm']+mip]
    pw,ph=max(4,(w+3)//4*4),max(4,(h+3)//4*4)
    a=np.frombuffer(t2d.decode_bc7(b,pw,ph),np.uint8).reshape(ph,pw,4)[:h,:w][...,[2,1,0,3]]; return a.copy()
def enc_slice(t,slice_,rgba_mips):
    for mip,u in enumerate(rgba_mips):
        h,w=u.shape[:2]; pw,ph=max(4,(w+3)//4*4),max(4,(h+3)//4*4)
        up=np.pad(u,((0,ph-h),(0,pw-w),(0,0)),mode='edge') if (pw,ph)!=(w,h) else u
        blk=bytes(etcpak.compress_bc7(np.ascontiguousarray(up).tobytes(),pw,ph,None))
        assert len(blk)==len(t['E'][slice_*t['nm']+mip]),(mip,len(blk))
        t['E'][slice_*t['nm']+mip]=blk
def write(t):
    n=len(t['E']); out=bytearray(t['hdr'])+bytearray(16*n); ents=[]
    # mips chicas primero (como el juego), tabla en orden
    order=sorted(range(n),key=lambda i:(-(i%t['nm']),i))
    pos={}
    for i in order:
        m=t['E'][i]; c=zlib.compress(m,9); raw=len(c)>=len(m)
        if raw: c=m
        off=len(out); out+=struct.pack('<HHI',len(c)&0xffff,len(m)&0xffff,8|(0x80000000 if raw else 0))+c
        while len(out)%16: out+=b'\0'
        pos[i]=(off,len(m),len(c)+8)
    for i in range(n):
        off,u,c=pos[i]; struct.pack_into('<IIIHH',out,64+16*i,off,u,c,i%t['nm'],1)
    return bytes(out)
