# (21/12 mg7osx, Agustin 17:23 local: "deberias medir la direccion el esfuerzo y fuerza del movimiento caida etc") DIRECCION, FUERZA, ESFUERZO.
# fis_fuerzas.py strands.npz sim_dir [sim_dir ...]   (frames.npy en la cabeza; head.npy = velocidad y aceleracion de la cabeza, en la cabeza)
#  fuerza    : tiron de la inercia sobre una hebra de 4 cm (lambda 6.5 mg/m, Goldstein 2012) en uN; su peso son 2.6 uN
#  direccion : angulo entre hacia donde salen las puntas y hacia donde empuja la inercia (0 = siguen el golpe; 90 = de costado; 180 = al reves),
#              solo la parte que la hebra puede seguir (perpendicular a ella) y en los cuadros con mas de 0.3 g, probando 0..4 cuadros de retraso
#  esfuerzo  : cuanto se dobla la hebra en total, comparado con lo que se doblaria SOLO por su peso puesta de costado (viga, EI 8e-9)
#  mechones  : angulo entre lo que hace un mechon y el de al lado (0 = van iguales)
import numpy as np, sys
from scipy.spatial import cKDTree
S=np.load(sys.argv[1]); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); nn=(np.r_[st[1:],len(sid)]-st)//2; b=st//2
cen=(V[0::2]+V[1::2])/2; sg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(cen,axis=0),axis=1))]; L=sg[b+nn-1]-sg[b]; root,tip=cen[b],cen[b+nn-1]
fl=(root[:,2]>.085)&(L>=.03); ar=(L>=.025)&~fl; nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
c=np.unique(S['cid'],return_inverse=True)[1]; sag=6.5e-6*9.81*L**4/(8*8e-9)
print('%-10s %15s %15s | %21s | %21s | %14s'%('','fuerza uN','max','direccion / retraso','esfuerzo (x su peso)','mechon vecino'))
print('%-10s %15s %15s | %10s %10s | %10s %10s | %14s'%('','p50','p95','flequillo','arriba','flequillo','arriba','grados p50'))
for sim in sys.argv[2:]:
    F=np.load(sim+'/frames.npy',mmap_mode='r'); H=np.load(sim+'/head.npy').astype(float); a=H[:,3:]; am=np.linalg.norm(a,axis=1)/9.81
    D=np.asarray(F[:,np.arange(len(nn)),nn-1],float)-tip; fN=6.5e-6*.04*am*9.81*1e6; row=[]
    for m in (fl,ar):
        k=np.unique(c[m]); k=k[np.bincount(c[m],minlength=c.max()+1)[k]>=8]; n=np.bincount(c[m],minlength=c.max()+1)
        X=np.stack([np.stack([np.bincount(c[m],D[f][m][:,q],minlength=c.max()+1) for q in range(3)],-1) for f in range(len(D))])[:,k]/n[k][None,:,None]
        T=nz(np.stack([np.bincount(c[m],(tip-root)[m][:,q],minlength=c.max()+1) for q in range(3)],-1)[k]); X=X-X[8:].mean(0)
        P=-(a-a[8:].mean(0)); best=(999,0)
        for lag in range(5):
            u=P[8:len(D)-4]; y=X[8+lag:len(D)-4+lag]; w=np.linalg.norm(u,axis=1)>.3*9.81; g=u[:,None]-(u[:,None]*T).sum(-1,keepdims=True)*T
            ok=w[:,None]&(np.linalg.norm(y,axis=-1)>.0005)
            if ok.sum()>20:
                q=np.degrees(np.arccos(np.clip((nz(g)*nz(y)).sum(-1)[ok],-1,1))); best=min(best,(np.median(q),lag))
        row.append((best,np.percentile((np.linalg.norm(D[8:],axis=-1)/np.maximum(sag,1e-5))[:,m],95),k,X))
    k,X=row[1][2:]; ct=np.stack([np.bincount(c[ar],tip[ar][:,q],minlength=c.max()+1) for q in range(3)],-1)[k]/np.bincount(c[ar],minlength=c.max()+1)[k][:,None]; nb=cKDTree(ct).query(ct,k=2)[1][:,1]
    v=np.diff(X,axis=0); sp=np.linalg.norm(v,axis=-1); ok=(sp>np.percentile(sp,50))&(sp[:,nb]>np.percentile(sp,50)); an=np.degrees(np.arccos(np.clip((nz(v)*nz(v[:,nb])).sum(-1)[ok],-1,1)))
    d=lambda r:'%3.0f gr / %d'%r[0] if r[0][0]<999 else 'sin golpe'
    print('%-10s %15.1f %15.1f | %10s %10s | %10.1f %10.1f | %14.0f'%(sim.split('/')[-1],np.median(fN),np.percentile(fN,95),d(row[0]),d(row[1]),row[0][1],row[1][1],np.median(an)))
