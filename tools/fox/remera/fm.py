import sys, struct, numpy as np
sys.path.insert(0,'/home/user/repo/tools/fox'); from fmdl import Fmdl
def meshes_all(path):
    f=Fmdl(path); d=f.d; out=[]
    cnt,off=f.b0[3]; mfa_cnt,mfa_off=f.b0[9]; mf_cnt,mf_off=f.b0[10]; vf_cnt,vf_off=f.b0[11]; bo_cnt,bo_off=f.b0[14]
    buf_base,_=f.b1[2]; bufs=[struct.unpack_from("<IIII",d,bo_off+16*i) for i in range(bo_cnt)]
    for m in range(cnt):
        e=d[off+0x30*m:off+0x30*(m+1)]
        matinst,bgroup,index,nvert=struct.unpack_from("<HHHH",e,4)
        nmf,nvf,_,_,fmf,fvf=struct.unpack_from("<BBBBHH",d,mfa_off+8*index)
        vfs=[struct.unpack_from("<BBH",d,vf_off+4*(fvf+i)) for i in range(nvf)]
        attrs={}; vi=0
        for k in range(nmf):
            bidx,nf,stride,typ,moff=struct.unpack_from("<BBBBI",d,mf_off+8*(fmf+k))
            base=buf_base+bufs[bidx][2]+moff
            raw=np.frombuffer(d[base:base+stride*nvert],np.uint8).reshape(nvert,stride)
            for usage,fmt,voff in vfs[vi:vi+nf]:
                attrs[(usage,fmt)]=(raw,voff,stride)
            vi+=nf
        A={}
        for (u,fm),(raw,vo,st) in attrs.items():
            a=raw[:,vo:]
            if fm==1: A[u]=np.ascontiguousarray(a[:,:12]).view(np.float32).reshape(nvert,3)
            elif fm==6: A[u]=np.ascontiguousarray(a[:,:8]).view(np.float16).astype(np.float32).reshape(nvert,4)
            elif fm==7: A[u]=np.ascontiguousarray(a[:,:4]).view(np.float16).astype(np.float32).reshape(nvert,2)
            elif fm in (8,9): A[u]=a[:,:4].copy()
            else: A[u]=('fmt',fm)
        ff,fc=struct.unpack_from("<II",e,0x10)
        ib=[b for b in bufs if b[0]==1]
        faces=np.frombuffer(d,dtype="<u2",count=fc,offset=buf_base+ib[0][2]+2*ff).astype(np.int32).reshape(-1,3)
        out.append(dict(attrs=A,faces=faces,nvert=nvert,mat=matinst,group=bgroup,fmts={k[0]:k[1] for k in attrs}))
    return f,out
if __name__=='__main__':
    for p in sys.argv[1:]:
        f,ms=meshes_all(p); print(p.split('/')[-1], 'bones',len(f.bones))
        for i,m in enumerate(ms):
            print(' mesh',i,'nv',m['nvert'],'tri',len(m['faces']),'mat',m['mat'],'fmts',m['fmts'], {u:(v.min(0).round(3).tolist(),v.max(0).round(3).tolist()) for u,v in m['attrs'].items() if u in (8,9,10,11) and not isinstance(v,tuple)})
