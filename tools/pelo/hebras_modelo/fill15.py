# (20/12 noche) v15 = fill14.py con la barba corta de Messi 2026 (ver bloque BARBA v15). Lo demas igual que la v14.
# (20/12 q6o44g) BARBA Y CEJAS v14 con hebras de verdad. Pedidos de Agustin: "las cejas no me convencen aun ni la barba" (19/12),
# "no se siente como strand hair real ... el desarrollo de cada hebra, el color, la definicion, la barba" (20/12), "y la fisica y la barba y cejas?".
# Antes (v4 / v13): la barba eran 5265 hebras calcadas de las tarjetas del juego (0.33 mm de ancho, 3 nodos, rectas) + 11000 hebras de relleno
# de 4 mm (0.22 mm de ancho, 4 nodos, casi rectas); las cejas 2200 hebras rectas de 6 mm que flotaban 0.35 mm sobre la piel.
# Ahora (las reglas de un modelador de pelo: grosor real, cada pelo con su curva, mechones, la forma la da el conjunto):
# - BARBA: todas las hebras nuevas; las calcadas quedan como GUIAS (largo, direccion y color de la barba del juego). 20000 pelos de 6 nodos,
#   cinta de 0.15-0.20 mm (con el alfa del pelo calcado se ve como 0.10-0.14): salen de la piel a 28-48 grados y se acuestan (6-16), ondulados
#   (onda de 4-7 mm, 14-30 grados) y agrupados en mechones de ~2.5 mm. Bigote (huesos skf_lip_t) mas acostado y con la mitad de onda.
#   Color: de 2 guias cercanas al azar, la mas oscura (mismo tono que la v13).
# - CEJAS: 3600 pelos de 7 nodos y 0.08-0.11 mm, pegados a la piel (salen a 16-26 grados y quedan a 2-6; 4 % rebeldes a 10-16), en espiga
#   como una ceja real: la cabeza (lado de la nariz) para arriba, el cuerpo con los de abajo hacia arriba y afuera y los de arriba hacia
#   abajo y afuera, la cola hacia la sien y abajo; la punta se curva hacia lo largo de la ceja. Mas cortos en la cabeza y la cola.
# - Pestanas y pelo corto de la nuca: los mismos de fill_v4.
# fill14.py [n_barba n_cejas] -> /tmp/mr/fill_v14.npz y /tmp/mr/strands_v14.npz (= strands_v13m sin las hebras calcadas de la barba)
# build: PES_SIN_CASQUETE=1 build3.py /tmp/mr/strands_v14.npz /tmp/mr/fill_v14.npz salida -> face.fpk v14 (61E727E0)
import sys, os, numpy as np, cv2
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from scipy.spatial import cKDTree
from PIL import Image
NB_,NC_=[int(x) for x in (sys.argv[1:3] if len(sys.argv)>2 else (22000,3600))]
STR_IN=os.environ.get('PES_STR','/tmp/mr/strands_v13m.npz'); FILL_IN=os.environ.get('PES_FILL','/tmp/mr/fill_v4.npz')
OUT_F=os.environ.get('PES_OUT','/tmp/mr/fill_v15.npz'); OUT_S=os.environ.get('PES_OUT_STR','/tmp/mr/strands_v15.npz')
rng=np.random.default_rng(14020); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12); sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
O='/tmp/mr/orig/'; FF=fmdl.Fmdl(O+'face_high.fmdl'); HF=fmdl.Fmdl(O+'hair_high.fmdl'); fm=fmdl.meshes(FF)
# ---- textura pintada de la cara: densidad y direccion de los trazos (igual que fill.py)
tex=np.array(Image.open(O+'face_bsm_alp.png'))[...,:3].astype(np.float32); TS=tex.shape[0]
L=tex@np.array([0.299,0.587,0.114],np.float32)
skin=cv2.GaussianBlur(np.where(L>110,L,np.nan_to_num(np.median(L[L>110]))),(0,0),60)
dens=np.clip((skin-L)/(0.42*skin),0,1); dens=cv2.GaussianBlur(dens,(0,0),2.0)
Ls=cv2.GaussianBlur(L,(0,0),1.2); gx=cv2.Sobel(Ls,cv2.CV_32F,1,0); gy=cv2.Sobel(Ls,cv2.CV_32F,0,1)
jxx=cv2.GaussianBlur(gx*gx,(0,0),5); jyy=cv2.GaussianBlur(gy*gy,(0,0),5); jxy=cv2.GaussianBlur(gx*gy,(0,0),5)
ang=0.5*np.arctan2(2*jxy,jxx-jyy); DIRT=np.stack([-np.sin(ang),np.cos(ang)],-1); coh=np.sqrt((jxx-jyy)**2+4*jxy*jxy)/(jxx+jyy+1e-6)
# ---- piel de la cara y de la cabeza (posicion, normal, uv, huesos del hair_high)
V=[];N=[];UV=[];F=[];WB=[];o=0; hb={b['name']:i for i,b in enumerate(HF.bones)}
for mi in (1,2,3):
    m=fm[mi]; V.append(m['pos']);N.append(m['nrm'][:,:3]);UV.append(m['uv']);F.append(m['faces']+o);o+=len(m['pos'])
    wb=np.zeros((len(m['pos']),len(HF.bones)))
    for k in range(4):
        ids=np.array([hb.get(FF.bones[j]['name'],-1) for j in m['idx'][:,k]]); ok=ids>=0; np.add.at(wb,(np.where(ok)[0],ids[ok]),m['w'][ok,k])
    WB.append(wb)
V=np.concatenate(V).astype(np.float64);N=nz(np.concatenate(N).astype(np.float64));UV=np.concatenate(UV).astype(np.float64);F=np.concatenate(F);WB=np.concatenate(WB)
a_,b_,c_=V[F[:,0]],V[F[:,1]],V[F[:,2]]; area=0.5*np.linalg.norm(np.cross(b_-a_,c_-a_),axis=1)
q=UV[F]; e1=b_-a_; e2=c_-a_; d1=q[:,1]-q[:,0]; d2=q[:,2]-q[:,0]; det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]; det=np.where(np.abs(det)<1e-14,1e-14,det)
PU=(e1*d2[:,1:2]-e2*d1[:,1:2])/det[:,None]; PV=(e2*d1[:,0:1]-e1*d2[:,0:1])/det[:,None]
NCAND=1500000; tri=rng.choice(len(F),NCAND,p=area/area.sum()); r1=np.sqrt(rng.random(NCAND)); r2=rng.random(NCAND); bw=np.stack([1-r1,r1*(1-r2),r1*r2],1)
p=(V[F[tri]]*bw[...,None]).sum(1); n=nz((N[F[tri]]*bw[...,None]).sum(1)); uv=(UV[F[tri]]*bw[...,None]).sum(1)
wbf=lambda idx:(WB[F[tri[idx]]]*bw[idx][...,None]).sum(1)   # pesos de huesos solo de los elegidos (1.5 M x 38 no entra en memoria)
ui=np.clip((uv[:,0]*TS).astype(int),0,TS-1); vi=np.clip((uv[:,1]*TS).astype(int),0,TS-1); d=dens[vi,ui]; u,v=uv.T; x,y,z=p.T
SKT=cKDTree(p[::3]); SKN=n[::3]                       # piel densa para que ningun pelo se meta adentro
box=lambda u0,u1,v0,v1:(u>u0)&(u<u1)&(v>v0)&(v<v1)
excl=box(.42,.58,.455,.535)|box(.415,.59,.585,.655)|box(.31,.70,.340,.400)|box(.09,.185,.36,.57)|box(.815,.91,.36,.57)
bm=((dens>0.40)&(np.arange(TS)[:,None]>.272*TS)&(np.arange(TS)[:,None]<.340*TS)&(np.arange(TS)[None,:]>.30*TS)&(np.arange(TS)[None,:]<.70*TS)).astype(np.uint8)
bm=cv2.morphologyEx(bm,cv2.MORPH_OPEN,np.ones((7,7),np.uint8)); nc_,lab,st,_=cv2.connectedComponentsWithStats(bm); big=np.argsort(-st[1:,4])[:2]+1
bm=cv2.erode(np.isin(lab,big).astype(np.uint8),np.ones((5,5),np.uint8)); print('mascara de cejas: %d px'%bm.sum())
ceja=box(.30,.70,.272,.340)&~excl&(bm[vi,ui]>0)
barba=(v>0.40)&(v<0.86)&(u>0.17)&(u<0.83)&(y<1.69)&(y>1.535)&~excl&~ceja
def pick(sel,nmax,rmin,thr):
    idx=np.where(sel&(d>thr))[0]; pr=np.clip(d[idx],0,1)**1.2; idx=idx[rng.random(len(idx))<pr]; idx=rng.permutation(idx)
    tr=cKDTree(p[idx]); keep=np.ones(len(idx),bool)
    for i,j in sorted(tr.query_pairs(rmin)):
        if keep[i] and keep[j]: keep[j]=False
    return idx[keep][:nmax]
def rot(vv,ax,an):
    c,s=np.cos(an)[...,None],np.sin(an)[...,None]; return vv*c+np.cross(ax,vv)*s+ax*(ax*vv).sum(-1,keepdims=True)*(1-c)
# ---- hebras del pelo (v13m): las calcadas de la barba (mas de la mitad de los vertices con peso > 0.05 a huesos skf_, misma regla que build3.py) = GUIAS
S=dict(np.load(STR_IN)); sS=S['sid']; stS=np.flatnonzero(np.r_[True,np.diff(sS)!=0]); enS=np.r_[stS[1:],len(sS)]   # dict: cada S['V'] de un npz lo vuelve a leer del zip (se comia la memoria)
g0=[HF.bones[i]['name'] for i in HF.groups[0]]; skf0=np.array([nm.startswith('skf_') for nm in g0])
vb=(S['W'][:,:len(skf0)][:,skf0]>0.05).any(1); isB=np.add.reduceat(vb.astype(float),stS)/(enS-stS)>0.5
GR=[];GD=[];GL=[];GU2=[]
for i in np.flatnonzero(isB):
    P=S['V'][stS[i]:enS[i]]; c=(P[0::2]+P[1::2])/2; l=np.linalg.norm(np.diff(c,axis=0),axis=1).sum()
    if l<1e-4: continue
    GR.append(c[0]); GD.append(nz(c[-1]-c[0])); GL.append(l); GU2.append(S['UV2'][stS[i]])
GR=np.array(GR); GD=np.array(GD); GL=np.array(GL); GU2=np.array(GU2); GKT=cKDTree(GR)
print('guias de la barba (hebras calcadas que se reemplazan): %d, largo p10/50/90 = %.1f / %.1f / %.1f mm'%(len(GR),*np.percentile(GL,[10,50,90])*1000))
keepS=np.repeat(~isB,enS-stS); re=-np.ones(len(sS),int); re[keepS]=np.arange(keepS.sum()); fS=S['F']; fk=keepS[fS[:,0]]
assert (keepS[fS[fk]]).all()
Snew={k:S[k][keepS] for k in ('V','N','T','UV','UV2','W','sid')}; Snew['F']=re[fS[fk]]
_,inv=np.unique(Snew['sid'],return_inverse=True); Snew['sid']=inv
if 'cid' in S: Snew['cid']=S['cid'][~isB]
np.savez(OUT_S,**Snew); print('pelo sin las calcadas de la barba: %d hebras, %d vertices -> %s'%(inv.max()+1,len(Snew['V']),OUT_S))
# color (uv2) de barba y cejas: el de las hebras de la barba del juego; las cejas con las mas oscuras
HB=np.array(Image.open(O+'hair_parts_bsm.png'))[...,:3].astype(np.float32)@np.array([0.299,0.587,0.114],np.float32)
lumG=HB[np.clip((GU2[:,1]*HB.shape[0]).astype(int),0,HB.shape[0]-1),np.clip((GU2[:,0]*HB.shape[1]).astype(int),0,HB.shape[1]-1)]
browU2=GU2[lumG<np.percentile(lumG,35)]
tracks=np.load('/tmp/mr/tracks.npy',allow_pickle=True); tuft=[t for t in tracks if t[:,1].min()>1150 and len(t)>50]
out={k:[] for k in 'V N T UV UV2 W F sid kind'.split()}; nv=0; ns=0; HW=2.2; S2=2048.0; ND=7
WTAPS={5:np.array([1,0.95,0.8,0.55,0.22]),6:np.array([1,1,0.92,0.75,0.5,0.22]),7:np.array([1,1,0.95,0.85,0.7,0.5,0.22])}
def emit(P3,n0,wid,cu2,wbs,kind,twist):
    """P3 [m,ND,3] centro de cada nodo; n0 normal de la piel en la raiz; cinta de 2 vertices por nodo, como fill.py"""
    global nv,ns
    m,ND=P3.shape[:2]; WTAP=WTAPS[ND]; dd=np.gradient(P3,axis=1); dd=nz(dd)
    side=nz(np.cross(n0[:,None,:],dd)); side=nz(rot(side,dd,np.repeat(twist[:,None],ND,1)))
    nr=nz(np.cross(dd,side)); nr*=np.sign((nr*n0[:,None,:]).sum(-1,keepdims=True)+1e-9)
    w=wid[:,None,None]*WTAP[None,:,None]; Lf=P3-side*w; Rt=P3+side*w
    Lpx=np.linalg.norm(np.diff(P3,axis=1),axis=-1).sum(1)/0.000108; ti=rng.integers(0,len(tuft),m)
    for k in range(m):
        tk=tuft[ti[k]]; n0_=len(tk); ln=int(min(n0_-1,max(24,Lpx[k]))); a0=n0_-1-ln; qq=tk[np.round(np.linspace(a0,n0_-1,ND)).astype(int)]
        dq=nz(np.gradient(qq,axis=0)); ac=np.stack([dq[:,1],-dq[:,0]],1); uu=np.stack([qq-ac*HW,qq+ac*HW],1).reshape(-1,2)
        out['UV'].append(np.stack([uu[:,0]/S2+0.5,uu[:,1]/S2],1))
        i0=nv+2*np.arange(ND-1)[:,None]; f=np.concatenate([i0+[0,1,2],i0+[1,3,2]])
        if (np.cross(Rt[k,0]-Lf[k,0],Lf[k,1]-Lf[k,0])*nr[k,0]).sum()<0: f=f[:,[0,2,1]]
        out['F'].append(f); nv+=2*ND
    out['V'].append(np.stack([Lf,Rt],2).reshape(-1,3))
    out['N'].append(np.stack([nz(nr-0.55*side),nz(nr+0.55*side)],2).reshape(-1,3))
    out['T'].append(np.hstack([np.repeat(side.reshape(-1,3),2,0),np.ones((m*2*ND,1))]))
    out['UV2'].append(np.repeat(cu2,2*ND,0)); out['W'].append(np.repeat(wbs,2*ND,0)); out['sid'].append(np.repeat(ns+np.arange(m),2*ND)); out['kind'].append(np.full(m*2*ND,kind)); ns+=m
def grow(root,n0,e0,Ln,lift0,lift1,az,hmin):
    ND=az.shape[1]+1
    """nodos de cada pelo: sale de la piel a lift0 y se acuesta hasta lift1; az [m,ND-1] giro sobre la piel por tramo (curva / onda)"""
    m=len(root); b0=nz(np.cross(n0,e0)); P3=np.zeros((m,ND,3)); P3[:,0]=root; t=np.linspace(0,1,ND-1)[None,:]
    lift=lift0[:,None]+(lift1-lift0)[:,None]*sm(t*1.6)
    for j in range(ND-1):
        a=az[:,j:j+1]; dj=np.cos(lift[:,j:j+1])*(np.cos(a)*e0+np.sin(a)*b0)+np.sin(lift[:,j:j+1])*n0
        P3[:,j+1]=P3[:,j]+dj*(Ln/(ND-1))[:,None]
    for it in range(2):                                   # ninguno adentro de la piel (en lo concavo, debajo del menton)
        flat=P3[:,1:].reshape(-1,3); _,k=SKT.query(flat,workers=-1); nk=SKN[k]; h=((flat-p[::3][k])*nk).sum(1)
        hm=np.repeat(hmin[:,1:],1,0).reshape(-1); fix=np.maximum(hm-h,0)[:,None]*nk; P3[:,1:]+= fix.reshape(m,ND-1,3)
    return P3
# ---- BARBA v15: la de Messi de 2026 (foto 2026_Lionel_Messi_(cropped).jpg de Commons; Agustin: "la cara es el Messi actual, actualizado
# a noviembre"): barba CORTA y tupida, 3-6 mm, mas larga y densa en menton, bigote y mandibula, mas corta y rala hacia arriba en la
# mejilla, y SIN pelo al costado de la nariz (Agustin 20/12: "el pelo que esta a los costados de la nariz no deberia estar").
# Pelos cortos casi rectos (una curva suave, sin onda), que salen a 35-55 grados y bajan a 14-26: se paran un poco, como una barba corta.
ylim_x=np.array([0,0.018,0.030,0.038,0.050,0.062,0.075,0.2]); ylim_y=np.array([1.652,1.650,1.640,1.634,1.648,1.668,1.705,1.705])   # borde de arriba (frente: x lado, y alto)
ylim=lambda px:np.interp(np.abs(px),ylim_x,ylim_y)
fadeB=np.clip((ylim(x)-y)/0.005,0,1)                     # 0 en el borde, 1 a 5 mm por debajo
barba=barba&(y<ylim(x))
d=d*np.where(barba,0.35+0.65*fadeB,1.0)                  # cerca del borde: menos pelos
ib=pick(barba,NB_,float(os.environ.get('RB','0.00050')),0.20); m=len(ib); pp=p[ib]; nn=n[ib]; t_=tri[ib]; fb=fadeB[ib]
dt=DIRT[vi[ib],ui[ib]]; gt=nz(PU[t_]*dt[:,:1]+PV[t_]*dt[:,1:2]); gt=nz(gt-(gt*nn).sum(1,keepdims=True)*nn)
dk,ik=GKT.query(pp,k=6,distance_upper_bound=0.009); okk=np.isfinite(dk); ik=np.where(okk,ik,0); wk=np.where(okk,np.exp(-(np.where(okk,dk,1)/0.004)**2),0)
sw=wk.sum(1); gg=(GD[ik]*wk[...,None]).sum(1); gg=nz(gg-(gg*nn).sum(1,keepdims=True)*nn)
down=np.tile([0,-1.0,0.25],(m,1)); down=nz(down-(down*nn).sum(1,keepdims=True)*nn)
ref=np.where((sw>0.05)[:,None],nz(0.6*gg+0.4*down),down)
gt*=np.sign((gt*ref).sum(1,keepdims=True)+1e-9); weak=coh[vi[ib],ui[ib]]<0.15; gt[weak]=ref[weak]
e0=nz(0.7*ref+0.3*gt)
cc=rng.permutation(ib)[:8000]; tr_=cKDTree(p[cc]); kc=np.ones(len(cc),bool)   # mechoncitos de ~2 mm: pelos vecinos para el mismo lado
for i_,j_ in sorted(tr_.query_pairs(0.0020)):
    if kc[i_] and kc[j_]: kc[j_]=False
cl=cc[kc]; CKT=cKDTree(p[cl]); _,ci=CKT.query(pp); ncl=len(cl)
e0=nz(rot(e0,nn,rng.normal(0,0.14,ncl)[ci]+rng.normal(0,0.10,m)))
ax_=np.abs(pp[:,0]); yy_=pp[:,1]
chin=np.exp(-(ax_/0.030)**2)*np.clip((1.632-yy_)/0.016,0,1)           # menton (debajo del labio)
must=np.exp(-(ax_/0.030)**4)*np.clip((yy_-1.634)/0.005,0,1)            # bigote
jaw=np.clip((1.605-yy_)/0.02,0,1)*0.6                                   # mandibula y debajo
Ln=(0.0031+0.0026*chin+0.0016*must+0.0012*jaw)*rng.uniform(0.80,1.20,m)*(0.55+0.45*fb)
lip=np.array([b_['name'].startswith('skf_lip_t') for b_ in HF.bones]); wbB=wbf(ib); big_=must>0.5
lift0=np.radians(rng.uniform(35,55,m)); lift1=np.radians(np.where(big_,rng.uniform(10,18,m),rng.uniform(14,26,m)))
NDB=5; bendB=np.radians(rng.normal(0,9,m))                               # una curva suave por pelo (sin onda)
az=bendB[:,None]*np.linspace(0,1,NDB-1)[None,:]
hmin=np.linspace(0.00005,0.00025,NDB)[None,:].repeat(m,0)
P3=grow(pp+nn*0.00005,nn,e0,Ln,lift0,lift1,az,hmin)
wid=rng.uniform(0.000065,0.000090,m)                                    # cinta 0.13-0.18 mm (con el alfa del pelo calcado se ve ~0.10-0.13)
_,ik6=GKT.query(pp,k=6); ja=ik6[np.arange(m),rng.integers(0,6,m)]; jb=ik6[np.arange(m),rng.integers(0,6,m)]; cu2=GU2[np.where(lumG[ja]<=lumG[jb],ja,jb)]   # de 2 guias cercanas, la mas oscura
emit(P3,nn,wid,cu2,wbB,0,rng.normal(0,0.5,m))
Lr=np.linalg.norm(np.diff(P3,axis=1),axis=-1).sum(1)
print('barba v15: %d pelos (%d de bigote), largo p10/50/90 %.1f / %.1f / %.1f mm (menton %.1f, mejilla alta %.1f), ancho %.2f-%.2f mm, raices sobre el borde 0'%(m,big_.sum(),*np.percentile(Lr,[10,50,90])*1000,np.median(Lr[chin>0.6])*1000 if (chin>0.6).any() else 0,np.median(Lr[fb<0.5])*1000 if (fb<0.5).any() else 0,2*wid.min()*1000,2*wid.max()*1000))
# ---- CEJAS (en espiga): s = de la cabeza (nariz) a la cola (sien), a = del borde de abajo (ojo) al de arriba
ic=pick(ceja,NC_,float(os.environ.get('RC','0.00022')),0.30); m=len(ic); pp=p[ic]; nn=n[ic]; t_=tri[ic]; uc,vc=u[ic],v[ic]
sS_=np.zeros(m); aA=np.zeros(m); bL=np.zeros((m,3))
ys,xs=np.nonzero(bm)
for sg in (-1,1):
    k=(uc-0.5)*sg>0; kx=(xs/TS-0.5)*sg>0; mu=xs[kx]/TS; mv=ys[kx]/TS
    edges=np.linspace(mu.min(),mu.max(),41); cen=0.5*(edges[1:]+edges[:-1]); lo=np.zeros(40); hi=np.zeros(40)
    for j in range(40):
        s_=(mu>=edges[j])&(mu<=edges[j+1]); lo[j],hi[j]=(np.percentile(mv[s_],[3,97]) if s_.sum()>3 else (np.nan,np.nan))
    okj=np.isfinite(lo); lo=np.interp(cen,cen[okj],lo[okj]); hi=np.interp(cen,cen[okj],hi[okj])
    lo=np.convolve(np.pad(lo,3,mode='edge'),np.ones(7)/7,'valid'); hi=np.convolve(np.pad(hi,3,mode='edge'),np.ones(7)/7,'valid')
    umed=mu.min() if sg>0 else mu.max(); ulat=mu.max() if sg>0 else mu.min()
    sS_[k]=np.clip((uc[k]-umed)/(ulat-umed),0,1)
    vlo=np.interp(uc[k],cen,lo); vhi=np.interp(uc[k],cen,hi); aA[k]=np.clip((vhi-vc[k])/np.maximum(vhi-vlo,1e-6),0,1)   # v crece hacia abajo: vhi = borde de abajo
    vmid=0.5*(lo+hi); dv=np.gradient(vmid,cen); du=np.sign(ulat-umed)
    bL[k]=nz(PU[t_[k]]*du+PV[t_[k]]*(np.interp(uc[k],cen,dv)*du)[:,None])
bL=nz(bL-(bL*nn).sum(1,keepdims=True)*nn); bL*=np.sign(bL[:,0:1]*np.sign(pp[:,0:1])+1e-9)        # hacia la sien
upv=nz(np.cross(nn,bL)); upv*=np.sign(upv[:,1:2]+1e-9)
th_body=np.radians(35-55*aA); th_head=np.radians(rng.uniform(62,82,m)); th_tail=np.radians(12-40*aA)
wh=1-sm((sS_-0.10)/0.18); wt=sm((sS_-0.66)/0.22)
th=th_head*wh+th_body*(1-wh)*(1-wt)+th_tail*(1-wh)*wt+np.radians(rng.normal(0,6,m))
e0=nz(np.cos(th)[:,None]*bL+np.sin(th)[:,None]*upv)
Ln=np.interp(sS_,[0,0.18,0.5,0.85,1],[0.0040,0.0062,0.0078,0.0064,0.0050])*rng.uniform(0.82,1.1,m)
lift0=np.radians(rng.uniform(16,26,m)); lift1=np.radians(np.where(rng.random(m)<0.04,rng.uniform(10,16,m),rng.uniform(2,6,m)))   # 4 % rebeldes
s1=np.sign((np.cross(nn,bL)*upv).sum(1)+1e-9)                                                  # de que lado gira az (cambia con la ceja)
bend=-s1*np.sign(th)*np.radians(rng.uniform(8,20,m))*(1-wh)                                       # la punta se curva hacia lo largo de la ceja
az=bend[:,None]*sm(np.linspace(0,1,ND-1))[None,:]
hmin=np.linspace(0.00004,0.00012,ND)[None,:].repeat(m,0)
P3=grow(pp+nn*0.00004,nn,e0,Ln,lift0,lift1,az,hmin)
wid=rng.uniform(0.000040,0.000055,m); cu2=browU2[rng.integers(0,len(browU2),m)]
emit(P3,nn,wid,cu2,wbf(ic),2,rng.normal(0,0.35,m))
Lr=np.linalg.norm(np.diff(P3,axis=1),axis=-1).sum(1)
print('cejas: %d pelos, largo p10/50/90 %.1f / %.1f / %.1f mm, ancho %.2f-%.2f mm'%(m,*np.percentile(Lr,[10,50,90])*1000,2*wid.min()*1000,2*wid.max()*1000))
# ---- pelo corto de la nuca y pestanas: los de fill_v4 tal cual
B=dict(np.load(FILL_IN)); kb=B['kind']
for kk in (1,3):
    sel=np.flatnonzero(kb==kk); f=B['F']; fsel=np.isin(f[:,0],sel); re=-np.ones(len(kb),int); re[sel]=np.arange(len(sel))+nv
    for kname in ('V','N','T','UV','UV2','W'): out[kname].append(B[kname][sel])
    out['F'].append(re[f[fsel]]); _,inv=np.unique(B['sid'][sel],return_inverse=True); out['sid'].append(inv+ns); out['kind'].append(np.full(len(sel),kk))
    nv+=len(sel); ns+=inv.max()+1; print('%s: %d hebras de fill_v4'%('nuca' if kk==1 else 'pestanas',inv.max()+1))
R={k:np.concatenate(vv) for k,vv in out.items()}
print('relleno v15: %d hebras, %d vertices, %d triangulos'%(R['sid'].max()+1,len(R['V']),len(R['F'])))
assert R['F'].max()<len(R['V']) and np.isfinite(R['V']).all()
np.savez(OUT_F,**R); print(OUT_F)
