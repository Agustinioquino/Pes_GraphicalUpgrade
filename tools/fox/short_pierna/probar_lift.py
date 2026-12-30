# copia en numpy de pesBodyQuery + pesBodyLift (cloth_sim.hlsl vivo) y del arreglo, con el short y el muslo reales en clips del juego
import sys,os,numpy as np
import medir as M
from scipy.spatial import cKDTree
R=0.025; LAT=0.03; CAP=0.025; m=0.007
def skinM(X,B,ix):
    P,N,w,idx,hb,_=X; b=B[np.array([ix[h] if h in ix else -1 for h in hb])[idx]]; return (b*w[:,:,None,None]).sum(1)
def ap(T,p): return (T[...,:3]@p[...,None])[...,0]+T[...,3]
def consulta(tree,Y,N,U,xm):          # un punto: vertice mas cercano a < R y normal / movimiento suavizados del mismo lado
    d,i=tree.query(xm); 
    if d>=R: return None
    j=np.array(tree.query_ball_point(xm,R)); nA=N[i]; k=j[(N[j]@nA)>=0.7]; w=(1-((Y[k]-xm)**2).sum(1)/R**2)**2
    if w.sum()<=1e-6: return Y[i],nA,U[i]
    n=(N[k]*w[:,None]).sum(0); return Y[i],n/np.linalg.norm(n),(U[k]*w[:,None]).sum(0)/w.sum()
def corregir(x,rest,rn,A,B0,tab,nuevo,mm=m):
    tree,Y,N,U=tab; Ai=np.linalg.inv(A[:,:3]); lej=False
    aT=lambda p: B0[:,:3]@(Ai@(p-A[:,3]))+B0[:,3]          # a la pose en que se hizo la tabla
    q=consulta(tree,Y,N,U,aT(x)) or consulta(tree,Y,N,U,aT(rest))
    if q is None and nuevo and (x-rest)@rn<0:               # ARREGLO: la tela se metio mas que R y el reposo esta lejos: se busca la piel en el camino
        L=np.linalg.norm(rest-x); ns=min(int(np.ceil(L/0.02)),5)
        for s in range(ns-1,0,-1):                           # desde el reposo (afuera) hacia la tela: la primera piel que aparece
            q=consulta(tree,Y,N,U,aT(x+(rest-x)*s/ns)); 
            if q: lej=True; break
    if q is None: return x
    y,n,u=q; Bi=np.linalg.inv(B0[:,:3]); qb=Bi@(y-B0[:,3]); nb=B0[:,:3].T@n
    rv=u-((A[:,:3]@qb+A[:,3])-(B0[:,:3]@qb+B0[:,3])); l=np.linalg.norm(rv); rv=rv*(0.05/l) if l>0.05 else rv
    Q=A[:,:3]@qb+A[:,3]+rv; nn=np.linalg.inv(A[:,:3]).T@nb; nn/=np.linalg.norm(nn)
    dq=x-Q; d=dq@nn; lat=np.linalg.norm(dq-nn*d)
    if d<mm and (lej or lat<LAT): return x+nn*min(mm-d,0.10 if lej else CAP)
    return x
def dentro(P,T,TN,lado):
    tr=cKDTree(T); d,i=tr.query(P,k=8); nn=TN[i].mean(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True); return ((P-T[i[:,0]])*nn).sum(1)
if __name__=='__main__':
    clip=sys.argv[1]; hs=M.hs; ix={h:i for i,h in enumerate(hs)}; B,n,_=M.A.clip(clip,hs); si=M.A.SHORT_IDX(hs); MS=M.A.clip.MS
    def mats(f):
        S=B[f].copy(); S[si]=MS[f] if MS is not None else S[si]; return S
    SP=M.SH[0]; sel=np.where((SP[:,1]<0.90)&(np.abs(SP[:,0])>0.02))[0][::3]
    res={}
    for f in range(2,len(B),max(1,len(B)//int(sys.argv[2]))):
        A_=skinM(M.SH,mats(f),ix); B0=skinM(M.SH,mats(f-1),ix); rest=ap(A_,SP); rn=(A_[:,:,:3]@M.SH[1][:,:,None])[...,0]; rn/=np.linalg.norm(rn,axis=1,keepdims=True)
        T2,_=M.skin(M.TH,B[f-2],ix); T1,N1=M.skin(M.TH,B[f-1],ix); T0,N0=M.skin(M.TH,B[f],ix); tab=(cKDTree(T1),T1,N1,T1-T2)
        lado=np.sign(SP[sel,0])
        for hondo in (0.01,0.02,0.03,0.045,0.06):
            x=rest[sel]-rn[sel]*hondo
            for nom,nue in (('sin',None),('hoy',False),('arreglo',True)):
                y=x if nue is None else np.array([corregir(x[k],rest[p],rn[p],A_[p],B0[p],tab,nue) for k,p in enumerate(sel)])
                sd=np.empty(len(sel))
                for s in (1,-1):
                    b=M.TH[0][:,0]*s>0; q=lado==s; sd[q]=dentro(y[q],T0[b],N0[b],s)
                res.setdefault((hondo,nom),[]).append(sd)
    print(os.path.basename(clip))
    for h in (0.01,0.02,0.03,0.045,0.06):
        print('tela metida %4.0f mm: '%(h*1000)+'  '.join('%s %4.1f %% dentro (p95 %4.0f mm)'%(k,100*(np.concatenate(res[(h,k)])<-0.001).mean(),max(0,-1000*np.percentile(np.concatenate(res[(h,k)]),5))) for k in ('sin','hoy','arreglo')))
