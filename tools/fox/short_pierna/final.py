import sys,os,numpy as np, diag as D, probar_lift as P, medir as M
from scipy.spatial import cKDTree
def fijo(x,rest,A,B0,tab):
    Ai=np.linalg.inv(A[:,:3]); aT=lambda p: B0[:,:3]@(Ai@(p-A[:,3]))+B0[:,3]; far=False
    q=P.consulta(*tab,aT(x)) or P.consulta(*tab,aT(rest))
    if q is None and np.linalg.norm(x-rest)>0.02:
        for s in range(1,5):
            q=P.consulta(*tab,aT(rest+(x-rest)*s/5))
            if q: far=True; break
    if q is None: return x
    y,n,_=q; Q=A[:,:3]@(np.linalg.inv(B0[:,:3])@(y-B0[:,3]))+A[:,3]; nn=np.linalg.inv(A[:,:3]).T@(B0[:,:3].T@n); nn/=np.linalg.norm(nn)
    dq=x-Q; d=dq@nn; lat=np.linalg.norm(dq-nn*d); return x+nn*min(0.007-d,0.08) if d<0.007 and lat<(0.05 if far else 0.03) else x
def corre(clip,dt,h,lado_mm=0):
    hs,ix,n,mats=D.fr(clip); a=[];b=[];mv=[]; rng=np.random.default_rng(1)
    for t in np.linspace(n*0.2,n*0.95,5):
        G=mats(t)[1]; A=P.skinM(M.SH,G,ix); B0=P.skinM(M.SH,mats(t-dt)[1],ix); SP=D.SP; sel=D.sel
        rest=P.ap(A,SP); rn=(A[:,:,:3]@M.SH[1][:,:,None])[...,0]; rn/=np.linalg.norm(rn,axis=1,keepdims=True)
        T0,N0=M.skin(M.TH,mats(t)[0],ix); T1,N1=M.skin(M.TH,mats(t-dt)[0],ix); T2,_=M.skin(M.TH,mats(t-2*dt)[0],ix); tr=cKDTree(T1)
        r=rng.normal(size=(len(sel),3)); r-=rn[sel]*(r*rn[sel]).sum(1,keepdims=True); r/=np.linalg.norm(r,axis=1,keepdims=True)
        x=rest[sel]-rn[sel]*h+r*lado_mm/1000
        ya=np.array([P.corregir(x[k],rest[p],rn[p],A[p],B0[p],(tr,T1,N1,T1-T2),False) for k,p in enumerate(sel)])
        yb=np.array([fijo(x[k],rest[p],A[p],B0[p],(tr,T1,N1,T1*0)) for k,p in enumerate(sel)])
        s0=np.empty(len(sel));sa=s0.copy();sb=s0.copy()
        for s in (1,-1):
            k=M.TH[0][:,0]*s>0; q=D.lado==s
            for o,y in ((s0,x),(sa,ya),(sb,yb)): o[q]=P.dentro(y[q],T0[k],N0[k],s)
        a.append(sa);b.append(sb); ok=s0>0.007
        mv+= [ (np.linalg.norm(ya-x,axis=1)[ok]>0.004), (np.linalg.norm(yb-x,axis=1)[ok]>0.004)]
    a=np.concatenate(a);b=np.concatenate(b); f=lambda r:'%4.1f%%'%(100*(r<-0.001).mean())
    return f(a),f(b),'%.1f%%'%(100*np.concatenate(mv[0::2]).mean() if len(np.concatenate(mv[0::2])) else 0),'%.1f%%'%(100*np.concatenate(mv[1::2]).mean() if len(np.concatenate(mv[1::2])) else 0)
c=sys.argv[1]; print(os.path.basename(c),'(hoy, arreglo | tela que estaba bien y se movio >4 mm: hoy, arreglo)')
for dt,nm in ((1.0,'30 fps'),(0.5,'60 fps')):
    for h,l in ((-0.02,0),(0,20),(0.02,0),(0.03,20),(0.045,0),(0.06,20)): print(' ',nm,'metida %3.0f mm, corrida %2d mm'%(h*1000,l),corre(c,dt,h,l))
