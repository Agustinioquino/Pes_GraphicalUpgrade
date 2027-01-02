import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from render import *
from fm import meshes_all
from PIL import Image
kit=np.asarray(Image.open('work/arg_bsm.png'))
NRM=np.asarray(Image.open('out/shirts_normal_v1.png'))
def plain(path,name,meshes=None):
    f,ms=meshes_all(path); out=[]
    for i,m in enumerate(ms):
        if meshes is not None and i not in meshes: continue
        a=m['attrs']; out.append(dict(name=name,P=a[0],N=a[2][:,:3],T=None,uv1=a[8] if 8 in a else np.zeros((len(a[0]),2)),uv2=a[8] if 8 in a else np.zeros((len(a[0]),2)),F=m['faces']))
    return out
def scene(shirtdir,pants):
    p=load_parts([shirtdir+'shirt_out.fmdl'])
    p+=plain('base/cpkg/pants_out_sub.fmdl','short',[0])+plain(pants,'short')+plain('base/cpkg/thigh_short.fmdl','body',[0])
    return p
views=[(0.0,-0.05,(0,0.82,0.05),900),(1.2,-0.05,(0.05,0.82,0.04),900),(1.57,-0.05,(0.0,0.82,0.04),900),(2.9,-0.05,(0,0.82,0.0),900)]
cols={'body':np.array([200,150,120]),'short':np.array([45,48,63])*2.2}
rows=[]
for shirtdir,pants in [(O,O+'pants_001.fmdl'),*[(a,b) for a,b in zip(sys.argv[2::2],sys.argv[3::2])]]:
    parts=scene(shirtdir,pants); row=[]
    for yaw,pitch,c,s in views:
        R=look(yaw,pitch); Z,PID,G=raster(parts,R,np.array(c),s,380,420)
        im=shade(Z,PID,G,R,kit,NRM,light=(0.35,0.55,0.75),amb=0.3).astype(np.float32)
        N=G['N']/(np.linalg.norm(G['N'],axis=-1,keepdims=True)+1e-9); L=np.array([0.35,0.55,0.75]); L/=np.linalg.norm(L)
        lit=(0.3+0.8*np.clip((N@R.T)@L,0,1))[...,None]
        for nm,cc in cols.items():
            sel=np.isin(PID,[i for i,p in enumerate(parts) if p['name']==nm]); im[sel]=np.clip((cc*lit)[sel],0,255)
        row.append(im.astype(np.uint8))
    rows.append(np.concatenate(row,1))
Image.fromarray(np.concatenate(rows,0)).save(sys.argv[1])
