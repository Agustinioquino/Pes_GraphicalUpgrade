# Hebras reales para el Messi (7511) que carga el juego: cada hebra pintada de cada tarjeta de la malla 0 pasa a ser una cinta 3D propia.
# strands3.py [densidad] [paso px] [copias] [ancho] -> /tmp/mr/strands_v4.npz   (v4, 14/12, Agustin: "aumentar la resolucion a las hebras del pelo para
# que no se vean de tan baja calidad"): nodos densos sobre el trazo calcado y despues se sacan los que no aportan curva (tolerancia 0.16 mm),
# cinta mas fina que se afina hacia la punta, y copias corridas de cada hebra para no perder cobertura.
import sys, numpy as np
D=np.load('/tmp/mr/m0.npz'); T=D['T']; tl=D['tl']; P=D['a0']; N=D['a2'][:,:3]; TG=D['a14']; COL=D['a3']; WT=D['a1']; IX=D['a7'].astype(int); UV=D['a8']; UV2=D['a9']
tracks=np.load('/tmp/mr/tracks.npy',allow_pickle=True)
DENS=float(sys.argv[1]) if len(sys.argv)>1 else 1.0; STEP=float(sys.argv[2]) if len(sys.argv)>2 else 14.0; CL=float(sys.argv[3]) if len(sys.argv)>3 else 0.4; WS=float(sys.argv[4]) if len(sys.argv)>4 else 0.62; TOL=float(sys.argv[5]) if len(sys.argv)>5 else 0.00016
rng=np.random.default_rng(7511); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
S=2048.0; HW=2.4; MINPX=26; NB=int(IX.max())+1
topx=lambda uv: np.stack([(uv[...,0]-0.5)*S,uv[...,1]*S],-1)
Wd=np.zeros((len(P),NB))
for k in range(4): np.add.at(Wd,(np.arange(len(P)),IX[:,k]),WT[:,k])
Wd/=Wd.sum(1,keepdims=True)
tb=np.array([[t[:,0].min(),t[:,0].max(),t[:,1].min(),t[:,1].max()] for t in tracks])
def rdp(p,tol):           # nodos que hacen falta para seguir la curva
    keep=np.zeros(len(p),bool); keep[[0,-1]]=True; st=[(0,len(p)-1)]
    while st:
        a,b=st.pop()
        if b-a<2: continue
        ab=p[b]-p[a]; L=np.linalg.norm(ab); q=p[a+1:b]-p[a]
        d=np.linalg.norm(np.cross(q,ab),axis=1)/L if L>1e-9 else np.linalg.norm(q,axis=1); i=int(d.argmax())
        if d[i]>tol or b-a>10: keep[a+1+i]=True; st+=[(a,a+1+i),(a+1+i,b)]
    return np.where(keep)[0]
def rot(v,ax,ang):
    c,s=np.cos(ang),np.sin(ang); return v*c+np.cross(ax,v)*s+ax*(ax*v).sum(-1,keepdims=True)*(1-c)
V=[];NN=[];TT=[];UU=[];U2=[];CC=[];WW=[];FF=[];SID=[];CID=[]; nv=0; ns=0
for c in range(tl.max()+1):
    tr=T[tl==c]; uvp=topx(UV[tr])
    bb=[uvp[...,0].min(),uvp[...,0].max(),uvp[...,1].min(),uvp[...,1].max()]
    cand=np.where((tb[:,1]>bb[0])&(tb[:,0]<bb[1])&(tb[:,3]>bb[2])&(tb[:,2]<bb[3]))[0]
    a=uvp[:,0];b=uvp[:,1];cc=uvp[:,2]; v0=b-a; v1=cc-a; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-9,1e-9,den)
    e1=P[tr[:,1]]-P[tr[:,0]]; e2=P[tr[:,2]]-P[tr[:,0]]
    PU=(e1*v1[:,1:2]-e2*v0[:,1:2])/den[:,None]; PV=(e2*v0[:,0:1]-e1*v1[:,0:1])/den[:,None]
    for ti in cand:
        if rng.random()>DENS: continue
        q=tracks[ti]
        d=q[:,None,:]-a[None]; u=(d[...,0]*v1[None,:,1]-v1[None,:,0]*d[...,1])/den[None]; w=(v0[None,:,0]*d[...,1]-d[...,0]*v0[None,:,1])/den[None]
        ins=(u>=-1e-4)&(w>=-1e-4)&(u+w<=1+1e-4); hit=ins.any(1); tri=ins.argmax(1)
        idx=np.where(hit)[0]
        if len(idx)<MINPX: continue
        for r in np.split(idx,np.where(np.diff(idx)>1)[0]+1):
            if len(r)<MINPX: continue
            nn=max(3,int(round(len(r)/STEP))+1); sel=r[np.round(np.linspace(0,len(r)-1,nn)).astype(int)]
            tk=tri[sel]; bu=u[sel,tk]; bw=w[sel,tk]; bar=np.stack([1-bu-bw,bu,bw],1); vid=tr[tk]
            itp=lambda A:(A[vid]*bar[...,None]).sum(1)
            p=itp(P); n=nz(itp(N)); col=itp(COL); wd=itp(Wd); uv2=itp(UV2); tw_=TG[vid[:,0],3]
            dq=nz(np.gradient(q[sel],axis=0)); ac=np.stack([dq[:,1],-dq[:,0]],1); ac*=np.sign(ac[:,:1]+1e-9)
            side=PU[tk]*ac[:,:1]+PV[tk]*ac[:,1:2]; mmpx=np.linalg.norm(side,axis=1).mean()*1000
            if mmpx*HW*2>1.2: side=side*(1.2/(mmpx*HW*2))          # tope: cinta de 1.2 mm
            L3=np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
            if L3<0.0015: continue
            p0=p; tan0=nz(np.gradient(p,axis=0)); kL=min(1.0,L3/0.02); sn0=nz(side)      # pelos cortos (barba, cejas): menos altura
            for cp in range(1+int(rng.random()<CL)):
                s=np.linspace(0,1,nn)[:,None]
                base=rng.uniform(-0.0002,0.0020)*kL+0.0002; lift=rng.uniform(0,0.0028)*rng.random()*kL; wav=rng.uniform(0.0001,0.0005)*kL; ph=rng.uniform(0,6.28); fr=rng.uniform(1.5,4)
                off=(rng.choice([-1,1])*rng.uniform(0.00025,0.0006)*kL if cp else 0.0)
                p=p0+n*(base+lift*s**2)+sn0*(wav*np.sin(ph+fr*3.14*s)+off*(0.4+0.6*s))
                twist=rng.normal(0,0.55)+rng.normal(0,0.25)*s
                wt=WS*np.where(s<0.7,0.85+0.15*np.clip(s/0.25,0,1),1.0-0.8*(np.clip(s-0.7,0,1)/0.3)**1.5)     # raiz algo mas fina, punta afinada al 20 %
                sr=rot(side,tan0,twist)*wt; nr=nz(rot(n,tan0,twist)); srn=nz(sr)
                kk=rdp(p,TOL); m_=len(kk)
                L=(p-sr*HW)[kk]; R=(p+sr*HW)[kk]
                V+=[np.stack([L,R],1).reshape(-1,3)]; NN+=[np.stack([nz(nr-0.55*srn),nz(nr+0.55*srn)],1)[kk].reshape(-1,3)]
                TT+=[np.repeat(np.hstack([srn,tw_[:,None]])[kk],2,0)]
                uvc=q[sel]; uu=np.stack([uvc-ac*HW,uvc+ac*HW],1)[kk].reshape(-1,2); UU+=[np.stack([uu[:,0]/S+0.5,uu[:,1]/S],1)]
                U2+=[np.repeat(uv2[kk],2,0)]; CC+=[np.repeat(col[kk],2,0)]; WW+=[np.repeat(wd[kk],2,0)]
                i0=nv+2*np.arange(m_-1)[:,None]; f=np.concatenate([i0+[0,1,2],i0+[1,3,2]])
                if (np.cross(R[0]-L[0],L[1]-L[0])*nr[0]).sum()<0: f=f[:,[0,2,1]]
                FF+=[f]; SID+=[np.full(2*m_,ns)]; CID+=[c]; nv+=2*m_; ns+=1
V=np.concatenate(V);F=np.concatenate(FF)
print('densidad %.2f paso %g: %d hebras, %d vertices, %d triangulos'%(DENS,STEP,ns,len(V),len(F)))
np.savez('/tmp/mr/strands_v4.npz',V=V,N=np.concatenate(NN),T=np.concatenate(TT),UV=np.concatenate(UU),UV2=np.concatenate(U2),C=np.concatenate(CC),W=np.concatenate(WW),F=F,sid=np.concatenate(SID),cid=np.array(CID))
