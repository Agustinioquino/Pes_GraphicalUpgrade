# Calca cada hebra pintada en hair_parts_bsm_alp (alfa) como una linea en la textura.
import numpy as np, cv2
from PIL import Image
A=np.array(Image.open('/tmp/mh/orig/hp_a.png')).astype(np.float32)
A[:, 768:]=0           # la mata de la derecha es de la barba (malla 2)
H,W=A.shape; As=cv2.GaussianBlur(A,(0,0),0.6)
T=70; GAP=4; LINK=1.7; MINLEN=28
tracks=[]; act=[]    # act: [xs, ys, last_y]
for y in range(H):
    row=As[y]; on=row>T; cs=[]
    x=0
    while x<W:
        if on[x]:
            x0=x
            while x<W and on[x]: x+=1
            w=x-x0
            n=max(1,int(round(w/3.2)))
            if n==1:
                seg=row[x0:x]; cs.append(x0+(seg*np.arange(w)).sum()/seg.sum())
            else:
                for k in range(n): cs.append(x0+(k+0.5)*w/n)
        else: x+=1
    cs=np.array(cs); used=np.zeros(len(cs),bool); nact=[]
    for tr in act:
        if len(cs):
            # prediccion con la pendiente
            px=tr[0][-1]+(tr[0][-1]-tr[0][-4])/ (tr[1][-1]-tr[1][-4])*(y-tr[1][-1]) if len(tr[0])>=4 else tr[0][-1]
            d=np.abs(cs-px); d[used]=9; j=d.argmin()
            if d[j]<LINK*(1+0.25*(y-tr[1][-1]-1)):
                used[j]=True; tr[0].append(cs[j]); tr[1].append(y); nact.append(tr); continue
        if y-tr[1][-1]<GAP: nact.append(tr)
        else: tracks.append(tr)
    for j in np.where(~used)[0]: nact.append([[cs[j]],[y]])
    act=nact
tracks+=act
out=[]; pieces=[]
for xs,ys in tracks:
    xs=np.array(xs); ys=np.array(ys,float)
    jb=np.where(np.abs(np.diff(xs))>1.2*np.diff(ys)+0.9)[0]
    pieces.extend(zip(np.split(xs,jb+1),np.split(ys,jb+1)))
for xs,ys in pieces:
    if ys[-1]-ys[0]<MINLEN: continue
    yy=np.arange(ys[0],ys[-1]+1); xx=np.interp(yy,ys,xs)
    k=15; pad=np.pad(xx,(k//2,k//2),mode='edge'); xx=np.convolve(pad,np.ones(k)/k,'valid')
    out.append(np.stack([xx,yy],1).astype(np.float32))
print('hebras calcadas',len(out),'largo medio px',np.mean([len(o) for o in out]))
for t in range(3):
    for r in range(2): print('tile',t,r,sum(1 for o in out if int(o[:,0].mean()//256)==t and int(o[:,1].mean()//512)==r))
np.save('/tmp/mh/tracks.npy',np.array(out,dtype=object),allow_pickle=True)
vis=np.zeros((H,W,3),np.uint8); vis[...,1]=A*0.5
rng=np.random.default_rng(1)
for o in out:
    c=tuple(int(v) for v in rng.integers(120,255,3)); cv2.polylines(vis,[np.round(o*4).astype(np.int32)],False,c,1,cv2.LINE_AA,2) if False else cv2.polylines(vis,[np.round(o).astype(np.int32)],False,c,1)
Image.fromarray(vis[:512,:768]).save('/tmp/mh/tracks.png')
