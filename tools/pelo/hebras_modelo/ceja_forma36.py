# (22/12 v36d mg7osx, Agustin 23:20-23:23 local: "no me gusta la forma de la ceja", "le falta ser mas anchas", "compara con la textura original")
# MEDIDO: los pelos de la ceja del relleno estaban ~2 mm mas abajo que la ceja pintada en la textura original de Messi y sin su arco.
# QUE HACE: lleva la textura original a la vista de frente, saca de ahi donde hay pelo (oscuro contra la piel de al lado) y hacia donde va cada pelo
# pintado (tensor de estructura), y siembra los pelos de nuevo siguiendo ese contorno y ese peinado, apoyados en la piel. El resto del relleno no cambia.
# ceja_forma36.py fill_v36.npz textura_original.png fill_v36d.npz [mapa.png]     (con PESR, igual que nuca_tex36.py).
# Va DESPUES de cejas36.py (que afina las pestanas de abajo): fill_v25c -> cejas36.py -> fill_v36 -> ceja_forma36.py -> fill_v36d. Despues: FILL=fill_v36d.npz en todo, tambien al hacer la textura.
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import numpy as np, cv2, prev4
from scipy.spatial import cKDTree
ent,tex,sal=sys.argv[1:4]; NP=int(os.environ.get('CEJA_N','3500')); g=np.random.default_rng(36); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12); sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
sc=prev4.Scene([ent],tex); T=cv2.imread(tex,-1); n=T.shape[0]; F=sc.F[(sc.M==0)&(sc.K==0)]; c=sc.V[F].mean(1); F=F[(c[:,1]>1.685)&(c[:,1]<1.75)&(c[:,2]>.085)]
S=16; X0,Y1=-.075,1.735; w,h=int(150*S),int(45*S); im=np.zeros((h,w,3),np.float32); zb=np.full((h,w),-9.); TI=np.full((h,w),-1); BA=np.zeros((h,w,3),np.float32); px=lambda x,y:((x-X0)*1e3*S,(Y1-y)*1e3*S)
for it,f in enumerate(F):
    v=sc.V[f]; p=np.c_[px(v[:,0],v[:,1])]; x0,y0=np.maximum(np.floor(p.min(0)).astype(int),0); x1,y1=np.minimum(np.ceil(p.max(0)).astype(int)+1,(w,h))
    if x1<=x0 or y1<=y0: continue
    gx,gy=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5); A=np.array([p[1]-p[0],p[2]-p[0]]).T; d=np.linalg.det(A)
    if abs(d)<1e-9: continue
    b1=((gx-p[0,0])*A[1,1]-(gy-p[0,1])*A[0,1])/d; b2=((gy-p[0,1])*A[0,0]-(gx-p[0,0])*A[1,0])/d; b0=1-b1-b2; z=b0*v[0,2]+b1*v[1,2]+b2*v[2,2]; q=(b0>=-.01)&(b1>=-.01)&(b2>=-.01)&(z>zb[y0:y1,x0:x1]); uv=sc.UV[f]; U=((b0[...,None]*uv[0]+b1[...,None]*uv[1]+b2[...,None]*uv[2])*n).astype(np.float32)
    im[y0:y1,x0:x1][q]=cv2.remap(T[...,:3],U[...,0]-.5,U[...,1]-.5,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)[q]; zb[y0:y1,x0:x1][q]=z[q]; TI[y0:y1,x0:x1][q]=it; BA[y0:y1,x0:x1][q]=np.stack([b0,b1,b2],-1)[q]
G=lambda a,r:cv2.GaussianBlur(a,(0,0),r); L=im@np.array([.114,.587,.299],np.float32)
# contorno amplio a mano (mm de |x| y de altura), solo para dejar afuera el pliegue del parpado y la cuenca; el borde fino sale de la textura
pol=np.array([(140,232),(150,150),(230,88),(490,88),(560,165),(480,187),(400,183),(300,184),(236,204),(165,230)],np.float32)*S/8.0; mk=np.zeros((h,w),np.uint8); cv2.fillPoly(mk,[pol.astype(np.int32)],1); po2=pol.copy(); po2[:,0]=w-po2[:,0]; cv2.fillPoly(mk,[po2.astype(np.int32)],1)
va=(zb>-1).astype(np.float32); an=((cv2.dilate(mk,np.ones((41,41),np.uint8))==0)&(zb>-1)&(L>95)).astype(np.float32)          # piel sana alrededor
base=G(L*an,60)/np.maximum(G(an,60),1e-3); osc=np.clip(1-G(L,3)/np.maximum(base,1),0,1)*mk; ref=np.percentile(osc[mk>0],90); De=np.clip((osc/ref-0.22)/0.62,0,1); De=G((De*G(mk.astype(np.float32),5)).astype(np.float32),4)
vello=G(np.abs(G(L,1.2)-G(L,6)),0.7*S); vello=np.clip(vello/np.percentile(vello[De>0.5],60),0,1); De=(De*(0.15+0.85*np.clip((vello-0.35)/0.45,0,1))).astype(np.float32)      # solo donde se ven trazos de pelo: la sombra lisa de la cuenca no es ceja
print('oscuro contra la piel p90 %.2f; area de la ceja %.0f mm2 por lado'%(ref,(De>0.35).sum()/S/S/2))
# hacia donde va el pelo pintado: tensor de estructura de los trazos finos
hp=G(L,1.2)-G(L,6); gx=cv2.Sobel(hp,cv2.CV_32F,1,0); gy=cv2.Sobel(hp,cv2.CV_32F,0,1); we=(De+0.02).astype(np.float32); r_=1.1*S; Jxx,Jyy,Jxy=[G(q*we,r_) for q in (gx*gx,gy*gy,gx*gy)]; th=0.5*np.arctan2(2*Jxy,Jxx-Jyy)+np.pi/2
co=np.sqrt((Jxx-Jyy)**2+4*Jxy**2)/np.maximum(Jxx+Jyy,1e-6); xx=(np.arange(w)+.5)/S/1e3+X0; lado=np.sign(xx)[None]; dx,dy=np.cos(th),np.sin(th)                              # dy>0 = hacia abajo en la imagen
ax=np.abs(xx)[None]*1e3; adentro=1-sm((ax-14)/8); s_=np.where(dx*lado*(1-adentro)+(-dy)*adentro*1.2>=0,1,-1); dx,dy=dx*s_,dy*s_; gi=np.stack([lado*np.ones_like(dx)*(1-0.42*adentro),np.ones_like(dx)*(-0.10-0.9*adentro+0.45*sm((ax-36)/16))],-1); gi=nz(gi); k=(np.clip(co/0.5,0,1)*(1-0.75*adentro)*np.clip(De/0.3,0,1))[...,None]*0.8; fl=nz(np.stack([dx,dy],-1)*k+gi*(1-k)); fl=nz(np.stack([G(fl[...,i].astype(np.float32),0.5*S) for i in (0,1)],-1))
zs=np.where(zb>-1,zb,0).astype(np.float32); zs=G(zs*va,4)/np.maximum(G(va,4),1e-3); nx=-cv2.Sobel(zs,cv2.CV_32F,1,0)/8*S*1e3; ny=cv2.Sobel(zs,cv2.CV_32F,0,1)/8*S*1e3; NO=nz(np.stack([nx,ny,np.ones_like(nx)],-1))
# raices: donde la textura es oscura; el pelo nace un poco antes (cae hacia afuera), por eso la semilla se corre medio pelo hacia atras
fino=np.clip(np.clip(1-G(L,1.6)/np.maximum(base,1),0,1)/ref,0.15,1.4); P=(De**0.75)*fino**0.9*(0.45+0.55*sm((ax-9)/9))/NO[...,2]     # fino = trazo por trazo: los pelos caen sobre los pintados y queda piel donde la textura la muestra
P=P/P.sum(); i=g.choice(P.size,NP,p=P.ravel()); y,x=np.divmod(i,w); p=np.c_[x+g.random(NP),y+g.random(NP)]; at=lambda M,p:cv2.remap(M.astype(np.float32),p[:,0].astype(np.float32)[None]-.5,p[:,1].astype(np.float32)[None]-.5,cv2.INTER_LINEAR)[0]
a=np.abs(p[:,0]/S-75); La=np.where(a<18,5.6,6.6)*np.where(a>44,0.85,1.0)*np.clip(np.exp(g.normal(0,0.20,NP)),0.6,1.5); J=7; ds=La/(J-1); gir=g.normal(0,np.radians(9),NP); cu=g.normal(0,np.radians(5),NP)
def paso(p,sg,j):
    f=at(fl,p); t=gir+cu*(j-3)/3; f=np.c_[f[:,0]*np.cos(t)-f[:,1]*np.sin(t),f[:,0]*np.sin(t)+f[:,1]*np.cos(t)]; N_=at(NO,p); e=nz(np.c_[f[:,0],-f[:,1],-(f[:,0]*N_[:,0]-f[:,1]*N_[:,1])/N_[:,2]]); return p+sg*np.c_[e[:,0],-e[:,1]]*(ds*S)[:,None]
for j in range(3): p=paso(p,-1,3-j)                                     # medio pelo hacia atras
Q=[p]
for j in range(J-1): p=paso(p,1,j); Q.append(p)
Q=np.stack(Q,1); alto=np.array([-0.15,0.10,0.28,0.42,0.52,0.58,0.60])[None]*np.exp(g.normal(0,0.35,(NP,1)))+g.uniform(0,0.35,(NP,1))*np.linspace(0,1,J)[None]; C=np.zeros((NP,J,3)); Nn=np.zeros((NP,J,3))
for j in range(J): Nn[:,j]=nz(at(NO,Q[:,j])); C[:,j]=np.c_[Q[:,j,0]/S/1e3+X0,Y1-Q[:,j,1]/S/1e3,at(zs,Q[:,j])]+Nn[:,j]*alto[:,j,None]*1e-3
# al relleno: se cambia el bloque de cejas (tipo 2); color y anchos salen del pelo viejo mas cercano
D=dict(np.load(ent)); fs=D['sid']; st=np.flatnonzero(np.r_[True,np.diff(fs)!=0]); en=np.r_[st[1:],len(fs)]; kd=D['kind'][st]; q=np.flatnonzero(kd==2); assert (np.diff(q)==1).all() and (en[q]-st[q]==2*J).all(); a0,a1=st[q[0]],en[q[-1]]
V=D['V']; ce=(V[0::2]+V[1::2])/2; ro=ce[st[q]//2]; _,ii=cKDTree(ro).query(C[:,0]); ix=(st[q[ii]][:,None]+np.arange(2*J)[None]).ravel(); hw=np.linalg.norm(V[1::2]-V[0::2],axis=1)/2; qv=q[hw[st[q]//2]>5e-6]; hw=hw[st[qv[g.integers(0,len(qv),NP)]]//2+np.arange(J)[:,None]].T; t=nz(np.gradient(C,axis=1)); bi=nz(np.cross(t,Nn)); Nv={k_:v_[ix].copy() for k_,v_ in D.items() if len(v_)==len(fs)}
VV=np.zeros((NP,2*J,3)); VV[:,0::2]=C-bi*hw[...,None]; VV[:,1::2]=C+bi*hw[...,None]; Nv['V']=VV.reshape(-1,3); Nv['N'][:,:3]=np.repeat(Nn.reshape(-1,3),2,0); Nv['T'][:,:3]=np.repeat(t.reshape(-1,3),2,0); Nv['sid']=np.repeat(np.arange(NP)+int(fs.max())+1,2*J)
# movimiento de la cara: cada nodo lleva los pesos de la piel que tiene justo debajo. Con los del pelo viejo mas cercano, al fruncir se separaban hasta 2 mm de la piel
import cara_pose as CP
DF=CP.Deform(sc.V,[ent]); hb=[DF.BI[b['name']] for b in CP.HF.bones][:D['W'].shape[1]]; iy,ix_=[np.clip(Q[...,k_].astype(int),0,m_-1) for k_,m_ in ((1,h),(0,w))]; ti=TI[iy,ix_]; Wp=(DF.W[F[np.maximum(ti,0)]]*np.clip(BA[iy,ix_],0,1)[...,None]).sum(2); fuera=1-Wp[...,hb].sum(-1)/np.maximum(Wp.sum(-1),1e-6); print('peso de la piel en huesos que el pelo no tiene: p95 %.3f; nodos sin piel debajo %d'%(np.percentile(fuera,95),(ti<0).sum()))
Wn=Wp[...,hb]; ok=(ti>=0)&(Wn.sum(-1)>0.5); Wo=Nv['W'].reshape(NP,J,2,-1)[:,:,0]; Wn=np.where(ok[...,None],Wn/np.maximum(Wn.sum(-1,keepdims=True),1e-6),Wo); Nv['W']=np.repeat(Wn.reshape(NP*J,-1),2,0).astype(np.float64)
Fo=D['F']; fm=Fo.min(1); mo=Fo[(fm>=st[q[0]])&(fm<en[q[0]])]-st[q[0]]; Fn=(mo[None]+(np.arange(NP)*2*J)[:,None,None]).reshape(-1,3)+a0; de=NP*2*J-(a1-a0); en_=(fm>=a0)&(fm<a1); i0=np.flatnonzero(en_)[0]; Fr=Fo[~en_]; Fr=np.where(Fr>=a1,Fr+de,Fr)
O={k_:(np.concatenate([v_[:a0],Nv[k_].astype(v_.dtype),v_[a1:]]) if len(v_)==len(fs) else v_) for k_,v_ in D.items()}; O['F']=np.concatenate([Fr[:i0],Fn,Fr[i0:]]).astype(Fo.dtype); O['ceja36']=np.array([1]); np.savez_compressed(sal,**O)
print('pelos de ceja: %d -> %d; largo p10/50/90 %s mm'%(len(q),NP,np.percentile(La,[10,50,90]).round(1)))
for u,v_ in ((10,16),(16,22),(22,28),(28,34),(34,40),(40,46),(46,52),(52,58)):
    m=(np.abs(C[:,3,0])*1e3>=u)&(np.abs(C[:,3,0])*1e3<v_); mo_=(np.abs(ce[st[q]//2+3,0])*1e3>=u)&(np.abs(ce[st[q]//2+3,0])*1e3<v_); yo=ce[st[q]//2+3,1][mo_]
    if m.sum()>5 and mo_.sum()>5: print('  a %d-%d mm del centro: ancho %.1f -> %.1f mm, altura media %+.1f mm'%(u,v_,np.ptp(np.percentile(yo,[4,96]))*1e3,np.ptp(np.percentile(C[m,3,1],[4,96]))*1e3,(np.median(C[m,3,1])-np.median(yo))*1e3))
if len(sys.argv)>4:
    A=im.clip(0,255).astype(np.uint8); B=(A.copy()*0+np.array([140,165,200])).astype(np.uint8); M=A.copy(); M[De<=0.02]=M[De<=0.02]//2
    for s in Q[:]: cv2.polylines(B,[s.astype(np.int32)],False,(35,45,60),1,cv2.LINE_AA)
    cv2.imwrite(sys.argv[4],np.vstack([A,M,B])[::2,::2])
