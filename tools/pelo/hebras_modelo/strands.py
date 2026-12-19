# Hebras reales para el pelo de Messi (7511): cada hebra pintada en la textura de cada tarjeta pasa a ser una cinta 3D propia.
# strands.py [densidad 0..1]  -> /tmp/mh/strands.npz
import sys, numpy as np
D=np.load('/tmp/mh/m1.npz'); T=D['T']; tl=D['tl']; P=D['a0']; N=D['a2'][:,:3]; TG=D['a14']; COL=D['a3']; WT=D['a1']; IX=D['a7'].astype(int); UV=D['a8']
tracks=np.load('/tmp/mh/tracks.npy',allow_pickle=True)
DENS=float(sys.argv[1]) if len(sys.argv)>1 else 1.0
rng=np.random.default_rng(7511); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
S=1024.0; HW=2.3; STEP=30.0; MINPX=22
# pesos densos sobre los 3 huesos del grupo
Wd=np.zeros((len(P),4)); 
for k in range(4): np.add.at(Wd,(np.arange(len(P)),IX[:,k]),WT[:,k])
Wd/=Wd.sum(1,keepdims=True)
tb=np.array([[t[:,0].min(),t[:,0].max(),t[:,1].min(),t[:,1].max()] for t in tracks])
def rot(v,ax,ang):
    c,s=np.cos(ang),np.sin(ang); return v*c+np.cross(ax,v)*s+ax*(ax*v).sum(-1,keepdims=True)*(1-c)
V=[];NN=[];TT=[];UU=[];CC=[];WW=[];FF=[];SID=[]; nv=0; ns=0; stat=[]
# convencion de la tangente original: T ~ +dP/du o -dP/du
for c in range(tl.max()+1):
    tr=T[tl==c]; uvp=UV[tr]*S                      # nt x 3 x 2 en pixeles
    bb=[uvp[...,0].min(),uvp[...,0].max(),uvp[...,1].min(),uvp[...,1].max()]
    cand=np.where((tb[:,1]>bb[0])&(tb[:,0]<bb[1])&(tb[:,3]>bb[2])&(tb[:,2]<bb[3]))[0]
    a=uvp[:,0];b=uvp[:,1];cc=uvp[:,2]; v0=b-a; v1=cc-a; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-9,1e-9,den)
    # jacobiano por triangulo (m por pixel) y w de la tangente
    e1=P[tr[:,1]]-P[tr[:,0]]; e2=P[tr[:,2]]-P[tr[:,0]]
    PU=(e1*v1[:,1:2]-e2*v0[:,1:2])/den[:,None]; PV=(e2*v0[:,0:1]-e1*v1[:,0:1])/den[:,None]
    gn=nz(np.cross(e1,e2)); flip=np.sign((gn*N[tr[:,0]]).sum(1))      # caras miran como la normal?
    for ti in cand:
        if rng.random()>DENS: continue
        q=tracks[ti]; 
        d=q[:,None,:]-a[None]; u=(d[...,0]*v1[None,:,1]-v1[None,:,0]*d[...,1])/den[None]; w=(v0[None,:,0]*d[...,1]-d[...,0]*v0[None,:,1])/den[None]
        ins=(u>=-1e-4)&(w>=-1e-4)&(u+w<=1+1e-4); hit=ins.any(1); tri=ins.argmax(1)
        # tramos seguidos dentro de la tarjeta
        idx=np.where(hit)[0]
        if len(idx)<MINPX: continue
        brk=np.where(np.diff(idx)>1)[0]; runs=np.split(idx,brk+1)
        for r in runs:
            if len(r)<MINPX: continue
            nn=max(3,int(round(len(r)/STEP))+1); sel=r[np.round(np.linspace(0,len(r)-1,nn)).astype(int)]
            tk=tri[sel]; bu=u[sel,tk]; bw=w[sel,tk]; bar=np.stack([1-bu-bw,bu,bw],1); vid=tr[tk]
            p=(P[vid]*bar[...,None]).sum(1); n=nz((N[vid]*bar[...,None]).sum(1)); col=(COL[vid]*bar[...,None]).sum(1); wd=(Wd[vid]*bar[...,None]).sum(1)
            tw_=TG[vid[:,0],3]
            # direccion de la hebra en la textura -> a traves
            dq=np.gradient(q[sel],axis=0); dq=nz(dq); ac=np.stack([dq[:,1],-dq[:,0]],1); ac*=np.sign(ac[:,:1]+1e-9)        # a traves, hacia +u
            side=PU[tk]*ac[:,:1]+PV[tk]*ac[:,1:2]                     # m por pixel a traves
            tan=nz(np.gradient(p,axis=0))
            # variacion propia de la hebra
            s=np.linspace(0,1,nn)[:,None]
            vdir=np.sign(q[sel][-1,1]-q[sel][0,1])                     # el calco va de raiz (v chico) a punta
            base=rng.uniform(-0.0003,0.0022); lift=rng.uniform(0,0.0028)*rng.random(); wav=rng.uniform(0.0001,0.0005); ph=rng.uniform(0,6.28); fr=rng.uniform(1.5,4)
            sn=nz(side)
            p=p+n*(base+lift*s**2)+sn*wav*np.sin(ph+fr*3.14*s)
            twist=rng.normal(0,0.55)+rng.normal(0,0.25)*s
            sr=rot(side,tan,twist); nr=nz(rot(n,tan,twist)); srn=nz(sr)
            L=p-sr*HW; R=p+sr*HW
            # la punta se afina un poco (el alfa de la textura ya la corta)
            V+= [np.stack([L,R],1).reshape(-1,3)]
            NN+=[np.stack([nz(nr-0.55*srn),nz(nr+0.55*srn)],1).reshape(-1,3)]
            TT+=[np.repeat(np.hstack([srn,tw_[:,None]]),2,0)]
            uvc=q[sel]; UU+=[np.stack([uvc-ac*HW,uvc+ac*HW],1).reshape(-1,2)/S]
            CC+=[np.repeat(col,2,0)]; WW+=[np.repeat(wd,2,0)]
            i0=nv+2*np.arange(nn-1)[:,None]; f=np.concatenate([i0+[0,1,2],i0+[1,3,2]])
            g=np.cross(R[0]-L[0],L[1]-L[0]); 
            if (g*nr[0]).sum()<0: f=f[:,[0,2,1]]
            FF+=[f]; SID+=[np.full(2*nn,ns)]; nv+=2*nn; ns+=1
V=np.concatenate(V);F=np.concatenate(FF)
print('densidad %.2f: %d hebras, %d vertices, %d triangulos'%(DENS,ns,len(V),len(F)))
np.savez('/tmp/mh/strands.npz',V=V,N=np.concatenate(NN),T=np.concatenate(TT),UV=np.concatenate(UU),C=np.concatenate(CC),W=np.concatenate(WW),F=F,sid=np.concatenate(SID))
