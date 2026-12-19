"""Render simple de piezas de uniforme (fmdl) con el kit (UV1) y el normal de pliegues (UV2)."""
import sys,numpy as np
sys.path.insert(0,'/home/user/ropa'); from fm import meshes_all
from PIL import Image
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
def load_parts(names):
    parts=[]
    for nm in names:
        f,ms=meshes_all(nm if nm.endswith('.fmdl') else O+nm+'.fmdl')
        for m in ms:
            a=m['attrs']
            if 8 not in a: continue
            if 'inner' in nm and m['mat']!=0: continue
            parts.append(dict(name=nm,P=a[0],N=a[2][:,:3],T=a[14] if 14 in a else None,uv1=a[8],uv2=a[9] if 9 in a else a[8],F=m['faces']))
    return parts
def look(yaw=0,pitch=0):
    cy,sy=np.cos(yaw),np.sin(yaw); cp,sp=np.cos(pitch),np.sin(pitch)
    Ry=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]); Rx=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])
    return Rx@Ry
def raster(parts,R,center,scale,W,H):
    Z=np.full((H,W),-1e9,np.float32); G={k:np.zeros((H,W,c),np.float32) for k,c in [('uv1',2),('uv2',2),('N',3),('T',4)]}
    PID=np.full((H,W),-1,np.int16)
    for pi,p in enumerate(parts):
        V=(p['P']-center)@R.T
        sx=V[:,0]*scale+W/2; sy=-V[:,1]*scale+H/2; sz=V[:,2]
        T=p['T'] if p['T'] is not None else np.concatenate([np.zeros_like(p['N']),np.ones((len(p['N']),1))],1)
        attrs={'uv1':p['uv1'],'uv2':p['uv2'],'N':p['N'],'T':T}
        for t in p['F']:
            x=sx[t]; y=sy[t]
            x0,x1=int(max(np.floor(x.min()),0)),int(min(np.ceil(x.max()),W-1)); y0,y1=int(max(np.floor(y.min()),0)),int(min(np.ceil(y.max()),H-1))
            if x1<x0 or y1<y0: continue
            d=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2])
            if abs(d)<1e-9: continue
            xs,ys=np.meshgrid(np.arange(x0,x1+1)+0.5,np.arange(y0,y1+1)+0.5)
            l0=((y[1]-y[2])*(xs-x[2])+(x[2]-x[1])*(ys-y[2]))/d; l1=((y[2]-y[0])*(xs-x[2])+(x[0]-x[2])*(ys-y[2]))/d; l2=1-l0-l1
            ins=(l0>=0)&(l1>=0)&(l2>=0)
            if not ins.any(): continue
            z=l0*sz[t[0]]+l1*sz[t[1]]+l2*sz[t[2]]
            yy,xx=np.nonzero(ins); yy+=y0; xx+=x0; zz=z[ins]
            ok=zz>Z[yy,xx]
            if not ok.any(): continue
            yy,xx,zz=yy[ok],xx[ok],zz[ok]; L=np.stack([l0[ins][ok],l1[ins][ok],l2[ins][ok]],1)
            Z[yy,xx]=zz; PID[yy,xx]=pi
            for k,a in attrs.items(): G[k][yy,xx]=L@a[t]
    return Z,PID,G
def sample(img,uv):
    h,w=img.shape[:2]; x=np.clip(uv[...,0]*w-0.5,0,w-1.001); y=np.clip(uv[...,1]*h-0.5,0,h-1.001)
    x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=(x-x0)[...,None]; fy=(y-y0)[...,None]
    i=img.astype(np.float32) if img.ndim==3 else img[...,None].astype(np.float32)
    return (i[y0,x0]*(1-fx)*(1-fy)+i[y0,x0+1]*fx*(1-fy)+i[y0+1,x0]*(1-fx)*fy+i[y0+1,x0+1]*fx*fy)
def shade(Z,PID,G,R,kit,nrm,light=(0.4,0.6,0.7),amb=0.35,detail=1.0):
    m=PID>=0
    col=sample(kit,G['uv1'])[...,:3]/255
    col=col**2.2
    N=G['N']; N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9
    T=G['T'][...,:3]; T=T-N*np.sum(T*N,-1,keepdims=True); T/=np.linalg.norm(T,axis=-1,keepdims=True)+1e-9
    B=np.cross(N,T)*np.sign(G['T'][...,3:4]+1e-9)
    if nrm is not None:
        s=sample(nrm,G['uv2'])/255; nx=(s[...,3]*2-1)*detail; ny=(s[...,1]*2-1)*detail; nz=np.sqrt(np.clip(1-nx*nx-ny*ny,0,1))
        N=T*nx[...,None]+B*ny[...,None]+N*nz[...,None]; N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9
    Nv=N@R.T
    L=np.array(light,np.float32); L/=np.linalg.norm(L)
    dif=np.clip(Nv@L,0,1)[...,None]
    H=(L+np.array([0,0,1]))/np.linalg.norm(L+np.array([0,0,1])); spec=np.clip(Nv@H,0,1)[...,None]**24*0.08
    c=col*(amb+0.9*dif)+spec
    c=np.clip(c,0,1)**(1/2.2)
    out=np.where(m[...,None],c,0.12)
    return (out*255).astype(np.uint8)
