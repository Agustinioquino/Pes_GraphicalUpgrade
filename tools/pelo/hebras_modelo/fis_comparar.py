# (21/12 mg7osx) Compara versiones de la fisica del pelo con la MISMA vara (Agustin 16:56 local: "compara las tres versiones que
# renderizamos, y calibra la fisica"). Los mechones de medir son los de strands_v34 para todas (mismo orden de hebras en v24 y v34).
# fis_comparar.py strands_v34.npz salida.json nombre=sim_dir=strands.npz ...
import numpy as np, sys, json
from scipy.spatial import cKDTree
CID=np.load(sys.argv[1])['cid']; OUT=sys.argv[2]; res={}
def carga(STR):
    S=np.load(STR); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); nn=(np.r_[st[1:],len(sid)]-st)//2; b=st//2
    cen=(V[0::2]+V[1::2])/2; sg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(cen,axis=0),axis=1))]
    return cen[b],cen[b+nn-1],sg[b+nn-1]-sg[b],nn
def corr(a,b):                                                         # [T,n,3] x [T,n,3] -> n
    a=a-a.mean(0); b=b-b.mean(0); return (a*b).sum((0,2))/np.sqrt((a*a).sum((0,2))*(b*b).sum((0,2))+1e-30)
for arg in sys.argv[3:]:
    nom,sim,strs=arg.split('='); root,tip,L,nn=carga(strs); Ns=len(nn)
    F=np.load(sim+'/frames.npy',mmap_mode='r'); D=np.asarray(F[15:,np.arange(Ns),nn-1],np.float64)-tip; d=np.linalg.norm(D,axis=-1)*1000
    Z=dict(flequillo=(root[:,2]>.085)&(L>=.03),costados=L<.012); Z['arriba']=(L>=.025)&~Z['flequillo']; r={}
    for k,m in Z.items():
        if not m.any(): continue
        r[k+'_p50'],r[k+'_p95'],r[k+'_p99']=np.percentile(d[:,m],[50,95,99])
    lg=np.flatnonzero(L>=.025); v=np.diff(D[:,lg],axis=0); c=np.unique(CID[lg],return_inverse=True)[1]; n=np.bincount(c)
    cm=np.stack([np.stack([np.bincount(c,v[f,:,k]) for k in range(3)],-1) for f in range(len(v))])/n[None,:,None]
    ok=n[c]>=8; cc=corr(v[:,ok],cm[:,c[ok]]); r['en_mechon_p10'],r['en_mechon_p50']=np.percentile(cc,[10,50])
    ctr=np.stack([np.bincount(c,tip[lg,k])/n for k in range(3)],-1); g=np.flatnonzero(n>=8); nb=g[cKDTree(ctr[g]).query(ctr[g],k=2)[1][:,1]]
    r['entre_mechones_p50']=np.median(corr(cm[:,g],cm[:,nb]))            # mechon contra el mechon de al lado
    e=(np.abs(np.fft.rfft(v,axis=0))**2).sum((1,2))[1:]; q=np.fft.rfftfreq(len(v),1/30)[1:]; r['hz_3_6']=100*e[(q>=3)&(q<=6)].sum()/e.sum(); r['hz_8_15']=100*e[q>=8].sum()/e.sum()
    # huecos: cuanto se abre un mechon (distancia de cada punta al centro de su mechon) contra el reposo
    T=tip[lg]+D[:,lg]; ab=[np.median(np.linalg.norm(x-(np.stack([np.bincount(c,x[:,k])/n for k in range(3)],-1))[c],axis=1)) for x in (tip[lg],*T[::10])]
    r['abre_mechon_pct']=100*(np.mean(ab[1:])/ab[0]-1)
    r['curva_flequillo']=[float(x) for x in np.percentile(d[:,Z['flequillo']],95,axis=1)]; r['curva_arriba']=[float(x) for x in np.percentile(d[:,Z['arriba']],95,axis=1)]
    res[nom]={k:(v_ if isinstance(v_,list) else float(v_)) for k,v_ in r.items()}
json.dump(res,open(OUT,'w'),indent=1)
ks=[k for k in next(iter(res.values())) if not k.startswith('curva')]
print('%-22s'%''+''.join('%9s'%n for n in res))
for k in ks: print('%-22s'%k+''.join('%9.2f'%res[n][k] for n in res))
