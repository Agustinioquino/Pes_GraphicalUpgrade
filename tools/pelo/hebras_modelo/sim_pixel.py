# (15/12 q6o44g) cuenta de pes_hairpx.hlsli (ensanche a un pixel) sobre las hebras: ancho en pantalla antes / despues y cobertura a 0.5-8 m (camara de 30 grados, 1920x1080)
import numpy as np
S=np.load(__import__('sys').argv[1] if len(__import__('sys').argv) > 1 else '/tmp/mr/strands_v9e.npz'); V=S['V']; N=S['N']; T=S['T']; sid=S['sid']
nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
rng=np.random.default_rng(1); pick=rng.choice(len(V)//2,40000,replace=False)
iL=2*pick; iR=iL+1
C=(V[0::2]+V[1::2])/2; s2=sid[0::2]; g=np.gradient(C,axis=0)  # aprox
B=np.cross(N,T[:,:3])*T[:,3:4]
fov=np.radians(30); sy=1/np.tan(fov/2); W,H=1920,1080; sx=sy*H/W; hv=np.array([W/2,H/2])
def view(p,d): return np.stack([-p[...,0],p[...,1]-1.74,d-p[...,2]],-1)
def vdir(v): return np.stack([-v[...,0],v[...,1],-v[...,2]],-1)
def clip(pv): return np.stack([sx*pv[...,0],sy*pv[...,1],pv[...,2]],-1)  # x,y,w
def pxd(d,cp): dc=np.stack([sx*d[...,0],sy*d[...,1]],-1); dw=d[...,2:3]; return (dc-cp[...,:2]/cp[...,2:3]*dw)/cp[...,2:3]*hv
def widen(i,d,tgt=1.0,rr=None):
    pv=view(V[i],d); cp=clip(pv); tV=nz(vdir(T[i,:3])); bV=nz(vdir(B[i]))
    ppm=sy*hv[1]/cp[:,2]; sB=pxd(bV,cp); lB=np.linalg.norm(sB,axis=1); perp=np.stack([-sB[:,1],sB[:,0]],1)/lB[:,None]
    along=np.sum(pxd(tV,cp)*perp,1); hw=0.17e-3*np.ones(len(i)); trueH=hw*ppm; want=np.maximum(trueH,0.5*tgt)
    push=np.clip(want-hw*np.abs(along),0,2); side=np.where(np.sum(N[i]*T[i,:3],1)>=0,1,-1); sgn=side*np.where(along>=0,1,-1)
    ok=lB>=0.05*ppm; push=np.where(ok,push,0)
    cp2=cp.copy(); cp2[:,:2]+=perp*(push*sgn)[:,None]/hv*cp[:,2:3]; cov=np.where(ok,np.maximum(np.minimum(trueH/want,1),0.1),1)
    return cp,cp2,cov,ok
for d in [0.5,1.0,3.0,8.0]:
    a,a2,cvL,okL=widen(iL,d); b,b2,cvR,okR=widen(iR,d)
    scr=lambda c:c[:,:2]/c[:,2:3]*hv
    # ancho perpendicular a la hebra en pixeles (antes / despues)
    sBd=scr(b)-scr(a)
    w0=np.linalg.norm(scr(b)-scr(a),axis=1); w1=np.linalg.norm(scr(b2)-scr(a2),axis=1)
    m=okL&okR
    print('d=%.1f m  ancho cinta px antes p10/50/90 %s  despues %s  cobertura media %.2f  hebras de canto o de punta %.1f%%  ancho x cobertura %.2f px (real %.2f)'%(d,np.percentile(w0[m],[10,50,90]).round(2),np.percentile(w1[m],[10,50,90]).round(2),cvL[m].mean(),100*(1-m.mean()),np.median(w1[m]*cvL[m]),2*0.17e-3*sy*hv[1]/d))
