# (21/12 q6o44g) FISICA v26 del pelo de Messi (vista previa, no es el juego). Sobre fisica16 (follow the leader + forma por tramo + aire +
# choque con la piel), con lo que hace el pelo real (Agustin 21/12 02:23-02:27: "el movimiento en animaciones podrias probar con una animacion
# gani para el movimiento de la cabeza"; "investiga como es el movimiento del pelo en movimiento, cuales son los grupos que mas se mueven, como
# se caen, abren o separan"; "en la prueba del viento hazla mas larga moviendo el viento de lugar"):
#  - CABEZA de un .gani real del juego (HEAD_GANI): posicion y giro del hueso de la cabeza (esqueleto de body_anim_skel, gani_cuerpo.py).
#  - MECHONES: las hebras de un mismo mechon (cid de pelo17) se mueven juntas (cohesion hacia el centro del mechon, fuerte en la raiz y
#    floja en la punta): con aceleracion o viento las puntas del mechon se ABREN en abanico y despues se vuelven a juntar.
#  - VIENTO por mechon (no por punto): rafagas y remolinos que llegan con retraso de un lado al otro de la cabeza; el pelo de AFUERA recibe
#    el viento y el de adentro queda tapado (exposicion = cuanto pelo hay por fuera).
#  - Los que mas se mueven: los largos de arriba / adelante (3-4 cm, punta libre); los costados y la nuca (~1 cm) casi rigidos (una viga
#    se dobla con el largo a la cuarta: 36 mm se dobla ~170 veces mas que 10 mm con la misma carga).
#  - WIND_TEST=1: la cabeza quieta (respira) y el viento da la vuelta alrededor (frente -> costado -> atras -> otro costado), con rafagas.
# (20/12 noche q6o44g) VISTA PREVIA DEL MOVIMIENTO DEL PELO DE MESSI (Agustin: "y que onda el movimiento? tenes una preview de eso").
# Simulacion propia de TODAS las hebras de la cabeza (36788, hasta 12 nodos) como hilos inextensibles (Muller 2012, "follow the leader")
# con rigidez de forma por tramo (el pelo corto vuelve a su peinado: mas duro en la raiz, mas suelto en la punta y en los pelos largos),
# gravedad, aire, viento con rafagas y choque con la cabeza (piel del modelo). Barba, cejas, pestanas y nuca quedan fijas a la cara.
# La cabeza hace: correr (rebote ~3 cm a 2.9 Hz e inclinacion), frenar en seco, girar la cabeza rapido (55 grados), volver y rafaga de
# viento de costado. La camara sigue a la cabeza (se ve lo que el pelo se mueve respecto de la cabeza).
# Render: la cara una sola vez con prev4 (sin el pelo de la cabeza) y las hebras en cada cuadro como lineas con luz simple (Kajiya-Kay):
# es para juzgar el MOVIMIENTO, no la luz.
# fisica16.py salida_dir [segundos]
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
# ---- simulacion
R,p=head(0.0); X=toW(R,p,X0); R1,p1=head(DT); Xp=2*X-toW(R1,p1,X0); frames=[]; NF=int(DUR*FPS)   # arranca con la velocidad que ya trae la cabeza (sin tiron); frames=[]; NF=int(DUR*FPS)   # arranca ya corriendo (sin tiron inicial)
# (21/12, Agustin: "no se dejan caer ni abrirse los pelos, ademas de despeinarse para despues acomodarse") PLAST=1:
#  1) friccion estatica del peinado: hasta YIELD grados el tramo vuelve fuerte a su forma (KS); pasado ese angulo el peinado "se rompe"
#     y la forma tira poco (KS x KLO): el pelo se deja caer por su peso y se abre con el viento.
#  2) memoria (plasticidad): si el tramo queda doblado mas alla de YIELD, su forma de reposo se corre hacia donde quedo (PR por segundo):
#     queda despeinado; despues la forma vuelve sola hacia el peinado con tiempo TREC (se acomoda de a poco, no de golpe).
#  3) cada hebra con su propia rigidez (+-30 %) dentro del mechon: las puntas se abren en abanico en vez de moverse en bloque.
PLAST=os.environ.get('PLAST','0')=='1'
D0=nz(np.diff(X0,axis=1)); D=D0.copy()                                 # direccion de reposo de cada tramo, en la cabeza (D cambia con la memoria)
YC=np.cos(np.radians(np.minimum(float(os.environ.get('YIELD','9'))+30.0*(1-lenF),80.0))); YC3=YC[:,:,None]   # los pelos cortos (costados) casi no se rompen
KLO=float(os.environ.get('KLO','0.22')); PR=float(os.environ.get('PR','5.0')); TREC=float(os.environ.get('TREC','2.5'))
# 4) PESO: la forma tira con un tiempo de respuesta (TAU, en s) y no corrigiendo casi todo en cada paso: raiz 0.04 s, punta de los largos
#    ~0.30 s, de los cortos ~0.10 s. El peso del pelo lo sostiene el peinado (friccion / producto) mientras no se rompe: la gravedad
#    actua solo en los tramos que pasaron el angulo (hold = 0) -> el pelo quieto no se cae, el despeinado si cae con su peso.
if PLAST:
    KS=np.clip(KS*np.random.default_rng(5).uniform(1-float(os.environ.get('KJIT','0.25')),1+float(os.environ.get('KJIT','0.25')),(Ns,1)),0.06,0.9)   # rigidez de la forma (la de siempre, x KS) con +-25 % por hebra
    KSF=KS*float(os.environ.get('KLO','0.3'))                          # peinado roto: tira menos (cae con su peso, se abre)
    GFREE=float(os.environ.get('GFREE','0.6'))                        # parte del peso que cae cuando se rompe (el resto lo sostienen los vecinos)
HOLD=np.ones((Ns,M,1))
# (21/12, Agustin: "algunos pelos sueltos si") unos pocos pelos largos sueltos (SUELTOS = fraccion): blandos y se rompen enseguida;
# el resto del peinado queda firme cuando hay poca accion
if PLAST and float(os.environ.get('SUELTOS','0'))>0:
    LOOSE=(np.random.default_rng(17).random(Ns)<float(os.environ.get('SUELTOS','0')))&(lenF[:,0]>0.35)
    KS[LOOSE]*=0.35; KSF[LOOSE]=KS[LOOSE]*0.7; YC[LOOSE]=np.cos(np.radians(10.0)); YC3=YC[:,:,None]
    print('pelos sueltos', int(LOOSE.sum()), flush=True)
plast_log=[]
GR=np.array([0,-9.81,0.0]); DRAG=float(os.environ.get('DRAG','3.0')); WK=float(os.environ.get('WK','0.010'))
tip=[]; t0_=time.time()
for f in range(NF):
    for k in range(SUB):
        t=(f*SUB+k+1)*DT; R,p=head(t); Xr=toW(R,p,X0)
        vel=(X-Xp); Xp=X.copy()
        rel=wind(t,X)*DT-vel                                          # aire: frena respecto del viento (mas en las puntas)
        X=X+vel+GR*DT*DT*((1-HOLD)*GFREE if PLAST else 1)+rel*(DRAG*DT+WK*s_[...,None])   # PLAST: el aire frena solo el pelo de afuera
        X[:,0]=Xr[:,0]
        for it in range(3):
            for j in range(1,M):                                      # forma: cada tramo vuelve a su direccion del peinado (girada con la cabeza)
                if PLAST:
                    dw=D[:,j-1]@R.T; cur=nz(X[:,j]-X[:,j-1]); c=(cur*dw).sum(-1,keepdims=True)
                    hb=np.clip((c-YC+0.03)/0.03,0,1); kk=KS[:,j:j+1]*hb+KSF[:,j:j+1]*(1-hb)   # pasado el angulo: tira lento
                    tgt=X[:,j-1]+dw*L0[:,j-1:j]; X[:,j]+=(tgt-X[:,j])*kk
                else:
                    tgt=X[:,j-1]+(Xr[:,j]-Xr[:,j-1]); X[:,j]+=(tgt-X[:,j])*KS[:,j:j+1]
                d=X[:,j]-X[:,j-1]; l=np.linalg.norm(d,axis=-1,keepdims=True); X[:,j]=X[:,j-1]+d/np.maximum(l,1e-9)*L0[:,j-1:j]   # largo fijo
        if KC.max()>0:                                                # mechon: cada nodo vuelve hacia (centro del mechon + su lugar en el mechon en reposo)
            Xr2=Xr; cen_=np.zeros((CID.max()+1,M,3)); cr_=np.zeros_like(cen_)
            for c_ in range(3): cen_[...,c_]=np.stack([np.bincount(CID,weights=X[:,j,c_],minlength=len(_cnt)) for j in range(M)],1)/np.maximum(_cnt,1)[:,None]; cr_[...,c_]=np.stack([np.bincount(CID,weights=Xr2[:,j,c_],minlength=len(_cnt)) for j in range(M)],1)/np.maximum(_cnt,1)[:,None]
            tgtc=cen_[CID]+(Xr2-cr_[CID]); X[:,1:]+=(tgtc[:,1:]-X[:,1:])*(KC[:,1:,None]*0.5)
        if PLAST:                                                     # memoria: el reposo sigue al tramo doblado y vuelve solo al peinado
            cur=nz(np.diff(X,axis=1))@R; c=(cur*D).sum(-1,keepdims=True)
            over=np.clip((YC3-c)/(1-YC3),0,1); D=nz(D+(cur-D)*over*min(PR*DT,1.0)); D=nz(D+(D0-D)*(DT/TREC))
            HOLD[:,1:]=np.clip((c-YC3+0.03)/0.03,0,1)
        Xh=toH(R,p,X[:,1:].reshape(-1,3)); _,ki=SKT.query(Xh,workers=-1); h=((Xh-SP[ki])*SN[ki]).sum(1); push=np.minimum(np.maximum(HMIN-h,0),0.002)[:,None]*SN[ki]
        if (push!=0).any(): X[:,1:]=toW(R,p,(Xh+push)).reshape(Ns,M-1,3)
    Xh=toH(R,p,X.reshape(-1,3)).reshape(Ns,M,3); frames.append(Xh.astype(np.float32))
    if PLAST: plast_log.append(np.degrees(np.arccos(np.clip((D*D0).sum(-1),-1,1)))[np.arange(Ns),np.maximum(nn-2,0)])   # ultimo tramo real
    dd=np.linalg.norm(Xh-X0,axis=-1); tip.append((np.percentile(dd[:,-1],50),np.percentile(dd[:,-1],95),dd.max()))
    if f%15==0: print('cuadro %d/%d t=%.2f s, punta p50 / p95 / max %.1f / %.1f / %.1f mm (%.0f s)'%(f,NF,t,*(np.array(tip[-1])*1000),time.time()-t0_),flush=True)
    if f%15==0 and PLAST: print('   despeinado (reposo corrido en la punta) p50 / p95 %.1f / %.1f grados'%tuple(np.percentile(plast_log[-1],[50,95])),flush=True)
np.save(OUT+'/frames.npy',np.array(frames)); np.save(OUT+'/tip.npy',np.array(tip))
tp=np.array(tip)*1000; print('simulado. punta p50 / p95 / max (mm): media %.1f / %.1f, pico %.1f / %.1f / %.1f'%(tp[:,0].mean(),tp[:,1].mean(),tp[:,0].max(),tp[:,1].max(),tp[:,2].max()))
# que grupos se mueven mas: largo de la hebra vs movimiento de la punta
dd=np.linalg.norm(np.array(frames)[:,:,-1]-X0[None,:,-1],axis=-1); mv=np.percentile(dd,95,axis=0)*1000
for a_,b_ in ((0,0.012),(0.012,0.02),(0.02,0.03),(0.03,0.08)):
    k_=(Lt>=a_)&(Lt<b_); print('  hebras de %2.0f-%2.0f mm (%5d): punta p95 en el tiempo, mediana %.1f mm'%(a_*1000,b_*1000,k_.sum(),np.median(mv[k_]) if k_.any() else 0))
