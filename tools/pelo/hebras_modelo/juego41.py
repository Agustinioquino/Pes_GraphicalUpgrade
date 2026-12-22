# (22/12 q6o44g, Agustin 04:58 local: "ok ahora tratemos pasar todo al juego") MODELO DEL JUEGO CON LOS MISMOS PELOS DE LA VISTA PREVIA APROBADA.
# Entrada: hebras41.npz (exportar_hebras.py). Salida: pelo_juego.npz (malla lista para build3.py: cabeza + barba + nuca + pelusa) y cejas_juego.npz.
#   juego41.py hebras41.npz pelo_original_alp.ftex pelo_original_bsm.ftex carpeta_salida
# Hasta v25 el modelo llevaba 36760 cintas de 0.34 mm, todas iguales; la vista previa dibuja 3 pelos por cinta, finos y gruesos, con su tono, su
# brillo y su inclinacion. Aca van esos pelos:
#  - el que aporta menos de CORTE (20 %) del ancho de su cinta se saca y su ancho pasa a los hermanos (86 mil pelos: mismo pelo tapado, menos peso);
#  - los nodos que no cambian la curva (menos de TOL) se sacan; los vertices rinden el triple que antes;
#  - ANCHO de cada pelo: la vista lo tiene en micras; en el juego viaja en cuanto se inclina la normal hacia el costado: |N . T| = 0.10 + 0.35 x
#    (medio ancho / 180 micras). El signo sigue siendo el lado (pes_hairpx.hlsli). Modelos de antes: 0.48 = 0.17 mm fijos;
#  - TONO de cada pelo (absorcion de la melanina): en el color, UV2 = un punto fijo de hair_parts_bsm (la textura del juego, sin tocarla) con la
#    luminancia justa: absorcion = k (ln(2.2 lum) / 5.888)^2, k por clase (KSA; mismos numeros en pes_hair_bsdf.hlsli);
#  - NUMERO B 1..60 = lugar del reflejo del pelo (jit de la vista); de el sale tambien su brillo. 61..63 pelusa;
#  - G = clase y cuanto cielo le llega entre los demas pelos (media de 6 direcciones, exp(-0.35 n)): 0..79 cabeza, 80..111 nuca y patilla,
#    112..119 cejas, 120..126 pestanas, 140..255 barba;
#  - A = raiz a punta; R = 0 (sin el mod el VS del juego no las mueve);
#  - normal = hacia donde el pelo ve el cielo, perpendicular a la fibra; la inclinacion propia de cada pelo (incl) gira el marco entero;
#  - TANDAS para la distancia (Agustin 22/12 05:15 local: "no son muchos triangulos?"): 0 = 1/8 de los pelos, 1 = otro 1/8, 2 = 1/4, 3 = 1/2, 4 = pelusa.
#    Parejas en toda la cabeza (salteadas por cercania de la raiz). De cerca van todas; al alejarse la camara la DLL deja de dibujar tandas y
#    pes_hairpx.hlsli ensancha las que quedan. La tanda viaja en la U del alfa (2 texeles por tanda, dentro de un cuadro opaco; 5 = siempre).
#    Dentro de cada tanda, de adentro hacia afuera: la mezcla con transparencia queda bien armada.
import sys, os, numpy as np, numba
AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQUI,AQUI+'/../../ojos',AQUI+'/../../fox']
import pelo_hijos as PH, pelo_luz_mov as PL, ftexio, fmdl
from scipy.spatial import cKDTree
nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
CORTE=float(os.environ.get('CORTE','0.20')); TOL=float(os.environ.get('TOL','0.22'))*1e-3; TOLR=float(os.environ.get('TOLR','0.12'))*1e-3; TOLV=float(os.environ.get('TOLV','0.30'))*1e-3
KSA=dict(cabeza=1.9,nuca=1.9,barba=4.7,cejas=2.05,pestanas=1.7); LW=np.array([0.2126,0.7152,0.0722]); D0,D1,HMAX=0.10,0.35,180e-6
Z=dict(np.load(sys.argv[1])); OUT=sys.argv[4]; os.makedirs(OUT,exist_ok=True); g=np.random.default_rng(41)

@numba.njit(parallel=True,cache=True)
def quedan(P,n,tol,cosmin):
    """Douglas-Peucker en 4D (posicion + ancho): que nodos hacen falta para que la hebra no se corra mas de tol"""
    N=len(P); K=np.zeros((N,P.shape[1]),np.bool_)
    for i in numba.prange(N):
        m=n[i]; K[i,0]=True; K[i,m-1]=True; st=[(0,m-1)]
        while st:
            a,b=st.pop()
            if b-a<2: continue
            best=-1.0; bj=(a+b)//2; ab=P[i,b]-P[i,a]; L2=(ab*ab).sum()+1e-20
            for j in range(a+1,b):
                q=P[i,j]-P[i,a]; t=min(max((q*ab).sum()/L2,0.0),1.0); e=q-t*ab; d=np.sqrt((e*e).sum())
                if d>best: best=d; bj=j
            u=P[i,a+1,:3]-P[i,a,:3]; v=P[i,b,:3]-P[i,b-1,:3]; c=(u*v).sum()/np.sqrt((u*u).sum()*(v*v).sum()+1e-30)
            if best>tol or c<cosmin: K[i,bj]=True; st.append((a,bj)); st.append((bj,b))
    return K

F0=fmdl.Fmdl('/tmp/mr/orig/hair_high.fmdl')
def loc(Wg,gr):
    ids=F0.groups[gr]; W=Wg[:,ids].copy(); s=W.sum(1); head=ids.index([i for i,b in enumerate(F0.bones) if b['name']=='sk_head'][0]); W[s<0.05]=0; W[s<0.05,head]=1; return W/W.sum(1,keepdims=True)

G_=[]                                                                   # grupos: dict por pelo
# ---- cabeza
X,H,nn=Z['p_X'],Z['p_HW'].copy(),Z['p_nn'].astype(int); M=X.shape[1]; V=np.arange(M)[None]<nn[:,None]; m=np.where(V,H,0).max(1).reshape(-1,3); t=m.sum(1); q0=m.copy()
for _ in range(2):
    a=np.where(q0>0,q0,9.0); j=a.argmin(1); q=(a.min(1)<CORTE*t)&((q0>0).sum(1)>1); q0[q,j[q]]=0
f=np.where(q0.sum(1)>0,t/np.maximum(q0.sum(1),1e-12),0); ok=(q0>3e-6).ravel(); H*=np.repeat(f,3)[:,None]
G_.append(dict(nm='cabeza',X=X[ok],H=H[ok],nn=nn[ok],sL=(Z['p_SA']@LW)[ok],incl=Z['p_incl'][ok],jit=Z['p_jit'][ok],W=Z['p_Wh'][Z['p_P'][ok]],br=Z['p_br'][ok],g=0,tol=TOL,mov=np.flatnonzero(ok)))
print('cabeza: %d pelos de %d; ancho p5 / p50 / p95 %s micras'%(ok.sum(),len(ok),np.percentile(2e6*np.where(V,H,0).max(1)[ok],[5,50,95]).round(0)))
# ---- relleno
X,H,nn,k=Z['r_X'],Z['r_HW'],Z['r_nn'].astype(int),Z['r_k']; M=X.shape[1]; V=np.arange(M)[None]<nn[:,None]; vivo=np.where(V,H,0).max(1)>3e-6
hv=Z['r_h'][:,None]+2*np.minimum(np.arange(M)[None],nn[:,None]-1); Wr=Z['f_W'][hv]
pu=np.flatnonzero(k==9); fb=np.flatnonzero(Z['f_kind']<2); Wr[pu]=Z['f_W'][fb[cKDTree(Z['f_V'][fb]).query(X[pu,0])[1]]][:,None]      # puente patilla - barba: pesos del pelo mas cercano a su raiz nueva
for nm,sel,gr in (('barba',k==0,0),('nuca',(k==1)|(k==9),0),('cejas',k==2,1),('pestanas',k==3,2)):
    s=np.flatnonzero(sel&vivo); G_.append(dict(nm=nm,X=X[s],H=H[s],nn=nn[s],sL=(Z['r_SA']@LW)[s],incl=Z['r_incl'][s],jit=Z['r_jit'][s],W=Wr[s],br=Z['r_br'][s],g=gr,tol=TOLR))
X,H,nn,k=Z['v_X'],Z['v_HW'],Z['v_nn'].astype(int),Z['v_k']; M=X.shape[1]; hv=Z['v_h'][:,None]+2*np.minimum(np.arange(M)[None],nn[:,None]-1); Wv=Z['f_W'][hv]; al=H.max(1)>1e-7
for nm,sel,gr in (('pelusa',k==4,0),('pelusa',k==5,1)):
    s=np.flatnonzero(sel&al); G_.append(dict(nm=nm,X=X[s],H=H[s],nn=nn[s],sL=None,incl=Z['v_incl'][s],jit=Z['v_jit'][s],W=Wv[s],br=None,g=gr,tol=TOLV))
# ---- cielo que ve cada nodo (n de 6 direcciones) y hacia donde: todos los pelos juntos menos la pelusa
def pad(a,m): return a if a.shape[1]==m else np.concatenate([a,np.repeat(a[:,-1:],m-a.shape[1],1)],1)
Q=[d for d in G_ if d['nm']!='pelusa']; MM=max(d['X'].shape[1] for d in Q); XX=np.concatenate([pad(d['X'],MM) for d in Q]); HH=np.concatenate([pad(d['H'],MM) for d in Q]); NN=np.concatenate([d['nn'] for d in Q]); VV=np.arange(MM)[None]<NN[:,None]
def mapa(d): return PL.opacidad(XX,HH,VV,d)
C6=[(mapa(d),w) for d,w in PL.CIELO]
i=np.arange(26)+0.5; ph=np.arccos(1-2*i/26); th=np.pi*(1+5**0.5)*i; DD=np.stack([np.cos(th)*np.sin(ph),np.cos(ph),np.sin(th)*np.sin(ph)],1); DD=DD[DD[:,1]>-0.7]; MD=[PL.opacidad(XX,HH,VV,d,px=0.7e-3) for d in DD]
# ---- textura: puntos con la luminancia buscada, en zonas de 4x4 parejas; un solo punto opaco para el alfa
fA,alp=ftexio.load(sys.argv[2]); fB,bsm=ftexio.load(sys.argv[3]); h,w=bsm.shape[:2]
srgb=lambda c:np.where(c<=0.04045,c/12.92,((c+0.055)/1.055)**2.4); L=(srgb(bsm[...,:3]/255.0)@LW); b=L[:h//4*4,:w//4*4].reshape(h//4,4,w//4,4); me=b.mean((1,3)); sd=b.std((1,3))/np.maximum(me,1e-4)
yy,xx=np.nonzero((sd<0.06)&(me>0.004)); lum=me[yy,xx]; o=np.argsort(lum); yy,xx,lum=yy[o],xx[o],lum[o]
def punto(alb):
    j=np.clip(np.searchsorted(lum,alb)+g.integers(-3,4,len(alb)),0,len(lum)-1); return np.c_[(xx[j]*4+2)/w,(yy[j]*4+2)/h],lum[j]
def tandas(R):
    """tanda de cada pelo: en orden de cercania de las raices (curva Z de 1024 pasos) se reparten de a 8"""
    q=np.clip((R-R.min(0))/max(np.ptp(R,axis=0).max(),1e-6)*1023,0,1023).astype(np.int64); z=np.zeros(len(R),np.int64)
    for b_ in range(10):
        for k_ in range(3): z|=((q[:,k_]>>b_)&1)<<(3*b_+k_)
    o=np.argsort(z,kind='stable'); pos=np.empty(len(R),np.int64); pos[o]=np.arange(len(R)); c8=pos//8; pr=g.permuted(np.tile(np.arange(8),(c8.max()+1,1)),axis=1); return np.array([0,1,2,2,3,3,3,3])[pr[c8,pos%8]]
a=alp[...,3].astype(np.float32)/255; H_,W_=a.shape; bl=32; ab=a[:H_//bl*bl,:W_//bl*bl].reshape(H_//bl,bl,W_//bl,bl).min((1,3)); jy,jx=np.unravel_index(ab.argmax(),ab.shape); UVA=np.array([(jx+0.5)*bl/W_,(jy+0.5)*bl/H_]); print('punto del alfa: uv %.4f %.4f, alfa minimo en 32x32 texeles %.3f'%(*UVA,ab.max())); assert ab.max()>0.985
MOV=os.environ.get('MOV','')                                            # MOV = carpeta con juego.npz (medir/fisica_vivo/exportar.py): escribe OUT/messi_7511_pelo.mov para la DLL (hairsim.cpp)
def mover(cual,ih,fr):
    """(22/12) MOVIMIENTO EN VIVO: cada nodo dibujado = pelo + lugar a lo largo; cada pelo = mezcla de 3 hebras madre (pelo_hijos.py _mover)"""
    assert PH.JUNTA==0.4; J=np.load(MOV+'/juego.npz'); H,N=J['hebras'],J['nodos'].astype('<f4'); A,B,P_,w,ll=(Z[k_][cual] for k_ in ('p_A','p_B','p_P','p_w','p_ll'))
    q=np.rint(np.clip(w[:,1:],0,1)*255).astype(np.uint32); ch=np.c_[P_.astype(np.uint32)|A.astype(np.uint32)<<16,B.astype(np.uint32)|q[:,0]<<16|q[:,1]<<24].astype('<u4'); f=np.clip(fr*ll[ih],0,1)
    cn_=np.r_[np.uint32(0),ih.astype(np.uint32)|np.rint(f*32767).astype(np.uint32)<<17].astype('<u4'); cu=np.bincount(H['cid']).astype('<u4'); assert len(ch)<1<<17 and len(H)<1<<16 and len(cn_)<1<<20 and H.itemsize==112
    open(OUT+'/messi_7511_pelo.mov','wb').write(np.array([0x31534850,1,len(H),len(N),len(cu),len(ch),len(cn_),7511],'<u4').tobytes()+H.tobytes()+N.tobytes()+cu.tobytes()+ch.tobytes()+cn_.tobytes())
    # comprobacion: el pelo que es la madre misma tiene que caer sobre ella (la onda propia, la raiz repartida y las filas son fijas)
    s1=np.flatnonzero(w[:,0]==1); X=N[:,:3]; e=[]
    for k_ in (0.5,0.95): u=k_*ll[s1]*(H['n'][P_[s1]]-1); j_=np.minimum(u.astype(int),H['n'][P_[s1]]-2); a_=H['first'][P_[s1]]+j_; t_=(u-j_)[:,None]; m_=X[a_]*(1-t_)+X[a_+1]*t_; e.append(np.linalg.norm(m_-_en(cual[s1],k_),axis=1)*1000)
    print('movimiento: %d hebras madre, %d pelos, %d nodos; pelo contra su madre al 50 / 95 %% del largo: p50 %s mm, p95 %s mm'%(len(H),len(ch),len(cn_)-1,np.percentile(e,50,axis=1).round(2),np.percentile(e,95,axis=1).round(2)))
def _en(i,k_): n_=Z['p_nn'][i].astype(int)-1; u=k_*n_; j=np.minimum(u.astype(int),n_-1); t=(u-j)[:,None]; return Z['p_X'][i,j]*(1-t)+Z['p_X'][i,j+1]*t
CL=dict(cabeza=(0,79),nuca=(80,111),cejas=(112,119),pestanas=(120,126),barba=(140,255)); partes={0:[],1:[],2:[]}; inf=[]; nid=0
for d in G_:
    X,H,nn,W=d['X'],d['H'],d['nn'],d['W']; pel=d['nm']=='pelusa'; n=len(X); Y=PH.curvar(X.astype(np.float32)); hw=PH.medios(H.astype(np.float32)); Wc=PH.medios(W.astype(np.float32)); n2=2*nn-1; mx=np.where(np.arange(hw.shape[1])[None]<n2[:,None],hw,0).max(1)
    K=quedan(np.concatenate([Y,(hw/mx[:,None]*0.4e-3)[...,None]],-1).astype(np.float64),n2,d['tol'],0.5); K&=np.arange(K.shape[1])[None]<n2[:,None]; ih,ij=np.nonzero(K); cn=K.sum(1); st=np.r_[0,np.cumsum(cn)[:-1]]
    c=Y[ih,ij].astype(np.float64); r=np.arange(len(c)); pr=np.where(ih==np.r_[-1,ih[:-1]],r-1,r); sg=np.where(ih==np.r_[ih[1:],-1],r+1,r); T=nz(c[sg]-c[pr])                 # direccion del pelo en cada nodo
    T=nz(T+d['incl'][ih]); 
    if pel: q6=np.ones(len(c)); bent=nz(c-np.array([0,1.72,0.05]))
    else:
        q6=sum(w_*np.exp(-0.35*f_(c)) for f_,w_ in C6); out=nz(c-np.array([0,1.74,0.05])); bent=np.zeros_like(c)
        for d_,f_ in zip(DD,MD): bent+=np.where(out@d_>-0.2,np.exp(-1.0*f_(c)),0)[:,None]*d_
        bent=np.where(np.linalg.norm(bent,axis=1,keepdims=True)>1e-3,nz(bent),out); bent=nz(0.5*bent+0.5*out)
    nr=bent-T*(bent*T).sum(1,keepdims=True); ma=np.linalg.norm(nr,axis=1)<0.05
    if ma.any(): alt=np.cross(T[ma],[1.0,0.3,0.2]); nr[ma]=alt
    nr=nz(nr); s_=np.cross(T,nr)                                        # VS: largo = cruz(N, T) w -> costado = cruz(largo, N)
    h_=hw[ih,ij].astype(np.float64); dd=D0+D1*np.clip(h_/HMAX,0,1); tt=(dd/np.sqrt(1-dd*dd))[:,None]
    P=np.empty((2*len(c),3)); N=np.empty_like(P); P[0::2]=c-s_*h_[:,None]; P[1::2]=c+s_*h_[:,None]; N[0::2]=nz(nr-tt*s_); N[1::2]=nz(nr+tt*s_); TT=np.repeat(np.c_[s_,np.ones(len(c))],2,0)
    sid=np.repeat(ih,2); e=np.r_[0,np.linalg.norm(np.diff(c,axis=0),axis=1)]; e[st]=0; cs=np.cumsum(e); cs-=np.repeat(cs[st],cn); nod=np.zeros(len(P),np.int32)
    if 'mov' in d and MOV: nod=np.repeat(1+r,2).astype(np.int32); mover(d['mov'],ih,np.minimum(ij/2/(nn[ih]-1),1))
    tot=np.repeat(cs[st+cn-1],cn)
    C=np.zeros((len(P),4)); C[:,3]=np.repeat(np.rint(255*cs/np.maximum(tot,1e-9)),2)
    if pel: C[:,2]=np.repeat(61+np.minimum((d['jit']*3).astype(int),2),2*cn); C[:,1]=115; uv2,_=punto(np.full(n,0.05))
    else:
        C[:,2]=np.repeat(1+np.minimum((d['jit']*60).astype(int),59),2*cn); lo,hi=CL[d['nm']]; C[:,1]=np.repeat(np.rint(lo+(hi-lo)*np.clip(q6,0,1)),2); alb=np.exp(-5.88841475*np.sqrt(d['sL']/KSA[d['nm']]))/2.2; uv2,l2=punto(alb); s2=KSA[d['nm']]*(np.log(2.2*l2)/5.88841475)**2
        inf.append('%s: absorcion pedida / lograda p5 p50 p95 %s / %s'%(d['nm'],np.percentile(d['sL'],[5,50,95]).round(3),np.percentile(s2,[5,50,95]).round(3)))
    Fa=[]; a0=np.arange(len(c)-1); a0=a0[ih[1:]==ih[:-1]]*2; F=np.empty((2*len(a0),3),np.int64); F[0::2]=np.c_[a0,a0+2,a0+1]; F[1::2]=np.c_[a0+1,a0+2,a0+3]
    Wn=Wc[ih,ij]; Wn=np.repeat(Wn if d['nm']=='cabeza' else loc(Wn,d['g']),2,0)
    capa=np.bincount(ih,np.linalg.norm(c-np.array([0,1.72,0.03]),axis=1))/cn+(0 if pel else np.bincount(ih,q6)/cn*0.02)
    tnd=np.full(n,4) if pel and d['g']==0 else (tandas(X[:,0]) if d['g']==0 else np.full(n,5)); UVt=np.repeat(UVA[None],len(P),0); UVt[:,0]+=np.repeat(tnd-2,2*cn)*2/W_
    partes[d['g']].append(dict(V=P,N=N,T=TT,UV=UVt,UV2=np.repeat(uv2,2*cn,0),W=Wn,F=F,sid=sid+nid,C=C,hs=nid+np.arange(n),capa=capa,cn=cn,tn=tnd,pel=np.full(len(P),pel),nod=nod)); nid+=n
    print('%-8s %6d pelos, %.1f nodos por pelo, %d vertices, grupo %d, cielo p5 / p50 / p95 %s'%(d['nm'],n,cn.mean(),2*cn.sum(),d['g'],np.percentile(q6,[5,50,95]).round(2)))
print('\n'.join(inf)); tot=0
for gr,ps in partes.items():
    nb=len(F0.groups[gr]); A={k_:np.concatenate([p[k_] for p in ps]) for k_ in ('V','N','T','UV','UV2','W','sid','C','pel','nod')}; base=np.cumsum([0]+[len(p['V']) for p in ps]); F=np.concatenate([p['F']+b_ for p,b_ in zip(ps,base)])
    hs,capa,cn,tn=(np.concatenate([p[k_] for p in ps]) for k_ in ('hs','capa','cn','tn')); st=np.r_[0,np.cumsum(2*cn)[:-1]]; o=np.lexsort((capa,tn)); ln=2*cn[o]; ne=np.r_[0,np.cumsum(ln)[:-1]]
    ix=np.repeat(st[o]-ne,ln)+np.arange(ln.sum()); inv=np.empty(len(ix),np.int64); inv[ix]=np.arange(len(ix)); B={k_:v[ix] for k_,v in A.items()}; B['sid']=np.repeat(np.arange(len(o)),ln); B['tn']=np.repeat(tn[o],ln); F=inv[F]; B['F']=F[np.argsort(F.min(1),kind='stable')]
    assert B['W'].shape[1]==nb and (B['F'].max(1)-B['F'].min(1)<=3).all() and (B['sid'][B['F'][:,0]]==B['sid'][B['F'][:,2]]).all()
    np.savez(OUT+'/g%d.npz'%gr,**B); tot+=len(ix); print('grupo %d: %d vertices, %d triangulos; por tanda %s'%(gr,len(ix),len(F),np.bincount(B['tn'][F[:,0]],minlength=6)))
print('TOTAL %d vertices'%tot)
