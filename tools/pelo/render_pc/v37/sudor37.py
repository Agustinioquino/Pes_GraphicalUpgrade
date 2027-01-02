# (21/12 noche, Agustin: "probar efectos de sudor", "como se veria con lluvia") PIEL MOJADA QUE CAMBIA CON EL TIEMPO (vista previa).
# Antes el sudor era una sola foto fija (prev4.sweat_maps). Aca cada gota tiene su momento de nacer y crece, y cada gota grande baja por la cara
# con la gravedad y deja un camino mojado que se seca de a poco. mojado_messi.npz (hecho con hacer()) trae zonas, gotas y caminos en la UV de la cara.
import os, sys, numpy as np, cv2, numba
RES=2048
@numba.njit(cache=True)
def _gotas(H,y,x,R,alto,n):
    for i in range(len(y)):
        r=R[i]
        if r<0.4: continue
        k=int(r)+2; y0=max(int(y[i])-k,0); y1=min(int(y[i])+k+1,n); x0=max(int(x[i])-k,0); x1=min(int(x[i])+k+1,n)
        for a in range(y0,y1):
            for b in range(x0,x1):
                q=1-((a-y[i])**2+(b-x[i])**2)/(r*r)
                if q>0:
                    h=alto[i]*q**0.5
                    if h>H[a,b]: H[a,b]=h
class Mojado:
    def __init__(s,arch):
        z=np.load(arch); s.mm=float(z['mm']); s.zona=cv2.resize(z['zona'].astype(np.float32)/255,(RES,RES)); s.piel=cv2.resize(z['piel'].astype(np.float32)/255,(RES,RES))
        s.g={k:z['g_'+k] for k in ('sudor','lluvia')}; s.c={k:(z['c_'+k].astype(np.float32),z['n_'+k],z['t_'+k]) for k in ('sudor','lluvia')}
        nb=cv2.GaussianBlur(np.random.default_rng(4).standard_normal((RES,RES)).astype(np.float32),(0,0),8.0/s.mm); s.manc=nb/nb.std()
    def poner(s,sc,sudor=0.0,lluvia=0.0,t=0.0):
        """sudor y lluvia 0..1, t en segundos (mueve las gotas que bajan). Deja sc.swF (pelicula), sc.swH (altura de gotas, mm) y sc.swT (caminos)"""
        if sudor<=0.01 and lluvia<=0.01: sc.swF=sc.swH=sc.swT=None; return
        F=np.clip(sudor*(0.55+1.1*s.zona),0,1)*np.clip(s.zona*1.35,0,1); F=np.maximum(F,0.80*lluvia*s.piel); H=np.zeros((RES,RES),np.float32); Tr=np.zeros((RES,RES),np.float32)
        for k,a in (('sudor',sudor),('lluvia',lluvia)):
            if a<=0.01: continue
            g=s.g[k]; cr=np.clip((a-g[:,3])/0.22,0,1); v=cr>0; cr=cr[v]**0.5; r=g[v,2]*cr; _gotas(H,g[v,0],g[v,1],r/s.mm,0.45*r,RES)
            P,n,tt=s.c[k]; vel=(2.2 if k=='sudor' else 9.0)/s.mm                       # mm por segundo que baja una gota
            for i in range(len(n)):
                if tt[i,0]>a: continue
                L=n[i]*8.0; ciclo=L/vel+tt[i,2]; u=(t+tt[i,1]*ciclo)%ciclo; q=min(u*vel/8.0,n[i]-1.0); j=int(q); seco=np.clip(1-(u-L/vel)/max(tt[i,2],1e-3),0,1) if u>L/vel else 1.0
                pa=P[i,:j+1]; an=max(1,int(round(tt[i,3]/s.mm)))
                for b in range(0,j,4):
                    f=min(1,(b+4)/12)*seco; cv2.polylines(Tr,[np.round(pa[b:b+5]*8).astype(np.int32)],False,float(f*(0.70+0.30*b/max(j,1))),an,cv2.LINE_AA,3)
                if u<L/vel and j>1:
                    rr=tt[i,3]*0.62; _gotas(H,np.array([pa[j,1]],np.float32),np.array([pa[j,0]],np.float32),np.array([rr/s.mm],np.float32),np.array([0.5*rr],np.float32),RES)
        m=np.clip((s.manc-(0.75-0.6*lluvia))/0.5,0,1)*np.clip((F-0.3)/0.4,0,1); sc.swF=F.astype(np.float32); sc.swH=H; sc.swT=np.clip(cv2.GaussianBlur(Tr,(0,0),1.4)+0.65*m,0,1).astype(np.float32)
def hacer(sc,prev4,fmdl_cara,tools,out):
    """arma mojado_messi.npz (una vez, en la nube): zonas de la cara, gotas con su momento y caminos que siguen la gravedad sobre la malla"""
    sys.path.insert(0,tools); import brillo_aspereza_cara as bz
    Z=bz.zonas(fmdl_cara,1024); sm=bz.sm; lab=sm(Z['labio'],0.45,0.85); par=np.clip(sm(Z['parpado'],0.15,0.5),0,1)
    zona=np.clip(Z['frente']+sm(Z['entrecejo'],0.2,0.6)*0.9+sm(Z['nariz'],0.25,0.75)*0.9+sm(Z['labio'],0.08,0.3)*(1-lab)*0.8+sm(Z['menton'],0.55,0.9)*0.55+sm(Z['mejilla'],0.3,0.7)*0.45+sm(Z['cuello'],0.3,0.7)*0.5,0.25,1)*Z['piel']*(1-lab)*(1-par)
    piel=Z['piel']*(1-lab)*(1-0.6*par); nz=prev4.nz; F=sc.F[(sc.M==0)&(sc.K==0)]; e1=sc.V[F[:,1]]-sc.V[F[:,0]]; e2=sc.V[F[:,2]]-sc.V[F[:,0]]; d1=sc.UV[F[:,1]]-sc.UV[F[:,0]]; d2=sc.UV[F[:,2]]-sc.UV[F[:,0]]
    mm=float(np.sqrt(np.linalg.norm(np.cross(e1,e2),axis=1).sum()/np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]).sum()))*1000/RES; rng=np.random.default_rng(4); FR=512
    n=nz(np.cross(e1,e2)); g=np.array([0,-1.0,0]); gt=g-n*(n@g)[:,None]; E11=(e1*e1).sum(1); E12=(e1*e2).sum(1); E22=(e2*e2).sum(1); b1=(gt*e1).sum(1); b2=(gt*e2).sum(1); det=np.maximum(E11*E22-E12*E12,1e-20)
    al=(b1*E22-b2*E12)/det; be=(b2*E11-b1*E12)/det; duv=al[:,None]*d1+be[:,None]*d2; duv/=np.maximum(np.linalg.norm(duv,axis=1,keepdims=True),1e-9); stf=np.linalg.norm(gt,axis=1); fld=np.zeros((FR,FR,2),np.float32); stp=np.zeros((FR,FR),np.float32)
    for i in range(len(F)): p=np.round(sc.UV[F[i]]*FR).astype(np.int32); cv2.fillConvexPoly(fld,p,(float(duv[i,0]),float(duv[i,1]))); cv2.fillConvexPoly(stp,p,float(stf[i]))
    fld=cv2.GaussianBlur(fld,(0,0),2.0); stop=cv2.resize(np.clip(sm(Z['ceja'],0.25,0.6)+sm(Z['parpado'],0.15,0.5)+lab,0,1).astype(np.float32),(FR,FR)); cov=cv2.resize(Z['piel'],(FR,FR)); o=dict(mm=mm,zona=(cv2.resize(zona,(512,512))*255).astype(np.uint8),piel=(cv2.resize(piel,(512,512))*255).astype(np.uint8))
    for k,W,dens,ntr,anc in (('sudor',np.clip((zona-0.30)/0.6,0,1),0.30,150,(1.3,2.3)),('lluvia',piel,0.13,260,(1.4,2.8))):
        W2=cv2.resize(W.astype(np.float32),(RES,RES)); ys,xs=np.nonzero(rng.random((RES,RES))<dens*mm*mm*W2); r=rng.choice([0.38,0.70,1.25] if k=='sudor' else [0.45,0.85,1.5],size=len(ys),p=[.58,.36,.06])*rng.uniform(.8,1.25,len(ys))
        nac=np.clip(rng.uniform(0.18,1.0,len(ys))-0.22*(W2[ys,xs]-0.5),0.08,0.95) if k=='sudor' else rng.uniform(0.0,0.75,len(ys)); o['g_'+k]=np.c_[ys,xs,r,nac].astype(np.float32); C=[]; T=[]
        for q in rng.choice(RES*RES,ntr*3,p=(W2**2).ravel().astype(np.float64)/(W2.astype(np.float64)**2).sum()):
            if len(C)>=ntr: break
            x,y=(q%RES)/RES,(q//RES)/RES; pts=[]; lat=0.0
            for k_ in range(int(rng.uniform(160,560) if k=='sudor' else rng.uniform(260,900))):
                ix,iy=min(int(x*FR),FR-1),min(int(y*FR),FR-1); d=fld[iy,ix]; n_=np.hypot(*d)
                if cov[iy,ix]<0.5 or stop[iy,ix]>0.5 or stp[iy,ix]<0.12 or n_<1e-3: break
                lat=0.95*lat+rng.normal(0,0.07); x+=(d[0]/n_-d[1]/n_*lat)/RES; y+=(d[1]/n_+d[0]/n_*lat)/RES; pts.append((x*RES,y*RES))
            if len(pts)>=48: C.append(np.array(pts[::8])); T.append((rng.uniform(0.45,0.95) if k=='sudor' else rng.uniform(0.05,0.7),rng.random(),rng.uniform(4,9),rng.uniform(*anc)))
        M=max(map(len,C)); A=np.zeros((len(C),M,2),np.float16)
        for i,c in enumerate(C): A[i,:len(c)]=c; A[i,len(c):]=c[-1]
        o['c_'+k]=A; o['n_'+k]=np.array([len(c) for c in C]); o['t_'+k]=np.array(T,np.float32); print(k,'gotas',len(ys),'caminos',len(C))
    np.savez_compressed(out,**o); print(out,os.path.getsize(out)//1024,'KB')
