import sys, numpy as np
sys.path.insert(0,'/home/user/ropa'); from fm import meshes_all
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
def rasterize(items, W=2048, H=4096):
    """items: list of (name, id). Devuelve id (H,W) int16, pos (H,W,3), nrm (H,W,3)"""
    ID=np.full((H,W),-1,np.int16); POS=np.zeros((H,W,3),np.float32); NRM=np.zeros((H,W,3),np.float32)
    for name,iid in items:
        f,ms=meshes_all(O+name+'.fmdl')
        for m in ms:
            if 9 not in m['attrs']: continue
            if m['mat']!=0 and name.startswith('s_inner'): continue
            uv=m['attrs'][9]*np.array([W,H]); P=m['attrs'][0]; N=m['attrs'][2][:,:3]
            for t in m['faces']:
                p=uv[t]; x0,y0=np.floor(p.min(0)).astype(int); x1,y1=np.ceil(p.max(0)).astype(int)
                x0=max(x0,0); y0=max(y0,0); x1=min(x1,W-1); y1=min(y1,H-1)
                if x1<x0 or y1<y0: continue
                xs,ys=np.meshgrid(np.arange(x0,x1+1)+0.5,np.arange(y0,y1+1)+0.5)
                d=(p[1,1]-p[2,1])*(p[0,0]-p[2,0])+(p[2,0]-p[1,0])*(p[0,1]-p[2,1])
                if abs(d)<1e-9: continue
                l0=((p[1,1]-p[2,1])*(xs-p[2,0])+(p[2,0]-p[1,0])*(ys-p[2,1]))/d
                l1=((p[2,1]-p[0,1])*(xs-p[2,0])+(p[0,0]-p[2,0])*(ys-p[2,1]))/d
                l2=1-l0-l1; inside=(l0>=-1e-4)&(l1>=-1e-4)&(l2>=-1e-4)
                if not inside.any(): continue
                yy,xx=np.nonzero(inside); yy+=y0; xx+=x0
                L=np.stack([l0[inside],l1[inside],l2[inside]],1)
                ID[yy,xx]=iid; POS[yy,xx]=L@P[t]; NRM[yy,xx]=L@N[t]
    return ID,POS,NRM
if __name__=='__main__':
    items=[('shirt_out',1),('shirt_in',2),('sleeve_short_001',3),('sleeve_short_002',3),('sleeve_short_003',3),
           ('sleeve_long_001',4),('sleeve_long_002',4),('sleeve_long_003',4),('collar_001',5)]
    ID,POS,NRM=rasterize(items)
    np.savez_compressed('/home/user/ropa/work/rast.npz',ID=ID,POS=POS,NRM=NRM)
    from PIL import Image
    pal=np.array([[0,0,0],[255,0,0],[0,200,0],[0,0,255],[0,200,200],[255,255,0]],np.uint8)
    Image.fromarray(pal[ID.clip(-1,5)+0*(ID<0)]).resize((512,1024)).save('/home/user/ropa/work/ids.png')
    for k in range(1,6): print(k,(ID==k).sum())
