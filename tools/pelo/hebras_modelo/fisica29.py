# (21/12 q6o44g) FISICA v29 del pelo de Messi (vista previa, no es el juego). Agustin 06:29 local: "ahora el pelo parece muy estatico pero
# sigue moviendose un monton, el pelo real no se mueve con tanta velocidad, creo que estas entendiendo mal el movimiento".
# MEDIDO en v28 (fisica26 PLAST): puntas largas con 37 % del movimiento entre 8 y 15 Hz y 18 % entre 4 y 8 Hz (vibracion), velocidad
# p99 586 mm/s y max 1.9 m/s respecto de la cabeza. Causa: la forma corregida por posiciones casi rigida (KS ~0.85 x 3 vueltas x 120 pasos
# por segundo), el cambio brusco de rigidez al pasar el angulo del peinado, el empujon de la piel y el aire frenando contra el mundo.
# COMO SE MUEVE EL PELO CORTO REAL: una hebra sola de 4 cm vibra a ~10 Hz, pero en el peinado la friccion entre pelos la frena tanto que
# NO oscila (sobre-amortiguada): la masa de pelo sigue a la cabeza con un poquito de retraso, se hunde unos mm con cada pisada (al ritmo
# de los pasos, ~3 Hz) y vuelve sin rebotar. Todo el mechon junto, despacio, sin temblor.
# MODELO v29: se simula en la cabeza. Cada nodo es un resorte amortiguado hacia su lugar del peinado (u = desplazamiento):
#   u'' = -w^2 (u - Uo) - 2 z w u' - a_cabeza(nodo) + (g(t) - g(0)) x GK + aire
#   w = 2 pi f; f: raiz 30 Hz -> punta FT x (40 mm / largo) (los cortos casi rigidos); z = ZETA (>= 1: no rebota); integrado implicito.
#   a_cabeza = aceleracion del punto de reposo por el movimiento de la cabeza (gani). Aire = arrastre relativo (viento - cabeza - u').
#   Largo fijo de cada tramo (sin meter velocidad), choque con la piel (saca la velocidad hacia adentro), memoria del despeinado (Uo).
# fisica29.py salida_dir [segundos]
import sys, os, numpy as np, cv2, subprocess, time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,'/tmp/mr/scr'); sys.path.insert(0,HERE); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox')
import fmdl
from scipy.spatial import cKDTree
from PIL import Image
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True); DUR=float(sys.argv[2]) if len(sys.argv)>2 else 4.2
STR=os.environ.get('STR','/tmp/mr/strands_v15.npz'); FILL=os.environ.get('FILL','/tmp/mr/fill_v15.npz')
FPS=30; SUB=4; DT=1.0/(FPS*SUB); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
# ---- hebras de la cabeza -> nodos [S, M, 3] (centro de cada par izquierda / derecha)
S=dict(np.load(STR)); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]
nn=(en-st)//2; Ns=len(st); M=int(nn.max()); X0=np.zeros((Ns,M,3)); msk=np.zeros((Ns,M),bool)
cen=(V[0::2]+V[1::2])/2; half=(V[1::2]-V[0::2])/2; nodeS=np.repeat(np.arange(Ns),nn); nodeJ=np.arange(len(cen))-np.repeat(st//2,nn)
X0[nodeS,nodeJ]=cen; msk[nodeS,nodeJ]=True
for j in range(1,M):                                                   # relleno: los nodos que no existen repiten el ultimo
    X0[~msk[:,j],j]=X0[~msk[:,j],j-1]
L0=np.linalg.norm(np.diff(X0,axis=1),axis=-1)                         # largo de cada tramo (0 en el relleno)
Lt=L0.sum(1); print('hebras %d, nodos max %d, largo p50 / p90 / max %.1f / %.1f / %.1f mm'%(Ns,M,*np.percentile(Lt,[50,90])*1000,Lt.max()*1000))
# rigidez: raiz dura, punta mas suelta; los pelos largos (arriba, 3-5 cm) mas sueltos que los cortos de los costados
s_=np.cumsum(np.c_[np.zeros(Ns),L0],1)/np.maximum(Lt,1e-6)[:,None]
lenF=np.clip((Lt-0.010)/0.035,0,1)[:,None]
KS=float(os.environ.get('KS','1.0'))*(0.85-0.55*s_**0.7*(0.35+0.65*lenF)); KS=np.clip(KS,0.12,0.9)
# color de cada nodo (uv2 -> textura del pelo) y oclusion horneada aproximada (cuanto pelo hay por fuera)
HT=np.asarray(Image.open('/tmp/mr/orig/hair_parts_bsm.png').convert('RGB')).astype(np.float32)/255
u2=S['UV2'][0::2]; col=HT[np.clip((u2[:,1]*HT.shape[0]).astype(int),0,HT.shape[0]-1),np.clip((u2[:,0]*HT.shape[1]).astype(int),0,HT.shape[1]-1)]
colN=np.zeros((Ns,M,3),np.float32); colN[nodeS,nodeJ]=np.clip((col**2.2)*2.2,0,1)
KT=cKDTree(cen); outv=nz(cen-np.array([0,1.74,0.05])); tau=np.zeros(len(cen))
for t_ in (0.002,0.005,0.009): tau+=KT.query_ball_point(cen+outv*t_,0.0018,return_length=True,workers=-1)
aoN=np.ones((Ns,M),np.float32); aoN[nodeS,nodeJ]=np.exp(-tau/max(np.percentile(tau,60)/0.3,1.0))
# ---- piel para el choque (cabeza en reposo)
FF=fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl'); fm=fmdl.meshes(FF); SP=np.concatenate([fm[i]['pos'] for i in (1,2,3)]).astype(np.float64); SN=nz(np.concatenate([fm[i]['nrm'][:,:3] for i in (1,2,3)]).astype(np.float64)); SKT=cKDTree(SP)
_,k0=SKT.query(X0.reshape(-1,3),workers=-1); H0=((X0.reshape(-1,3)-SP[k0])*SN[k0]).sum(1).reshape(Ns,M)
D0=np.linalg.norm(X0.reshape(-1,3)-SP[k0],axis=1).reshape(Ns,M)
HMIN=np.where(D0<0.012,np.minimum(H0,0.0006),-1.0)[:,1:].reshape(-1)   # choque: no entrar mas que en reposo (la piel de la cara no cubre el cuero cabelludo)
print('nodos cerca de la piel %.0f %%, por debajo de la piel en reposo %.0f %%'%(100*(D0<0.012).mean(),100*((H0<0)&(D0<0.012)).mean()))
PIV=np.array([0,1.62,0.0])                                             # la cabeza gira alrededor del cuello
GANI=os.environ.get('HEAD_GANI',''); WTEST=os.environ.get('WIND_TEST','0')=='1'; G0=float(os.environ.get('GANI_T0','0'))
if GANI:
    sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools'); import gani_cuerpo as GB
    _b=GB.Base(open(GANI,'rb').read()); _HP=[]; _HQ=[]
    for _f in range(_b.n+1):
        _o=GB.fk(_b.rot[_f],_b.root[_f],_b.hips[_f]); _HP.append(_o['head'][0]); _HQ.append(_o['head'][1])
    _HP=np.array(_HP); _HQ=np.array(_HQ)
    # (v29) el gani tiene claves a 30 cuadros con interpolacion lineal: la aceleracion sale a saltos (p95 27 m/s2, 3 g). La cabeza real al
    # correr acelera ~1-2 g y sin saltos: se suaviza posicion y giro (GSM cuadros, gaussiana) antes de sacar la aceleracion.
    from scipy.ndimage import gaussian_filter1d as _gf
    _gs=float(os.environ.get('GSM','1.5'))
    if _gs>0:
        for _i in range(1,len(_HQ)):
            if np.dot(_HQ[_i],_HQ[_i-1])<0: _HQ[_i]=-_HQ[_i]
        _HP=_gf(_HP,_gs,axis=0,mode='nearest'); _HQ=_gf(_HQ,_gs,axis=0,mode='nearest'); _HQ/=np.linalg.norm(_HQ,axis=1,keepdims=True)
    def _qmat(q):
        x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    _f0=int(G0*30); _R0=_qmat(_HQ[_f0]); _P0=_HP[_f0]
    print('gani', os.path.basename(GANI), 'cuadros', _b.n)
def head_gani(t):
    ft=np.clip(G0*30+t*30,0,len(_HP)-1.001); i=int(ft); a=ft-i
    q=GB.qslerp(tuple(_HQ[i]),tuple(_HQ[i+1]),a); P=_HP[i]*(1-a)+_HP[i+1]*a
    return _qmat(q)@_R0.T, P-_P0
# ---- movimiento de la cabeza (mundo): posicion y giro en el tiempo
def sm(a,b,t): x=np.clip((t-a)/(b-a),0,1); return x*x*(3-2*x)
def head(t):
    run=1-sm(1.55,1.95,t); fwd=5.0*(t if t<1.55 else 1.55+ (t-1.55)-0.5*(t-1.55)**2/0.4*1.0 if t<1.95 else 1.55+0.2)   # avanza; frena en 0.4 s
    if t>=1.55: tt=min(t,1.95)-1.55; fwd=5.0*1.55+5.0*tt-0.5*(5.0/0.4)*tt*tt
    bob=0.028*np.sin(2*np.pi*2.9*t)*run; sway=0.012*np.sin(2*np.pi*1.45*t)*run
    pitch=np.radians(-7*run+3*np.sin(2*np.pi*2.9*t+0.6)*run+6*sm(1.55,1.75,t)*(1-sm(1.75,2.1,t)))   # al frenar la cabeza cabecea
    yaw=np.radians(55*sm(2.05,2.33,t)*(1-sm(2.9,3.25,t))+3*np.sin(2*np.pi*1.45*t)*run)
    roll=np.radians(2.5*np.sin(2*np.pi*1.45*t+1.0)*run)
    cy,sy=np.cos(yaw),np.sin(yaw); cp,sp=np.cos(pitch),np.sin(pitch); cr,sr=np.cos(roll),np.sin(roll)
    Ry=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]); Rx=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]]); Rz=np.array([[cr,-sr,0],[sr,cr,0],[0,0,1]])
    R=Ry@Rx@Rz; p=np.array([sway,bob,fwd])
    return R,p
def wind_old(t,Xw):
    g=sm(3.2,3.5,t)*(1-sm(4.0,4.2,t)); g*=0.7+0.3*np.sin(2*np.pi*1.7*t+Xw[...,1]*40)                # rafaga de costado
    # (21/12, Agustin: "movimiento de fisicas del pelo con viento y con el movimiento de la cabeza") BRISA=m/s: viento suave de costado
    # todo el tiempo (con vaivenes lentos distintos en cada lugar de la cabeza), ademas de la rafaga
    b=float(os.environ.get('BRISA','0'))*(0.75+0.25*np.sin(2*np.pi*0.6*t+Xw[...,2]*60)+0.15*np.sin(2*np.pi*2.3*t+Xw[...,0]*90))
    return np.array([6.0,0.5,0.0])*g[...,None]+np.array([1.0,0.08,-0.25])*b[...,None]
CID=S['cid'] if 'cid' in S else np.arange(Ns)
_rg=np.random.default_rng(3); _ph=_rg.uniform(0,2*np.pi,(CID.max()+1,3)); PHC=_ph[CID]          # fase propia de cada mechon
def wind_dir(t):
    if WTEST: a=np.radians(-90+360*t/max(DUR,1e-3))                  # da la vuelta: frente (camara) -> su izquierda -> atras -> su derecha
    else: a=np.radians(-60+25*np.sin(2*np.pi*t/7.0))
    return np.array([np.sin(a),0.06,np.cos(a)])
def wind(t,Xw):
    base=float(os.environ.get('BRISA','2.0')); gust=float(os.environ.get('RAFAGA','4.0'))
    d=wind_dir(t); x=(Xw@d)                                            # la rafaga entra por un lado y sale por el otro (8 m/s de frente de onda)
    g=0.5+0.5*np.sin(2*np.pi*0.23*t-x*0.8)*np.sin(2*np.pi*0.11*t+1.3)
    g=np.clip(g,0,1)**2
    tf=float(os.environ.get('TURBF','1.0')); turb=0.25*np.sin(2*np.pi*1.9*tf*t+PHC[:,None,0])+0.15*np.sin(2*np.pi*3.7*tf*t+PHC[:,None,1])                  # remolino por MECHON
    sp=(base+gust*g)*(1+turb)
    side=np.cross(d,[0,1,0]); up=np.array([0,1.0,0])
    vec=sp[...,None]*d+(0.35*np.sin(2*np.pi*1.3*tf*t+PHC[:,None,2])*sp)[...,None]*side+(0.25*sp*np.sin(2*np.pi*0.9*tf*t+PHC[:,None,1]))[...,None]*up
    return vec*EXPO[...,None]
def toW(R,p,Xh): return (Xh-PIV)@R.T+PIV+p
def toH(R,p,Xw): return (Xw-p-PIV)@R+PIV
if GANI: head=head_gani
elif WTEST:
    def head(t):
        a=np.radians(2.0*np.sin(2*np.pi*0.25*t)); c,s_r=np.cos(a),np.sin(a); return np.array([[1,0,0],[0,c,-s_r],[0,s_r,c]]),np.array([0,0.004*np.sin(2*np.pi*0.25*t),0])
EXPO=np.clip(0.15+0.85*aoN,0.1,1.0)                                    # pelo de afuera = expuesto al viento, el de adentro tapado
# cohesion de mechon: rigidez hacia el centro del mechon (fuerte en la raiz, floja en la punta: la punta se abre)
KC=float(os.environ.get('KC','0.35'))*np.clip(1-s_,0,1)**1.5
_cnt=np.bincount(CID,minlength=CID.max()+1).astype(np.float64)
# ---- simulacion v29 (en la cabeza)
FT=float(os.environ.get('FT','6.0')); ZETA=float(os.environ.get('ZETA','1.15')); GK=float(os.environ.get('GK','0.25'))
KW=float(os.environ.get('KW','0.8')); YMM=float(os.environ.get('YMM','4.0'))/1000; PR=float(os.environ.get('PR','0.8')); TREC=float(os.environ.get('TREC','3.0'))
# (v30, Agustin 06:58: "se ve estatico, no sigue hacia donde se mueve la cabeza con cierta inercia; el pelo de arriba deberia moverse mas por
# ser el mas largo, el otro no tanto") una viga flexa con el largo al cuadrado en la frecuencia (f ~ 1/L^2): FPOW 2 = los largos de arriba
# blandos y con inercia (retraso, siguen el movimiento y vuelven con un rebote chico: ZETA_L < 1), los cortos de los costados casi rigidos.
FPOW=float(os.environ.get('FPOW','1')); ZL=float(os.environ.get('ZETA_L',str(ZETA)))
fT=np.clip(FT*(0.040/np.maximum(Lt,0.004))**FPOW,FT*0.8,30.0)[:,None]*np.random.default_rng(5).uniform(0.88,1.12,(Ns,1))   # punta (cada hebra un poco distinta)
fN=fT+(30.0-fT)*(1-s_)**2; W=2*np.pi*fN; Z=(ZETA+(ZL-ZETA)*lenF)*np.ones_like(W)
if float(os.environ.get('SUELTOS','0'))>0:                              # pocos pelos largos sueltos: mas blandos y menos frenados (se ven, pero lentos)
    LOOSE=(np.random.default_rng(17).random(Ns)<float(os.environ.get('SUELTOS','0')))&(lenF[:,0]>0.35)
    W[LOOSE]*=0.55; Z[LOOSE]=0.75; print('pelos sueltos', int(LOOSE.sum()), flush=True)
W[:,0]=1e3; W3=W[...,None]; Z3=Z[...,None]
SUB=4; DT=1.0/(FPS*SUB); NF=int(DUR*FPS)
def restW(t): R,p=head(t); return R,p
R0,p0=head(0.0); g0=np.array([0,-9.81,0.0])@R0                        # gravedad en la cabeza en reposo (el peinado ya la aguanta)
U=np.zeros_like(X0); V=np.zeros_like(X0); Uo=np.zeros_like(X0)
if os.environ.get('U_EQ','1')=='1':                                    # (v30) arranca ya deformado por lo que la cabeza trae (sin tiron del primer cuadro)
    _Rm,_pm=head(-DT); _Rc,_pc=head(0.0); _Rp,_pp=head(DT); _Xm=toW(_Rm,_pm,X0); _Xc=toW(_Rc,_pc,X0); _Xp=toW(_Rp,_pp,X0)
    _aL=((_Xp-2*_Xc+_Xm)/(DT*DT))@_Rc; _vL=((_Xp-_Xm)/(2*DT))@_Rc
    U=(-_aL+KW*((wind(0.0,_Xc)@_Rc-_vL)*EXPO[...,None])*s_[...,None])/(W[...,None]**2); U[:,0]=0
frames=[]; tip=[]; hd=[]; t0_=time.time(); sw=s_[...,None]; PREF=np.array([0,1.80,0.03])   # coronilla: referencia de la flecha de la cabeza
for f in range(NF):
    for k in range(SUB):
        t=(f*SUB+k+1)*DT
        Rm,pm=head(t-DT); Rc,pc=head(t); Rp,pp=head(t+DT)
        Xm=toW(Rm,pm,X0); Xc=toW(Rc,pc,X0); Xp_=toW(Rp,pp,X0)
        aW=(Xp_-2*Xc+Xm)/(DT*DT); vW=(Xp_-Xm)/(2*DT)                    # aceleracion y velocidad del punto de reposo (mundo)
        aL=aW@Rc; vL=vW@Rc                                              # en la cabeza
        gL=np.array([0,-9.81,0.0])@Rc
        air=(wind(t,Xc)@Rc-vL)*EXPO[...,None]                            # viento relativo a la cabeza, en la cabeza
        F_=-aL+(gL-g0)*GK+KW*air*sw-KW*V*sw                              # el aire tambien frena el movimiento propio (puntas)
        # resorte amortiguado implicito: (1 + 2zw dt + w^2 dt^2) V' = V + dt (F - w^2 (U - Uo))
        V=(V+DT*(F_-W3*W3*(U-Uo)))/(1+2*Z3*W3*DT+W3*W3*DT*DT); U=U+DT*V
        U[:,0]=0; V[:,0]=0
        X=X0+U
        for j in range(1,M):                                            # largo fijo de cada tramo (corrige la posicion, no la velocidad)
            d=X[:,j]-X[:,j-1]; l=np.linalg.norm(d,axis=-1,keepdims=True); X[:,j]=X[:,j-1]+d/np.maximum(l,1e-9)*L0[:,j-1:j]
        Xh=X[:,1:].reshape(-1,3); _,ki=SKT.query(Xh,workers=-1); h=((Xh-SP[ki])*SN[ki]).sum(1); pen=np.maximum(HMIN-h,0)
        if (pen>0).any():
            nrm=SN[ki]; X[:,1:]=(Xh+np.minimum(pen,0.002)[:,None]*nrm).reshape(Ns,M-1,3)
            vn=(V[:,1:].reshape(-1,3)*nrm).sum(1); V[:,1:]-=(np.where(pen>0,np.minimum(vn,0),0)[:,None]*nrm).reshape(Ns,M-1,3)
        U=X-X0
        dev=np.linalg.norm(U-Uo,axis=-1,keepdims=True); yl=YMM*(0.3+0.7*sw)        # memoria: pasado el limite el reposo sigue (despeinado)
        over=np.clip(dev/np.maximum(yl,1e-6)-1,0,1); Uo=Uo+(U-Uo)*over*min(PR*DT,1.0); Uo=Uo*(1-DT/TREC)
    Xh=X0+U; frames.append(Xh.astype(np.float32))
    _Rm,_pm=head(t-1.0/FPS); _Rc,_pc=head(t); _Rp,_pp=head(t+1.0/FPS); _w=lambda R_,p_:toW(R_,p_,PREF[None])[0]
    hd.append(np.r_[((_w(_Rp,_pp)-_w(_Rm,_pm))*FPS/2)@_Rc,((_w(_Rp,_pp)-2*_w(_Rc,_pc)+_w(_Rm,_pm))*FPS*FPS)@_Rc])   # velocidad y aceleracion de la cabeza (en la cabeza)
    dd=np.linalg.norm(U,axis=-1); tip.append((np.percentile(dd[:,-1],50),np.percentile(dd[:,-1],95),dd.max()))
    if f%15==0:
        print('cuadro %d/%d t=%.2f s, punta p50 / p95 / max %.1f / %.1f / %.1f mm, vel p95 %.0f mm/s, despeinado p95 %.1f mm (%.0f s)'%(f,NF,t,*(np.array(tip[-1])*1000),np.percentile(np.linalg.norm(V[:,-1],axis=-1),95)*1000,np.percentile(np.linalg.norm(Uo[:,-1],axis=-1),95)*1000,time.time()-t0_),flush=True)
np.save(OUT+'/frames.npy',np.array(frames)); np.save(OUT+'/tip.npy',np.array(tip)); np.save(OUT+'/head.npy',np.array(hd,np.float32))
T_=np.array(frames); dX=np.linalg.norm(np.diff(T_[:,np.arange(Ns),np.maximum(nn-1,0)],axis=0),axis=-1)*FPS*1000
for lo,hi in ((0,.012),(.012,.02),(.02,.03),(.03,.08)):
    m_=(Lt>=lo)&(Lt<hi); print('  hebras de %2.0f-%2.0f mm: vel punta p50 / p95 / p99 %.0f / %.0f / %.0f mm/s'%(lo*1000,hi*1000,*np.percentile(dX[:,m_],[50,95,99])))
