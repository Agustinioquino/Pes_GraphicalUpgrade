"""El pelo como lo va a dibujar el juego, LEIDO DEL face.fpk que se instala, puesto en la misma escena que la vista previa (22/12 q6o44g).
No es captura del juego: repite sus cuentas (pes_hairpx: ancho por |N.T|, cinta de 1 pixel o mas, tandas de lejos; G-buffer opaco desde 0.66 de pixel;
pasada propia con mezcla en el orden de las mallas; luz del archivo real pes_hair41.hlsli; mapa de opacidad de 2.34 mm por texel) y promedia 8 cuadros
corridos una fraccion de pixel, como el antialiasing temporal.
  emular_juego.py carpeta_codigo_vista hair_high.fmdl hair_parts_bsm.ftex argumentos de clima39.py...     PARTE=1 (parte de los pelos, 0 = segun distancia)"""
import os,sys,struct,math,ctypes,numpy as np,numba
A=os.path.abspath(sys.argv[1]); FM=os.path.abspath(sys.argv[2]); BS=os.path.abspath(sys.argv[3]); AQ=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(AQ,'../../..'); sys.path[:0]=[A,AQ,R+'/tools/ojos']; sys.path+=[R+'/tools/fox',R+'/tools/crowd']; os.chdir(A)
def leer_modelo():
    import fmdl,subdividir_publico as sp,ftexio
    G=fmdl.Fmdl(FM); K={k:[] for k in 'VNTUXCF'}; b=0
    for mi in range(len(fmdl.meshes(G))):
        y=sp.read_mesh(G,mi); At={vf['usage']:sp.decode(vf,sp.get_attr(y,vf)) for vf in y['vfs']}
        if 3 not in At or not (np.rint(At[3][:,2])>0).all(): continue
        f=y['faces'].reshape(-1,3).astype(np.int64); f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])]; f=f[f[:,0]%2==0]
        for k,v in zip('VNTUXC',(At[0][:,:3],At[2][:,:3],At[14][:,:4],At[8][:,:2],At[9][:,:2],np.rint(At[3]))): K[k].append(np.asarray(v,np.float64))
        K['F'].append(f[:,:2]//2+b); b+=y['nvert']//2
    D={k:np.concatenate(v) for k,v in K.items()}; a,b_=D['V'][0::2],D['V'][1::2]; nz=lambda q:q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-12)
    N,T=nz(D['N']),nz(D['T'][:,:3]); d=np.abs((N*T).sum(1)); hw=np.maximum((d-0.10)/0.35,0.015)*180e-6; assert d.max()<0.465
    L=nz(np.cross(N,T))*D['T'][:,3:]; ti=nz(L[0::2]+L[1::2]); im=ftexio.load(BS)[1]; h,w=im.shape[:2]; c=im[(D['X'][0::2,1]*h).astype(int),(D['X'][0::2,0]*w).astype(int),:3]/255.0; alb=np.where(c<=0.04045,c/12.92,((c+0.055)/1.055)**2.4)
    print('modelo leido: %d nodos, %d tramos, ancho mediano %.0f micras'%(len(a),len(D['F']),2e6*np.median(hw[0::2])))
    return dict(P=(a+b_)/2,hw=((hw[0::2]+hw[1::2])/2).astype(np.float32),T=ti.astype(np.float32),alb=alb.astype(np.float32),C=D['C'][0::2],tn=np.rint(D['U'][0::2,0]*1024).astype(int)-246,F=D['F'],N=nz(N[0::2]+N[1::2]).astype(np.float32))
@numba.njit(fastmath=True)
def _tri(x,y,z,c,cov,W,zs,zg,ac,tr,op,k0,k1,k2):
    ax=x[k0]; ay=y[k0]; bx=x[k1]; by=y[k1]; cx=x[k2]; cy=y[k2]; ar=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
    if abs(ar)<1e-9: return
    x0=max(int(math.ceil(min(ax,bx,cx)-0.5)),0); x1=min(int(math.floor(max(ax,bx,cx)-0.5)),W-1); y0=max(int(math.ceil(min(ay,by,cy)-0.5)),0); y1=min(int(math.floor(max(ay,by,cy)-0.5)),W-1)
    for j in range(y0,y1+1):
        for i in range(x0,x1+1):
            px=i+0.5; py=j+0.5; w1=((px-ax)*(cy-ay)-(py-ay)*(cx-ax))/ar; w2=((bx-ax)*(py-ay)-(by-ay)*(px-ax))/ar; w0=1-w1-w2
            if w0<0 or w1<0 or w2<=0: continue
            Z=w0*z[k0]+w1*z[k1]+w2*z[k2]; q=w0*cov[k0]+w1*cov[k1]+w2*cov[k2]
            if Z<zs[j,i]-0.0015: continue
            if op:
                if q>=0.66 and Z>zg[j,i]: zg[j,i]=Z
            elif Z>=zg[j,i]-2e-5 and q>=0.004:
                if q>=0.66: q=1.0
                for m in range(3): ac[j,i,m]=ac[j,i,m]*(1-q)+q*(w0*c[k0,m]+w1*c[k1,m]+w2*c[k2,m])
                tr[j,i]*=1-q
@numba.njit(fastmath=True)
def pasada(F,X,Y,Z,C,Q,W,zs,zg,ac,tr,op):
    for i in range(len(F)):
        a=2*F[i,0]; b=2*F[i,1]; _tri(X,Y,Z,C,Q,W,zs,zg,ac,tr,op,a,b,a+1); _tri(X,Y,Z,C,Q,W,zs,zg,ac,tr,op,a+1,b,b+1)
_M={}
def JUEGO_(v,g):
    import probar_hair41 as PR; PL=g['PL']; p=PR.p
    if not _M: _M.update(leer_modelo()); _M['D']=PR.compilar(); _M['MAP']={}; _M['RB']=None
    M,D=_M,_M['D']; SS=g['SS']; PW=v['W']//SS; mm=0.6/(v['fpx']/SS)*1000; f=float(os.environ.get('PARTE','1')); f=min(1.0,max(0.125,0.45/mm)) if f==0 else f; t=M['tn']; pel=M['C'][:,2]>60.5
    w=np.select([t<=0,t==1,t==2,t==3],[1.0,np.clip(f*8-1,0,1),np.clip(f*4-1,0,1),np.clip(f*2-1,0,1)],1.0); hw=(M['hw']*np.where(t<=3,w/f,1.0)).astype(np.float32); vivo=(w>0.001)&~(pel&(mm>0.75)); F=M['F'][vivo[M['F'][:,0]]]
    P=M['P']; n=len(P); L=np.asarray(v['L'],np.float64)
    # --- mapa de opacidad (2.4 m / 1024 texeles) con los mismos pelos
    import probar_sombra_pelo as SP; px=2.34e-3; W=180; q_=(P-PL.C0)@PL.ejes(L).T; z0=np.full((W,W),-1e9); Fp=F[~pel[F[:,0]]]; O=SP.capas(q_,hw,Fp,px,W,SP.B4,z0); cv=SP.leer(q_,O,z0,px,W,SP.B4,1e-3,True)
    vis=g['sombra_cabeza'](v,P,np.random.default_rng(5).uniform(0,2*np.pi,n)).astype(np.float32); g['preparar_luz'](v['L'])
    if M['RB'] is None: M['RB']=PL.Rebote(P,M['N'],v['L'],g['scL'],None,NM=5000)
    Ea=2.5*np.asarray(M['RB'](g['scL'],P,v['L']),np.float32); sunc=np.asarray(PL.color_sol(v['L']),np.float32)
    al=np.ascontiguousarray(M['alb'],np.float32); G01=np.ascontiguousarray(M['C'][:,1]/255,np.float32); cls=np.zeros(n,np.int32); q=np.zeros(n,np.float32); sa=np.zeros((n,3),np.float32); D.sig(n,p(al),p(G01),p(cls),p(q),p(sa)); sa[pel]=(0.05,0.08,0.13); sa=np.ascontiguousarray(sa)
    nH=M['C'][:,2].astype(np.float32); br=np.zeros(n,np.float32); D.bri(n,p(nH),p(cls),p(br)); far=min(max((mm-0.5)/2,0),1); br=np.where(pel,1,br*(1-0.5*far)+0.5*far).astype(np.float32); jt=np.where(pel,0.17+0.33*(nH-61),np.clip((nH-0.5)/60,0,1)); jt=(jt*(1-0.7*far)+0.5*0.7*far).astype(np.float32); ro=(np.where(cls==2,0.46,0.42)+0.16*far).astype(np.float32)
    V=(v['cam']-P); V=np.ascontiguousarray(V/np.linalg.norm(V,axis=1,keepdims=True),np.float32); LL=np.ascontiguousarray(np.repeat(L[None],n,0),np.float32); T=np.ascontiguousarray(M['T'],np.float32); so=np.zeros((n,3),np.float32); D.sol(n,p(T),p(V),p(LL),p(sa),p(jt),p(ro),p(br),p(vis),p(cv),p(so))
    ci=np.zeros((n,3),np.float32); D.cielo(n,p(sa),p(cls),p(q),p(ci)); ci[pel]=(np.exp(-5.88841475*np.sqrt(sa[pel]))+0.139)*0.256; Y=(Ea@np.float32([0.2126,0.7152,0.0722]))[:,None]; k=np.where(pel,0.0,np.where(cls==0,0.95,0.90))[:,None]; col=(so*sunc+(Ea*(1-k)+Y*k)*ci).astype(np.float32)
    if pel.any(): pv=np.asarray(g['prev4'].pel_vis(V[pel],L,vis[pel],mm),np.float32); 
    # --- pantalla
    S,Z,kk=g['proj'](P,v['R'],v['C'],v['fpx']/SS,PW); S1,_,_=g['proj'](P+M['T']*2e-4,v['R'],v['C'],v['fpx']/SS,PW); e=S1-S; le=np.linalg.norm(e,axis=1); perp=np.stack([-e[:,1],e[:,0]],1)/np.maximum(le,1e-9)[:,None]
    tr_=hw*kk; want=np.maximum(tr_,0.5); cov=np.clip(tr_/want,0,1); 
    if pel.any(): cov[pel]*=pv
    cov=np.repeat(cov,2).astype(np.float32); C2=np.repeat(col,2,0); Z2=np.repeat(Z,2).astype(np.float64); zs=np.asarray(v['zb'],np.float32).reshape(PW,SS,PW,SS).max((1,3)); AC=np.zeros((PW,PW,3)); AT=np.zeros((PW,PW)); J=[((i+0.5)/8-0.5,((i*3)%8+0.5)/8-0.5) for i in range(8)]
    for jx,jy in J:
        X=np.empty(2*n); Yp=np.empty(2*n); X[0::2]=S[:,0]-perp[:,0]*want+jx; X[1::2]=S[:,0]+perp[:,0]*want+jx; Yp[0::2]=S[:,1]-perp[:,1]*want+jy; Yp[1::2]=S[:,1]+perp[:,1]*want+jy
        zg=np.full((PW,PW),-1e9); ac=np.zeros((PW,PW,3)); tr=np.ones((PW,PW)); Fg=F[~pel[F[:,0]]]; pasada(Fg,X,Yp,Z2,C2,cov,PW,zs,zg,ac,tr,True); pasada(F,X,Yp,Z2,C2,cov,PW,zs,zg,ac,tr,False); AC+=ac/8; AT+=tr/8
    print('emulado %s: %.2f mm por pixel, parte de los pelos %.3f, %d tramos, pelos cruzados al sol p50 %.2f'%(v['nm'],mm,f,len(F),np.median(cv)),flush=True)
    up=lambda a:np.repeat(np.repeat(a,SS,0),SS,1).astype(np.float32); return up(AC),up(1-AT),up(AT)
def main():
    s=open(A+'/clima39.py').read(); a='exec(compile(s,'; assert s.count(a)==1
    s=s.replace(a,"assert s.count('views=[]\\n')==1; s=s.replace('views=[]\\n','pelo_en=lambda v: JUEGO_(v,globals())\\nviews=[]\\n')\n"+a).replace("'ROTULO_':ROTULO_","'ROTULO_':ROTULO_,'JUEGO_':JUEGO_")
    sys.argv=['clima39.py']+sys.argv[4:]; exec(compile(s,A+'/clima39.py','exec'),{'__name__':'c','__file__':A+'/clima39.py','JUEGO_':JUEGO_})
if __name__=='__main__': main()
