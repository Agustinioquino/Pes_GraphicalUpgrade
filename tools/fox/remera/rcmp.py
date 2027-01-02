import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from render import *
from fm import meshes_all
from PIL import Image
kit=np.asarray(Image.open('work/arg_bsm.png'))
NRM=[np.asarray(Image.open('tex/shirts_normal_TorsoBody.png')),np.asarray(Image.open('out/shirts_normal_v1.png'))]
def body_parts():
    f,ms=meshes_all('/home/user/ropa/base/body/cuerpo_u_1.fmdl'); out=[]
    for m in ms[4:5]:
        a=m['attrs']; out.append(dict(name='body',P=a[0],N=a[2][:,:3],T=None,uv1=a[8],uv2=a[8],F=m['faces']))
    return out
def scene(dirn):
    import os; col=dirn+'collar_038.fmdl'
    return load_parts([dirn+'shirt_out.fmdl',dirn+'sleeve_short_001.fmdl',col])+body_parts()
views=[(0.0,-0.05,(0,1.22,0.05),700),(0.6,-0.05,(0.03,1.22,0.04),700),(1.57,-0.05,(0.0,1.22,0.04),700),(2.9,-0.05,(0,1.22,0.0),700)]
rows=[]
for ri,dirn in enumerate([O,'/home/user/ropa/out/model/']):
    nrm=NRM[ri]
    parts=scene(dirn); row=[]
    for yaw,pitch,c,s in views:
        R=look(yaw,pitch); Z,PID,G=raster(parts,R,np.array(c),s,420,520)
        im=shade(Z,PID,G,R,kit,nrm,light=(0.35,0.55,0.75),amb=0.3).astype(np.float32)
        body=np.isin(PID,[i for i,p in enumerate(parts) if p['name']=='body'])
        N=G['N']/ (np.linalg.norm(G['N'],axis=-1,keepdims=True)+1e-9); L=np.array([0.35,0.55,0.75]); L/=np.linalg.norm(L)
        sk=np.array([200,150,120])*(0.3+0.8*np.clip((N@R.T)@L,0,1))[...,None]
        im[body]=np.clip(sk[body],0,255)
        row.append(im.astype(np.uint8))
    rows.append(np.concatenate(row,1))
Image.fromarray(np.concatenate(rows,0)).save(sys.argv[1] if len(sys.argv)>1 else 'work/model_cmp.png')
