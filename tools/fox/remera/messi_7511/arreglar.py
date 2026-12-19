"""Messi 7511 (cuerpo custom): mangas y cinta soldadas a la remera, fuera del brazo y del cuerpo; remera fuera de la cintura del short;
short 015 igual a los demas; costura short-cintura con la misma normal; trama nueva (uni_pat_arg)."""
import sys,shutil,numpy as np,trimesh; sys.path[:0]=['/home/user/ropa','/home/user/m7511/w']
from fm import meshes_all
from fmw import write
from loops import merged,boundary_edges,loops
from scipy.spatial import cKDTree
R='/home/user/m7511/raw/7511/'; NC=R+'nocloth/#Win/'; OUT='/home/user/m7511/out/'
import os; os.makedirs(OUT+'nocloth/#Win',exist_ok=True); os.makedirs(OUT+'#Win',exist_ok=True)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def geo_normals(Ps,Fs):
    allP=np.concatenate(Ps); key=np.round(allP*2e4).astype(np.int64)
    _,wid=np.unique(key,axis=0,return_inverse=True); wid=wid.ravel(); acc=np.zeros((wid.max()+1,3)); base=0; offs=[]
    for P,F in zip(Ps,Fs):
        F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])]
        fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
        for c in range(3): np.add.at(acc,wid[base+F[:,c]],fn)
        offs.append(base); base+=len(P)
    acc/=np.linalg.norm(acc,axis=1,keepdims=True)+1e-12
    return [acc[wid[o:o+len(P)]] for o,P in zip(offs,Ps)]
def fix_frame(N0,T0,G0,G1):
    s=np.sign(np.sum(N0[:,:3]*G0,1,keepdims=True)); s[s==0]=1
    n=N0[:,:3]+s*(G1-G0); n/=np.linalg.norm(n,axis=1,keepdims=True)
    t=T0[:,:3]-n*np.sum(T0[:,:3]*n,1,keepdims=True); t/=np.linalg.norm(t,axis=1,keepdims=True)+1e-12
    return np.concatenate([n,N0[:,3:4]],1),np.concatenate([t,T0[:,3:4]],1)
class Piece:
    def __init__(s,name,path):
        s.name=name; s.path=path; f,ms=meshes_all(path); s.ms=ms
        s.P0=[m['attrs'][0].astype(np.float64) for m in ms]; s.P=[p.copy() for p in s.P0]
        s.N=[m['attrs'][2].astype(np.float64) for m in ms]; s.T=[m['attrs'][14].astype(np.float64) for m in ms]; s.F=[m['faces'] for m in ms]
        s.fixN={}   # (malla, vertice) -> normal fija (costuras)
    def cat(s): return np.concatenate(s.P)
    def split(s,X):
        out=[];o=0
        for p in s.P: out.append(X[o:o+len(p)]); o+=len(p)
        return out
def arm_rings(path):
    P,F,src,rep=merged(path); L=loops(boundary_edges(F))
    rings=[c for c in L if len(c)==20 and 0.15<abs(P[c][:,0].mean())<0.23]
    # orden a lo largo del lazo
    E=boundary_edges(F); from collections import defaultdict
    adj=defaultdict(list)
    for a,b in E: adj[a].append(b); adj[b].append(a)
    out=[]
    for c in rings:
        cs=set(c); seq=[c[0]]; prev=None
        while len(seq)<len(c):
            nx=[v for v in adj[seq[-1]] if v in cs and v!=prev and v not in seq[-2:]]
            prev=seq[-1]; seq.append(nx[0])
        out.append(np.array(seq))
    return P,rep,out
# ---------------- piezas
shirt=Piece('shirt_out',NC+'shirt_out.fmdl')
shin=Piece('shirt_in',NC+'shirt_in.fmdl'); shint=Piece('shirt_in_tight',NC+'shirt_in_tight.fmdl')
sleeves=[Piece(n,NC+n+'.fmdl') for n in ['sleeve_short_001','sleeve_short_002','sleeve_short_cap_001','sleeve_short_tight_001']]
SP,_,SR=arm_rings(shirt.path)
SNc=np.concatenate(shirt.N)
_,srep_full=None,None
# vertice concatenado de la remera para cada vertice del anillo (merged usa indices concatenados)
for pc in sleeves:
    P,rep,RR=arm_rings(pc.path); D=np.zeros_like(P); Nf={}
    flat=pc.cat()
    for ring in RR:
        side=np.sign(P[ring][:,0].mean()); sr=[r for r in SR if np.sign(SP[r][:,0].mean())==side][0]
        A=P[ring]; B=SP[sr]; best=None
        for direc in (1,-1):
            for sh in range(20):
                idx=np.roll(sr[::direc],sh); e=np.linalg.norm(A-SP[idx],axis=1).sum()
                if best is None or e<best[0]: best=(e,idx)
        idx=best[1]
        for a,b in zip(ring,idx): D[a]=SP[b]-P[a]; Nf[a]=SNc[b,:3]
    ringv=np.array(sorted(Nf)); t=cKDTree(P[ringv])
    dr,kr=t.query(flat,k=3); w=1/(dr+1e-4); w/=w.sum(1,keepdims=True)
    Dv=(D[ringv][kr]*w[...,None]).sum(1)
    big=np.linalg.norm(D[ringv],axis=1).max()
    L=0.05 if big<0.01 else 0.09
    fall=1-ss(0.0,L,dr[:,0])
    newflat=flat+Dv*fall[:,None]
    # vertices del anillo: exactos (todos los duplicados por posicion)
    for a in ringv:
        sel=np.nonzero(rep==rep[a])[0]
        newflat[sel]=P[a]+D[a]
        o=0
        for mi,p in enumerate(pc.P):
            for j in sel:
                if o<=j<o+len(p): pc.fixN[(mi,j-o)]=Nf[a]
            o+=len(p)
    pc.P=pc.split(newflat)
    print(pc.name,'costura: anillo movido max %.1f mm (caida %.0f cm)'%(big*1000,L*100))
# shirt_in: su sisa tambien a la de la remera de afuera si coincide
# ---------------- holgura: cuerpo visible (brazos, cintura, hombro) + cintura del short (solo remera de afuera)
f,bm=meshes_all('/home/user/ropa/base/body/cuerpo_u_1.fmdl')
BPs=[];BF=[];BNs=[];o=0
for m in bm[1:]: BPs.append(m['attrs'][0]);BNs.append(m['attrs'][2][:,:3]);BF.append(m['faces']+o);o+=m['nvert']
BP=np.concatenate(BPs);BN=np.concatenate(BNs);BN/=np.linalg.norm(BN,axis=1,keepdims=True);BF=np.concatenate(BF)
good=(BF[:,0]!=BF[:,1])&(BF[:,1]!=BF[:,2])&(BF[:,0]!=BF[:,2]); VIS=np.zeros(len(BP),bool); VIS[BF[good].ravel()]=True
TMB=trimesh.Trimesh(BP,BF[good],process=False); KB=cKDTree(BP)
fp,pm=meshes_all(R+'#Win/pants_out_sub.fmdl'); PSP=pm[0]['attrs'][0]; PSN=pm[0]['attrs'][2][:,:3]
TMP=trimesh.Trimesh(PSP,pm[0]['faces'],process=False)
def sd_to(tm,VN,Q):
    cp,d,tri=trimesh.proximity.closest_point(tm,Q)
    bc=np.nan_to_num(trimesh.triangles.points_to_barycentric(tm.triangles[tri],cp),nan=1/3.)
    n=(VN[tm.faces[tri]]*bc[:,:,None]).sum(1); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
    return d*np.sign(np.einsum('ij,ij->i',Q-cp,n)),n,d
def need(Q,outer):
    sd,n,d=sd_to(TMB,BN,Q); dv,kv=KB.query(Q); valid=VIS[kv]&(d<dv+0.004)
    ax=np.abs(Q[:,0])
    clr=np.where(ax>0.17,0.0055,0.003)              # brazo: 5.5 mm (el biceps se infla con la DLL); resto 3 mm
    r=np.where(valid,np.clip(clr-sd,0,0.03),0); dirn=n.copy()
    if outer.any():
        sp,npn,_=sd_to(TMP,PSN,Q[outer]); rp=np.clip(0.005-sp,0,0.03)*(Q[outer][:,1]<1.05)
        o=np.nonzero(outer)[0]; take=rp>r[o]; r[o[take]]=rp[take]; dirn[o[take]]=npn[take]
    return r,dirn
pieces=[shirt,shin,shint]+sleeves
# el escote no se mueve (ahi se sueldan los cuellos del juego)
_,_,_,_=None,None,None,None
Pm,Fm,_,_=merged(shirt.path); Lm=loops(boundary_edges(Fm)); neck=[c for c in Lm if len(c)==40 and Pm[c][:,1].mean()>1.4][0]
NECK=cKDTree(Pm[neck])
SIG=0.010
for it in range(8):
    allQ=np.concatenate([p.cat() for p in pieces]); outer=np.concatenate([np.full(len(p.cat()),p is shirt) for p in pieces])
    r,dn=need(allQ,outer)
    if r.max()<2e-4: break
    hot=np.nonzero(r>1e-4)[0]; th=cKDTree(allQ[hot])
    nb=th.query_ball_point(allQ,3*SIG)
    Dall=np.zeros_like(allQ)
    for i,js in enumerate(nb):
        if not js: continue
        js=np.array(js); g=r[hot[js]]*np.exp(-np.sum((allQ[hot[js]]-allQ[i])**2,1)/(2*SIG*SIG)); k=np.argmax(g)
        Dall[i]=dn[hot[js[k]]]*g[k]
    keep=ss(0.0,0.03,NECK.query(allQ)[0]); Dall*=keep[:,None]
    o=0
    for p in pieces:
        n=len(p.cat()); p.P=p.split(p.cat()+Dall[o:o+n]*1.1); o+=n
    print('iter',it,'hacia afuera max %.1f mm, puntos %d'%(r.max()*1000,(r>2e-4).sum()))
# ---------------- normales y escritura
def save(p,dsts):
    G0=geo_normals(p.P0,p.F); G1=geo_normals(p.P,p.F); Ns=[];Ts=[]
    for mi in range(len(p.P)):
        N2,T2=fix_frame(p.N[mi],p.T[mi],G0[mi],G1[mi])
        for (m2,j),nv in p.fixN.items():
            if m2==mi:
                N2[j,:3]=nv; t=T2[j,:3]-nv*np.dot(T2[j,:3],nv); T2[j,:3]=t/np.linalg.norm(t)
        Ns.append(N2);Ts.append(T2)
    for d in dsts:
        write(p.path,d,[q.astype(np.float32) for q in p.P],Ns,Ts)
        b=bytearray(open(d,'rb').read()); b=b.replace(b'uni_pattern.dds',b'uni_pat_arg.dds'); open(d,'wb').write(bytes(b))
    mv=np.linalg.norm(p.cat()-np.concatenate(p.P0),axis=1); print(p.name,'movido max %.1f mm, vertices >0.5 mm: %d'%(mv.max()*1000,(mv>5e-4).sum()))
O2=OUT+'nocloth/#Win/'
save(shirt,[O2+'shirt_out.fmdl',O2+'shirt_out_tight.fmdl'])
save(shin,[O2+'shirt_in.fmdl']); save(shint,[O2+'shirt_in_tight.fmdl'])
save(sleeves[0],[O2+'sleeve_short_001.fmdl']); save(sleeves[1],[O2+'sleeve_short_002.fmdl'])
save(sleeves[2],[O2+'sleeve_short_cap_001.fmdl',O2+'sleeve_short_cap_002.fmdl'])
save(sleeves[3],[O2+'sleeve_short_tight_001.fmdl',O2+'sleeve_short_tight_002.fmdl'])
# ---------------- short: 015 = el mismo que los demas; costura con la normal de la cintura
pa=Piece('pants_001',NC+'pants_001.fmdl'); pp=PSP; tpp=cKDTree(pp); d,k=tpp.query(pa.P[0]); w=d<1e-4
pa.fixN={(0,j):PSN[k[j]]/np.linalg.norm(PSN[k[j]]) for j in np.nonzero(w)[0]}
print('short: vertices de la costura',w.sum())
save(pa,[O2+'pants_%03d.fmdl'%i for i in range(1,17)])
