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
def wind(t,Xw):
    g=sm(3.2,3.5,t)*(1-sm(4.0,4.2,t)); g*=0.7+0.3*np.sin(2*np.pi*1.7*t+Xw[...,1]*40)                # rafaga de costado
    # (21/12, Agustin: "movimiento de fisicas del pelo con viento y con el movimiento de la cabeza") BRISA=m/s: viento suave de costado
    # todo el tiempo (con vaivenes lentos distintos en cada lugar de la cabeza), ademas de la rafaga
    b=float(os.environ.get('BRISA','0'))*(0.75+0.25*np.sin(2*np.pi*0.6*t+Xw[...,2]*60)+0.15*np.sin(2*np.pi*2.3*t+Xw[...,0]*90))
    return np.array([6.0,0.5,0.0])*g[...,None]+np.array([1.0,0.08,-0.25])*b[...,None]
def toW(R,p,Xh): return (Xh-PIV)@R.T+PIV+p
def toH(R,p,Xw): return (Xw-p-PIV)@R+PIV
# ---- simulacion
R,p=head(0.0); X=toW(R,p,X0); Rm,pm=head(-DT); Xp=toW(Rm,pm,X0); frames=[]; NF=int(DUR*FPS)   # arranca ya corriendo (sin tiron inicial)
GR=np.array([0,-9.81,0.0]); DRAG=float(os.environ.get('DRAG','3.0')); WK=float(os.environ.get('WK','0.010'))
tip=[]; t0_=time.time()
for f in range(NF):
    for k in range(SUB):
        t=(f*SUB+k+1)*DT; R,p=head(t); Xr=toW(R,p,X0)
        vel=(X-Xp); Xp=X.copy()
        rel=wind(t,X)*DT-vel                                          # aire: frena respecto del viento (mas en las puntas)
        X=X+vel+GR*DT*DT+rel*(DRAG*DT+WK*s_[...,None])
        X[:,0]=Xr[:,0]
        for it in range(3):
            for j in range(1,M):                                      # forma: cada tramo vuelve a su direccion del peinado (girada con la cabeza)
                tgt=X[:,j-1]+(Xr[:,j]-Xr[:,j-1]); X[:,j]+=(tgt-X[:,j])*KS[:,j:j+1]
                d=X[:,j]-X[:,j-1]; l=np.linalg.norm(d,axis=-1,keepdims=True); X[:,j]=X[:,j-1]+d/np.maximum(l,1e-9)*L0[:,j-1:j]   # largo fijo
        Xh=toH(R,p,X[:,1:].reshape(-1,3)); _,ki=SKT.query(Xh,workers=-1); h=((Xh-SP[ki])*SN[ki]).sum(1); push=np.minimum(np.maximum(HMIN-h,0),0.002)[:,None]*SN[ki]
        if (push!=0).any(): X[:,1:]=toW(R,p,(Xh+push)).reshape(Ns,M-1,3)
    Xh=toH(R,p,X.reshape(-1,3)).reshape(Ns,M,3); frames.append(Xh.astype(np.float32))
    dd=np.linalg.norm(Xh-X0,axis=-1); tip.append((np.percentile(dd[:,-1],50),np.percentile(dd[:,-1],95),dd.max()))
    if f%15==0: print('cuadro %d/%d t=%.2f s, punta p50 / p95 / max %.1f / %.1f / %.1f mm (%.0f s)'%(f,NF,t,*(np.array(tip[-1])*1000),time.time()-t0_),flush=True)
np.save(OUT+'/frames.npy',np.array(frames)); np.save(OUT+'/tip.npy',np.array(tip))
print('simulado. punta p95 maxima por tramo: correr %.1f, frenar %.1f, giro %.1f, viento %.1f mm'%tuple(1000*max(r[1] for r in tip[int(a*FPS):int(b*FPS)]) for a,b in ((0.3,1.55),(1.55,2.05),(2.05,3.2),(3.2,DUR))))
