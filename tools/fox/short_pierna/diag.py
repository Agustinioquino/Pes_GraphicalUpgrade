import sys,os,numpy as np
import medir as M, probar_lift as P
from scipy.spatial import cKDTree
def fr(clip):
    hs=M.hs; ix={h:i for i,h in enumerate(hs)}; B,n,_=M.A.clip(clip,hs); si=M.A.SHORT_IDX(hs); MS=M.A.clip.MS
    # subcuadros por mezcla lineal de matrices (como 60 / 120 fps)
    def mats(t):
        f=int(np.floor(t)); a=t-f; f0=f%(len(B)-1); f1=min(f0+1,len(B)-1)
        S=B[f0]*(1-a)+B[f1]*a; G=S.copy(); G[si]=MS[f0]*(1-a)+MS[f1]*a; return S,G
    return hs,ix,len(B)-1,mats
SP=M.SH[0]; sel=np.where((SP[:,1]<0.90)&(np.abs(SP[:,0])>0.02))[0][::3]; lado=np.sign(SP[sel,0])
def caso(mats,ix,t,dt,h,modo):
    G=mats(t)[1]; Gp=mats(t-dt)[1]; A=P.M and P.skinM(M.SH,G,ix); B0=P.skinM(M.SH,Gp,ix)
    rest=P.ap(A,SP); rn=(A[:,:,:3]@M.SH[1][:,:,None])[...,0]; rn/=np.linalg.norm(rn,axis=1,keepdims=True)
    T0,N0=M.skin(M.TH,mats(t)[0],ix); T1,N1=M.skin(M.TH,mats(t-dt)[0],ix); T2,_=M.skin(M.TH,mats(t-2*dt)[0],ix)
    U=T1-T2
    if modo=='sin_rv': tab=(cKDTree(T1),T1,N1,None)
    elif modo=='lag0': tab=(cKDTree(T0),T0,N0,np.zeros_like(T0)); B0=A
    elif modo=='ideal_vel': tab=(cKDTree(T1),T1,N1,T0-T1)
    else: tab=(cKDTree(T1),T1,N1,U)
    x=rest[sel]-rn[sel]*h; y=[]
    for k,p in enumerate(sel):
        tb=tab
        if modo=='sin_rv':
            # u = movimiento de la prenda en ese punto -> rv 0
            tb=(tab[0],T1,N1,T1*0); 
        y.append(P.corregir(x[k],rest[p],rn[p],A[p],B0[p],tb,False) if modo!='sin_rv' else cor0(x[k],rest[p],A[p],B0[p],tb))
    y=np.array(y); sd=np.empty(len(sel))
    for s in (1,-1):
        b=M.TH[0][:,0]*s>0; q=lado==s; sd[q]=P.dentro(y[q],T0[b],N0[b],s)
    return sd
def cor0(x,rest,A,B0,tab):
    Ai=np.linalg.inv(A[:,:3]); aT=lambda p: B0[:,:3]@(Ai@(p-A[:,3]))+B0[:,3]
    q=P.consulta(*tab,aT(x)) or P.consulta(*tab,aT(rest))
    if q is None: return x
    y,n,_=q; Q=A[:,:3]@(np.linalg.inv(B0[:,:3])@(y-B0[:,3]))+A[:,3]; nn=np.linalg.inv(A[:,:3]).T@(B0[:,:3].T@n); nn/=np.linalg.norm(nn)
    dq=x-Q; d=dq@nn; lat=np.linalg.norm(dq-nn*d); return x+nn*min(P.m-d,P.CAP) if d<P.m and lat<P.LAT else x
if __name__=='__main__':
    hs,ix,n,mats=fr(sys.argv[1])
    for dt,nm in ((1.0,'30 fps'),(0.5,'60 fps')):
        for h in (0.02,0.03,0.045):
            out=[]
            for modo in ('hoy','sin_rv','ideal_vel','lag0'):
                r=np.concatenate([caso(mats,ix,t,dt,h,modo) for t in np.linspace(n*0.25,n*0.95,4)]); out.append('%s %4.1f%%'%(modo,100*(r<-0.001).mean()))
            print(nm,'metida %2.0f mm:'%(h*1000),'  '.join(out))
