# Hebras cortas de relleno: nacen donde la textura de la cara (face_bsm_alp) tiene pelo PINTADO (barba, bigote, cejas, costados y
# nuca) y hay hueco entre las hebras de las tarjetas; siguen la direccion de los trazos pintados. -> /tmp/mr/fill.npz
import sys, os, numpy as np, cv2
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from scipy.spatial import cKDTree
from PIL import Image
NB_,NH_,NC_=[int(x) for x in (sys.argv[1:4] if len(sys.argv)>3 else (7000,6000,1300))]
rng=np.random.default_rng(75110); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12); sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
O='/tmp/mr/orig/'; FF=fmdl.Fmdl(O+'face_high.fmdl'); HF=fmdl.Fmdl(O+'hair_high.fmdl'); fm=fmdl.meshes(FF)
tex=np.array(Image.open(O+'face_bsm_alp.png'))[...,:3].astype(np.float32); TS=tex.shape[0]
L=tex@np.array([0.299,0.587,0.114],np.float32)
skin=cv2.GaussianBlur(np.where(L>110,L,np.nan_to_num(np.median(L[L>110]))),(0,0),60)        # claridad de la piel de alrededor
dens=np.clip((skin-L)/(0.42*skin),0,1); dens=cv2.GaussianBlur(dens,(0,0),2.0)
# direccion de los trazos (tensor de estructura)
Ls=cv2.GaussianBlur(L,(0,0),1.2); gx=cv2.Sobel(Ls,cv2.CV_32F,1,0); gy=cv2.Sobel(Ls,cv2.CV_32F,0,1)
jxx=cv2.GaussianBlur(gx*gx,(0,0),5); jyy=cv2.GaussianBlur(gy*gy,(0,0),5); jxy=cv2.GaussianBlur(gx*gy,(0,0),5)
ang=0.5*np.arctan2(2*jxy,jxx-jyy); DIRT=np.stack([-np.sin(ang),np.cos(ang)],-1)            # a lo largo del trazo (du, dv)
coh=np.sqrt((jxx-jyy)**2+4*jxy*jxy)/(jxx+jyy+1e-6)
# ---- superficie: piel de la cara y de la cabeza
V=[];N=[];UV=[];F=[];WB=[];o=0
hb={b['name']:i for i,b in enumerate(HF.bones)}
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
# ---- hebras de las tarjetas (para medir huecos y tomar direccion, color y huesos)
V4=os.environ.get('PES_V4','')=='1'      # v4 (14/12): cejas mas densas, mas largas y mas separadas de la piel
S=np.load(os.environ.get('PES_STR','/tmp/mr/strands_full.npz')); SV=S['V'].reshape(-1,2,3).mean(1); sid=S['sid'][::2]; SU2=S['UV2'][::2]
tg=np.zeros_like(SV); same=sid[1:]==sid[:-1]; dd=SV[1:]-SV[:-1]; tg[:-1][same]=dd[same]; tg[1:][same]+=dd[same]; tg=nz(tg); KT=cKDTree(SV)
tracks=np.load('/tmp/mr/tracks.npy',allow_pickle=True)
tuft=[t for t in tracks if t[:,1].min()>1150 and len(t)>50]; print('calcos de pelo corto disponibles',len(tuft))
# color de la barba (uv2 de las hebras de barba) para las cejas
beard_nodes=np.where((SV[:,1]<1.655)&(SV[:,2]>0.09))[0]
HB=np.array(Image.open(O+'hair_parts_bsm.png'))[...,:3].astype(np.float32)@np.array([0.299,0.587,0.114],np.float32)
lumS=HB[np.clip((SU2[:,1]*HB.shape[0]).astype(int),0,HB.shape[0]-1),np.clip((SU2[:,0]*HB.shape[1]).astype(int),0,HB.shape[1]-1)]
brow_nodes=beard_nodes[lumS[beard_nodes]<np.percentile(lumS[beard_nodes],35)]; lash_nodes=np.where(lumS<np.percentile(lumS,4))[0]
NCAND=1500000; tri=rng.choice(len(F),NCAND,p=area/area.sum()); r1=np.sqrt(rng.random(NCAND)); r2=rng.random(NCAND); bw=np.stack([1-r1,r1*(1-r2),r1*r2],1)
p=(V[F[tri]]*bw[...,None]).sum(1); n=nz((N[F[tri]]*bw[...,None]).sum(1)); uv=(UV[F[tri]]*bw[...,None]).sum(1); wb=(WB[F[tri]]*bw[...,None]).sum(1)
ui=np.clip((uv[:,0]*TS).astype(int),0,TS-1); vi=np.clip((uv[:,1]*TS).astype(int),0,TS-1); d=dens[vi,ui]; u,v=uv.T; x,y,z=p.T
box=lambda u0,u1,v0,v1:(u>u0)&(u<u1)&(v>v0)&(v<v1)
excl=box(.42,.58,.455,.535)|box(.415,.59,.585,.655)|box(.31,.70,.340,.400)|box(.09,.185,.36,.57)|box(.815,.91,.36,.57)
bm=((dens>0.40)&(np.arange(TS)[:,None]>.272*TS)&(np.arange(TS)[:,None]<.340*TS)&(np.arange(TS)[None,:]>.30*TS)&(np.arange(TS)[None,:]<.70*TS)).astype(np.uint8)
bm=cv2.morphologyEx(bm,cv2.MORPH_OPEN,np.ones((7,7),np.uint8)); nc_,lab,st,_=cv2.connectedComponentsWithStats(bm); big=np.argsort(-st[1:,4])[:2]+1
bm=cv2.erode(np.isin(lab,big).astype(np.uint8),np.ones((5,5),np.uint8)); print('mascara de cejas: %d px'%bm.sum())
ceja=box(.30,.70,.272,.340)&~excl&(bm[vi,ui]>0)
barba=(v>0.40)&(v<0.86)&(u>0.17)&(u<0.83)&(y<1.69)&(y>1.535)&~excl&~ceja
pelo=~barba&~ceja&~excl&(v<0.72)&(y>1.60)&((v<0.27)|(u<0.30)|(u>0.70))
dist,near=KT.query(p); gap=np.clip((dist-0.0004)/0.0016,0.15,1.0)
def pick(sel,nmax,rmin,thr,usegap=True):
    idx=np.where(sel&(d>thr))[0]; pr=np.clip(d[idx],0,1)**1.2*(gap[idx] if usegap else 1); idx=idx[rng.random(len(idx))<pr]; idx=rng.permutation(idx)
    tr=cKDTree(p[idx]); keep=np.ones(len(idx),bool)
    for i,j in sorted(tr.query_pairs(rmin)):
        if keep[i] and keep[j]: keep[j]=False
    return idx[keep][:nmax]
sets=[('barba',pick(barba,NB_,0.0008,0.22)),('pelo',pick(pelo,NH_,0.0011,0.35)),('cejas',pick(ceja,NC_,0.00028 if V4 else 0.00042,0.30,False))]
def rot(vv,ax,an):
    c,s=np.cos(an)[:,None],np.sin(an)[:,None]; return vv*c+np.cross(ax,vv)*s+ax*(ax*vv).sum(1,keepdims=True)*(1-c)
out={k:[] for k in 'V N T UV UV2 W F sid kind'.split()}; nv=0; ns=0; HW=2.2; S2=2048.0
for kind,(name,idx) in enumerate(sets):
    m=len(idx); pp=p[idx]; nn=n[idx]; t=tri[idx]
    dt=DIRT[vi[idx],ui[idx]]; g=nz(PU[t]*dt[:,:1]+PV[t]*dt[:,1:2]); g=nz(g-(g*nn).sum(1,keepdims=True)*nn)
    if name=='barba': ref=np.tile([0,-1.0,0.15],(m,1))
    elif name=='cejas':
        tt=np.clip((np.abs(pp[:,0])-0.008)/0.030,0,1); ref=np.stack([np.sign(pp[:,0])*(0.45+0.55*tt),0.70*(1-tt)-0.18*tt,-0.2*np.ones(m)],1)   # adentro hacia arriba, afuera hacia la sien y apenas abajo
    else:
        ref=tg[near[idx]]; far=dist[idx]>0.012; ref[far]=[0,-1.0,-0.3]
    sgn=np.sign((g*ref).sum(1,keepdims=True)); sgn[sgn==0]=1; g=g*sgn
    weak=coh[vi[idx],ui[idx]]<0.15; rr=nz(ref-(ref*nn).sum(1,keepdims=True)*nn); g[weak]=rr[weak]
    if name=='cejas': g=nz(0.45*g+0.55*rr); g=nz(rot(g,nn,rng.normal(0,0.08,m)))
    else: g=nz(rot(g,nn,rng.normal(0,0.16,m)))
    if name=='barba': Ln=rng.uniform(0.0035,0.0065,m)*(0.6+0.4*d[idx]); lift=np.radians(rng.uniform(22,48,m)); wid=rng.uniform(0.00009,0.00013,m)
    elif name=='cejas' and V4: Ln=rng.uniform(0.0046,0.0078,m); lift=np.radians(rng.uniform(13,26,m)); wid=rng.uniform(0.000055,0.000080,m)
    elif name=='cejas': Ln=rng.uniform(0.0030,0.0052,m); lift=np.radians(rng.uniform(5,13,m)); wid=rng.uniform(0.00006,0.00009,m)
    else: Ln=rng.uniform(0.006,0.011,m); lift=np.radians(rng.uniform(14,34,m)); wid=rng.uniform(0.00010,0.00014,m)
    nd=6 if (V4 and name=='cejas') else 4; s=np.linspace(0,1,nd)[None,:,None]; droop=rng.uniform(0.25,0.6,m)[:,None,None]; root=0.00035 if (V4 and name=='cejas') else 0.00015
    ca=np.cos(lift)[:,None,None]; sa=np.sin(lift)[:,None,None]
    P3=pp[:,None,:]+nn[:,None,:]*root+Ln[:,None,None]*(g[:,None,:]*ca*s+nn[:,None,:]*sa*(s-droop*s*s))
    side=nz(np.cross(nn,g)); side=nz(rot(side,g,rng.normal(0,0.5,m)))
    wtap=np.array({4:[1,1,0.85,0.45],5:[1,1,0.9,0.65,0.3],6:[0.9,1,1,0.85,0.6,0.25]}[nd])[None,:,None]; Lf=P3-side[:,None,:]*wid[:,None,None]*wtap; Rt=P3+side[:,None,:]*wid[:,None,None]*wtap
    nr=nz(np.cross(g,side)); nr*=np.sign((nr*nn).sum(1,keepdims=True))
    # uv1: una franja de un pelo corto calcado; uv2: color
    ti=rng.integers(0,len(tuft),m); Lpx=Ln/0.000108
    if name=='cejas': cu2=SU2[rng.choice(brow_nodes,m)]
    else:
        dk,ik=KT.query(pp,k=3); wk=1/(dk+1e-4); cu2=(SU2[ik]*wk[...,None]).sum(1)/wk.sum(1,keepdims=True)
        far=dk[:,0]>0.010
        if name=='barba' and far.any(): cu2[far]=SU2[rng.choice(beard_nodes,far.sum())]
    for k in range(m):
        tk=tuft[ti[k]]; n0=len(tk); ln=int(min(n0-1,max(24,Lpx[k]))); a0=n0-1-ln; q=tk[np.round(np.linspace(a0,n0-1,nd)).astype(int)]
        dq=nz(np.gradient(q,axis=0)); ac=np.stack([dq[:,1],-dq[:,0]],1); uu=np.stack([q-ac*HW,q+ac*HW],1).reshape(-1,2)
        out['UV'].append(np.stack([uu[:,0]/S2+0.5,uu[:,1]/S2],1))
        i0=nv+2*np.arange(nd-1)[:,None]; f=np.concatenate([i0+[0,1,2],i0+[1,3,2]])
        if (np.cross(Rt[k,0]-Lf[k,0],Lf[k,1]-Lf[k,0])*nr[k]).sum()<0: f=f[:,[0,2,1]]
        out['F'].append(f); nv+=2*nd
    out['V'].append(np.stack([Lf,Rt],2).reshape(-1,3)); nrr=np.repeat(nr[:,None,:],nd,1); sdd=np.repeat(side[:,None,:],nd,1)
    out['N'].append(np.stack([nz(nrr-0.55*sdd),nz(nrr+0.55*sdd)],2).reshape(-1,3)); out['T'].append(np.hstack([np.repeat(side,2*nd,0),np.ones((m*2*nd,1))]))
    out['UV2'].append(np.repeat(cu2,2*nd,0)); out['W'].append(np.repeat(wb[idx],2*nd,0)); out['sid'].append(np.repeat(ns+np.arange(m),2*nd)); out['kind'].append(np.full(m*2*nd,kind)); ns+=m
    print('%s: %d hebras cortas'%(name,m))
# ---- pestanas: nacen en la raiz de la tira de pestanas del juego (malla 4 de face_high) y siguen su curva raiz -> medio -> punta
lm=fm[4]; LP=lm['pos'].astype(np.float64); LU=lm['uv']; LWB=np.zeros((len(LP),len(HF.bones)))
for k in range(4):
    ids=np.array([hb.get(FF.bones[j]['name'],-1) for j in lm['idx'][:,k]]); ok=ids>=0; np.add.at(LWB,(np.where(ok)[0],ids[ok]),lm['w'][ok,k])
NL=int(sys.argv[4]) if len(sys.argv)>4 else 120
def lash(side_,rows,cnt,lmul,curl,kind=3):
    global nv,ns
    sel=np.sign(LP[:,0])==side_; cols=np.unique(np.round(LU[sel,0],2)); G=[];GW=[]
    for vr in rows:
        pts=[];ws=[]
        for cu in cols:
            k=np.where(sel&(np.abs(LU[:,0]-cu)<0.012)&(np.abs(LU[:,1]-vr)<0.012))[0]
            if len(k)==0: k=np.where(sel&(np.abs(LU[:,1]-vr)<0.012))[0]; k=k[[np.argmin(np.abs(LU[k,0]-cu))]]
            pts.append(LP[k].mean(0)); ws.append(LWB[k].mean(0))
        G.append(np.array(pts)); GW.append(np.array(ws))
    G=np.array(G); GW=np.array(GW)                                  # [fila raiz/medio/punta, columna, 3]
    u=np.sort(rng.random(cnt)); ip=lambda A:np.stack([np.interp(u,cols,A[:,j]) for j in range(A.shape[1])],1)
    r0,r1,r2=ip(G[0]),ip(G[1]),ip(G[2]); w0=ip(GW[0])
    env=0.45+0.55*np.sin(np.pi*np.clip(u*0.92+0.06,0,1))**0.8        # mas cortas en el lagrimal y el rabillo
    ln=lmul*env*rng.uniform(0.75,1.1,cnt); nd=5; s=np.linspace(0,1,nd)[None,:,None]
    d1=r1-r0; d2=r2-r0; fan=np.cross(nz(d2),nz(np.cross(d2,[0,1.0,0])))*0
    tang=nz(ip(np.gradient(G[0],axis=0)))                          # a lo largo del borde del parpado
    jit=tang*rng.normal(0,0.10,cnt)[:,None]+np.array([0,1.0,0])*rng.normal(0,0.05,cnt)[:,None]
    ctrl=r0+d1*ln[:,None]; tip=r0+(d2+jit*np.linalg.norm(d2,axis=1,keepdims=True))*ln[:,None]+np.array([0,curl,0])*ln[:,None]*np.linalg.norm(d2,axis=1,keepdims=True)
    cm=2*ctrl-0.5*(r0+tip)                                           # control de Bezier para que pase por el medio
    P3=(1-s)**2*r0[:,None,:]+2*s*(1-s)*cm[:,None,:]+s*s*tip[:,None,:]
    g=nz(tip-r0); sd=nz(np.cross(g,nz(np.cross(tang,g)))); sd=nz(tang-(tang*g).sum(1,keepdims=True)*g); nr=nz(np.cross(g,sd)); nr*=np.sign(nr[:,2:3]+1e-9)
    wid=rng.uniform(0.000045,0.000065,cnt); wtap=np.array([1,1,0.9,0.7,0.3])[None,:,None]
    Lf=P3-sd[:,None,:]*wid[:,None,None]*wtap; Rt=P3+sd[:,None,:]*wid[:,None,None]*wtap
    cu2=SU2[rng.choice(lash_nodes,cnt)]; ti=rng.integers(0,len(tuft),cnt)
    for k in range(cnt):
        tk=tuft[ti[k]]; n0=len(tk); a0=max(0,n0-1-60); q=tk[np.round(np.linspace(a0,n0-1,nd)).astype(int)]
        dq=nz(np.gradient(q,axis=0)); ac=np.stack([dq[:,1],-dq[:,0]],1); uu=np.stack([q-ac*HW,q+ac*HW],1).reshape(-1,2)
        out['UV'].append(np.stack([uu[:,0]/S2+0.5,uu[:,1]/S2],1))
        i0=nv+2*np.arange(nd-1)[:,None]; f=np.concatenate([i0+[0,1,2],i0+[1,3,2]])
        if (np.cross(Rt[k,0]-Lf[k,0],Lf[k,1]-Lf[k,0])*nr[k]).sum()<0: f=f[:,[0,2,1]]
        out['F'].append(f); nv+=2*nd
    out['V'].append(np.stack([Lf,Rt],2).reshape(-1,3)); nrr=np.repeat(nr[:,None,:],nd,1); sdd=np.repeat(sd[:,None,:],nd,1)
    out['N'].append(np.stack([nz(nrr-0.55*sdd),nz(nrr+0.55*sdd)],2).reshape(-1,3)); out['T'].append(np.hstack([np.repeat(sd,2*nd,0),np.ones((cnt*2*nd,1))]))
    out['UV2'].append(np.repeat(cu2,2*nd,0)); out['W'].append(np.repeat(w0,2*nd,0)); out['sid'].append(np.repeat(ns+np.arange(cnt),2*nd)); out['kind'].append(np.full(cnt*2*nd,kind)); ns+=cnt
    return np.linalg.norm(tip-r0,axis=1)
for sd_ in (-1,1):
    a=lash(sd_,(0.5,0.25,0.016),NL,1.0,0.12); b=lash(sd_,(0.6,0.8,0.984),int(NL*0.55),0.85,-0.05)
    print('pestanas lado %+d: %d arriba (largo medio %.1f mm, max %.1f), %d abajo (%.1f mm)'%(sd_,len(a),a.mean()*1000,a.max()*1000,len(b),b.mean()*1000))
R={k:np.concatenate(v) for k,v in out.items()}; print('relleno: %d hebras, %d vertices, %d triangulos'%(ns,len(R['V']),len(R['F'])))
np.savez(os.environ.get('PES_OUT','/tmp/mr/fill.npz'),**R)
