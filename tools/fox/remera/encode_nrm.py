"""PNG de pliegues (x=A, y=G) -> ftex BC7 con la misma cabecera y cantidad de mips que el original de TorsoBody.
uso: encode_nrm.py <png> <ftex_original> <ftex_salida>"""
import sys,numpy as np,etcpak,texture2ddecoder as t2d
sys.path.insert(0,'/home/user/repo/tools'); from ftex import Ftex
from PIL import Image
src,tpl,dst=sys.argv[1:4]
F=Ftex(open(tpl,'rb').read()); assert F.fmt==11
a=np.asarray(Image.open(src).convert('RGBA')).astype(np.float32)/255
x=a[...,3]*2-1; y=a[...,1]*2-1; z=np.sqrt(np.clip(1-x*x-y*y,0,1))
n=np.stack([x,y,z],-1)
mips=[]
for i in range(len(F.mips)):
    w,h=F.mip_size(i)
    if i>0:
        n=0.25*(n[0::2,0::2]+n[1::2,0::2]+n[0::2,1::2]+n[1::2,1::2]); n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9
    assert n.shape[:2]==(h,w)
    u=np.full((h,w,4),255,np.uint8)
    u[...,1]=np.clip(np.round((n[...,1]*0.5+0.5)*255),0,255); u[...,3]=np.clip(np.round((n[...,0]*0.5+0.5)*255),0,255)
    pw,ph=max(4,(w+3)//4*4),max(4,(h+3)//4*4)
    up=np.pad(u,((0,ph-h),(0,pw-w),(0,0)),mode='edge') if (pw,ph)!=(w,h) else u
    blk=etcpak.compress_bc7(np.ascontiguousarray(up).tobytes(),pw,ph,None)
    assert len(blk)==len(F.mips[i]); mips.append(bytes(blk))
    if i==0:
        d=np.frombuffer(t2d.decode_bc7(bytes(blk),w,h),np.uint8).reshape(h,w,4)[...,[2,1,0,3]]
        err=np.abs(d.astype(int)-u.astype(int)).mean(axis=(0,1)); print('error medio BC7 RGBA',err.round(2))
F.mips=mips
open(dst,'wb').write(F.to_bytes(chunk=65536,small_first=True))
print('ok',dst)
