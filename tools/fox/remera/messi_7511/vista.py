import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from render import raster, look
from fm import meshes_all
from PIL import Image, ImageDraw
def parts_of(path,color,skip_mesh=(),band_color=None):
    f,ms=meshes_all(path); out=[]
    for i,m in enumerate(ms):
        if i in skip_mesh: continue
        a=m['attrs']; F=m['faces']; F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])]
        uv=a[8] if 8 in a else np.zeros((m['nvert'],2))
        out.append(dict(P=a[0],N=a[2][:,:3],T=None,uv1=uv,uv2=uv,F=F,color=color,band=band_color))
    return out
def render(parts,yaw,pitch,center,scale,W=520,H=620,L=(0.3,0.5,0.8)):
    R=look(yaw,pitch); Z,PID,G=raster(parts,R,np.array(center),scale,W,H)
    img=np.full((H,W,3),30,np.float32)
    N=G['N']; N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9; Nv=N@R.T
    Lv=np.array(L)/np.linalg.norm(L); dif=np.abs(Nv@Lv)
    for pi,p in enumerate(parts):
        m=PID==pi
        c=np.array(p['color'],np.float32)
        col=np.repeat(c[None],m.sum(),0)
        if p['band'] is not None:
            u=G['uv1'][m][:,0]; col[u<0.235]=p['band']
        img[m]=col*(0.35+0.65*dif[m][:,None])
    return img.astype(np.uint8)
def sheet(rows,labels,path):
    H=max(r.shape[0] for r in rows[0]); ims=[np.concatenate(r,1) for r in rows]
    full=np.concatenate(ims,0); im=Image.fromarray(full); d=ImageDraw.Draw(im)
    for (x,y,t) in labels: d.text((x,y),t,fill=(255,255,0))
    im.save(path)
