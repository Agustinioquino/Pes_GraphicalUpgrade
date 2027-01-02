# (21/12 mg7osx) FISICA v35 = v34 + los 4 pendientes que Agustin pidio cerrar (17:20 local):
#   1. mechones vecinos distintos: cada mechon tiene un EJE propio en el que se dobla mas facil (el pelo real es de corte oval y cada mechon
#      apoya distinto en sus vecinos); antes todos seguian el mismo golpe en la misma direccion (parecido 0.97).
#   2. viento: el aire empuja solo lo que le presenta de costado (un pelo alineado con el viento casi no frena aire, Taylor 1952) y el
#      mechon se endurece cuanto mas se aparta del peinado (KNL): v34 llevaba las puntas a 55 mm con 12 m/s.
#   3. vuelta al peinado en 1-2 s (TRR 1.0). 4. frenada con 1-2 rebotes (FRENADA=1 = prueba limpia: corre, frena en 0.2 s y queda quieta).
# (21/12 mg7osx) FISICA v34 = v33 + MECHONES DE VERDAD. Agustin 18:29 UTC sobre v33: "le falta algo de individualismo a los pelos
# para no verse como un bloque". MEDIDO: en strands_v24 cid = 0 en todas las hebras (un solo mechon = la cabeza entera): la cohesion KC
# tiraba cada hebra hacia el giro promedio de TODA la cabeza y la fase del viento era una sola. v34 usa strands_v34.npz (groom34.py:
# 596 mechones de ~58 hebras, 243 sueltos) y:
#   - cada MECHON tiene su rigidez (+-VARFC 0.25), su agarre del aire (+-VARWC), su freno y su fase de viento; cada pelo varia menos dentro
#   - cohesion KC 0.9 dentro del mechon (el flequillo 0.3): las puntas del mechon van juntas y no se abren huecos
#   - zonas: FT_RESTO 1.2 / FT_FLQ 1.5, FPOW 1.5, FROOT 15; el flequillo recuerda mas el despeinado y tarda mas en volver
#   - KREP 3 y FRIC 2. Descartado: la 1a combinacion (KREP 10, KC 0.6, FT_FLQ 0.9: flequillo p95 55 mm, mechones 34 % mas abiertos) y VARFC 0.45 (arriba p95 21 mm)
#   - KPIEL: hundida en la cabeza tira hacia el peinado y no hacia lo recordado (v33 se metia con viento fuerte)
#   - los sueltos del groom (loose) no tienen mechon, son mas blandos y agarran mas aire
# (21/12 q6o44g) FISICA v31 del pelo de Messi (vista previa, no es el juego). Agustin 07:23 local (tras ver la v30): "es como muy plano al
# moverse, aunque la cabeza este rebotando el pelo solo sube y baja, no tiene peso, se ve afectado por la gravedad etc".
# MEDIDO en v30 (fisica29): cada nodo era un resorte de TRASLACION hacia su lugar y la gravedad entraba al 25 %: la hebra se corria entera
# en la direccion de -aceleracion (arriba / abajo con cada paso), el largo cambiaba hasta 15 % y el pelo no tenia peso.
# MODELO v31 (cadena de huesos, como los "spring bones" de los juegos pero con la carga real de cada hebra):
#   cada tramo j gira alrededor del nodo anterior (angulo relativo th_j, sin torsion). Carga en cada nodo k: masa x (gravedad completa
#   - aceleracion de la cabeza en ese punto) + aire. Momento en la articulacion j = suma de (x_k - x_{j-1}) x F_k de los nodos que cuelgan.
#   I_j th_j'' = M_j - M0_j - kb_j (th_j - tho_j) - c th_j'   (M0 = momento de la gravedad en el peinado de reposo: el peinado ya la aguanta,
#   pero un cambio de gravedad efectiva o de inclinacion de la cabeza entra ENTERO y con el brazo de palanca de cada hebra).
#   - largo exacto (posiciones desde la raiz con los angulos), la punta pivotea y el movimiento viaja de la raiz a la punta.
#   - hacia la cabeza es mas duro (KIN: debajo hay piel y mas pelo), hacia afuera liviano: se levanta cuando la cabeza cae y se apoya sin rebote.
#   - una hebra horizontal (arriba, hacia adelante) se hunde con cada pisada; una vertical (costados) casi no: el peso depende de la forma.
# fisica29.py salida_dir [segundos]
import sys, os, numpy as np, cv2, subprocess, time
HERE=os.path.dirname(os.path.abspath(__file__)); _d=os.path.join(os.path.dirname(HERE),'datos'); _PR=(os.environ.get('PESR') or (_d if os.path.isdir(_d) else '')).replace('\\','/')      # raiz de los datos: en la PC render_pelo\\datos, en la nube vacio
sys.path.insert(0,_PR+'/tmp/mr/scr'); sys.path.insert(0,HERE); sys.path.insert(0,(_PR+'/repo' if _PR else '/home/user/Pes_GraphicalUpgrade')+'/tools/fox')
import fmdl
from scipy.spatial import cKDTree
from PIL import Image
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True); DUR=float(sys.argv[2]) if len(sys.argv)>2 else 4.2
STR=os.environ.get('STR',_PR+'/tmp/mr/strands_v34.npz'); FILL=os.environ.get('FILL',_PR+'/tmp/mr/fill_v25c.npz')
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
HT=np.asarray(Image.open(_PR+'/tmp/mr/orig/hair_parts_bsm.png').convert('RGB')).astype(np.float32)/255
u2=S['UV2'][0::2]; col=HT[np.clip((u2[:,1]*HT.shape[0]).astype(int),0,HT.shape[0]-1),np.clip((u2[:,0]*HT.shape[1]).astype(int),0,HT.shape[1]-1)]
colN=np.zeros((Ns,M,3),np.float32); colN[nodeS,nodeJ]=np.clip((col**2.2)*2.2,0,1)
KT=cKDTree(cen); outv=nz(cen-np.array([0,1.74,0.05])); tau=np.zeros(len(cen))
for t_ in (0.002,0.005,0.009): tau+=KT.query_ball_point(cen+outv*t_,0.0018,return_length=True,workers=-1)
aoN=np.ones((Ns,M),np.float32); aoN[nodeS,nodeJ]=np.exp(-tau/max(np.percentile(tau,60)/0.3,1.0))
# ---- piel para el choque (cabeza en reposo)
FF=fmdl.Fmdl(_PR+'/tmp/mr/orig/face_high.fmdl'); fm=fmdl.meshes(FF); SP=np.concatenate([fm[i]['pos'] for i in (1,2,3)]).astype(np.float64); SN=nz(np.concatenate([fm[i]['nrm'][:,:3] for i in (1,2,3)]).astype(np.float64)); SKT=cKDTree(SP)
_,k0=SKT.query(X0.reshape(-1,3),workers=-1); H0=((X0.reshape(-1,3)-SP[k0])*SN[k0]).sum(1).reshape(Ns,M)
D0=np.linalg.norm(X0.reshape(-1,3)-SP[k0],axis=1).reshape(Ns,M)
HMIN=np.where(D0<0.012,np.minimum(H0,0.0006),-1.0)[:,1:].reshape(-1)   # choque: no entrar mas que en reposo (la piel de la cara no cubre el cuero cabelludo)
print('nodos cerca de la piel %.0f %%, por debajo de la piel en reposo %.0f %%'%(100*(D0<0.012).mean(),100*((H0<0)&(D0<0.012)).mean()))
PIV=np.array([0,1.62,0.0])                                             # la cabeza gira alrededor del cuello
RAMPA=os.environ.get('RAMPA','0')=='1'; VMAX=float(os.environ.get('VMAX','15')); GANI=os.environ.get('HEAD_GANI',''); WTEST=os.environ.get('WIND_TEST','0')=='1'; G0=float(os.environ.get('GANI_T0','0'))
if GANI:
    sys.path.insert(0,(_PR+'/repo' if _PR else '/home/user/Pes_GraphicalUpgrade')+'/tools'); import gani_cuerpo as GB
    if GANI.endswith('.npz'): _q=np.load(GANI); _HP=list(_q['HP']); _HQ=list(_q['HQ']); _b=type('B',(),dict(n=len(_HP)-1))      # (22/12) pista de la cabeza ya armada por pista39.py (varios clips del juego unidos)
    else:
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
        _pd=8; _k=np.arange(_pd,0,-1)[:,None]; _HP=np.r_[_HP[0]-_k*(_HP[1]-_HP[0]),_HP,_HP[-1]+_k[::-1]*(_HP[-1]-_HP[-2])]; _HP=_gf(_HP,_gs,axis=0)[_pd:-_pd];   # (v31) borde extrapolado: con 'nearest' el gani que arranca corriendo daba 3 g falsos en t=0
        _HQ=_gf(_HQ,_gs,axis=0,mode='nearest'); _HQ/=np.linalg.norm(_HQ,axis=1,keepdims=True)
    def _qmat(q):
        x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    _f0=int(G0*30); _R0=np.eye(3) if GANI.endswith('.npz') else _qmat(_HQ[_f0]); _P0=_HP[_f0]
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
FLF=np.random.default_rng(11).uniform(6,11,CID.max()+1)[CID][:,None]                 # (v35) el aleteo es del mechon (antes cada pelo con su ritmo: con viento fuerte el mechon se deshacia)
_rg=np.random.default_rng(3); _ph=_rg.uniform(0,2*np.pi,(CID.max()+1,3)); PHC=_ph[CID]+_rg.normal(0,float(os.environ.get('FASEP','0.5')),(Ns,3))          # fase propia de cada mechon + algo de cada pelo (v32)
P37=os.environ.get('PRUEBA37','0')=='1'                               # prueba de viento por etapas (viento37.py): calma, brisa, fuerte, cambia de lado, se corta
if P37: import viento37
def wind_dir(t):
    if WTEST and P37: a=np.radians(viento37.direccion(t)); return np.array([np.sin(a),0.06,np.cos(a)])
    if WTEST and RAMPA: a=np.radians(float(os.environ.get('RAMPA_DIR','-35'))+(60*np.sin(2*np.pi*(t-8)/10) if t>8 else 0))   # (Agustin 08:31-08:32) fija hasta 8 s, despues cambia de lado +-60 grados cada 10 s
    elif WTEST: a=np.radians(-90+360*t/max(DUR,1e-3))                  # da la vuelta: frente (camara) -> su izquierda -> atras -> su derecha
    else: a=np.radians(-60+25*np.sin(2*np.pi*t/7.0))
    return np.array([np.sin(a),0.06,np.cos(a)])
def wind(t,Xw):
    base=float(os.environ.get('BRISA','2.0')); gust=float(os.environ.get('RAFAGA','4.0'))
    if WTEST and P37: v_=viento37.vel(t); base=0.75*v_; gust=0.5*v_
    elif WTEST and RAMPA:                                                # 0-8 s: sube de 0 a 12 m/s; despues fuerte, sube y baja despacio (4.5-12 m/s, ciclo 5 s)
        if t<=8: base=0.8*VMAX*t/8; gust=0.4*VMAX*t/8
        else: k_=0.5+0.5*np.cos(2*np.pi*(t-8)/5); base=0.8*VMAX*(0.375+0.625*k_); gust=0.4*VMAX*(0.375+0.625*k_)
    d=wind_dir(t); x=(Xw@d)                                            # la rafaga entra por un lado y sale por el otro (8 m/s de frente de onda)
    g=0.5+0.5*np.sin(2*np.pi*0.23*t-x*0.8)*np.sin(2*np.pi*0.11*t+1.3)
    g=np.clip(g,0,1)**2
    tf=float(os.environ.get('TURBF','1.0')); turb=0.25*np.sin(2*np.pi*1.9*tf*t+PHC[:,None,0])+0.15*np.sin(2*np.pi*3.7*tf*t+PHC[:,None,1])                  # remolino por MECHON
    sp=(base+gust*g)*(1+turb)
    side=np.cross(d,[0,1,0]); up=np.array([0,1.0,0])
    vec=sp[...,None]*d+(0.35*np.sin(2*np.pi*1.3*tf*t+PHC[:,None,2])*sp)[...,None]*side+(0.25*sp*np.sin(2*np.pi*0.9*tf*t+PHC[:,None,1]))[...,None]*up
    fl=np.clip((sp-4.0)/8.0,0,1.5)*0.16*np.sin(2*np.pi*FLF*t+(_ph[CID][:,None,2]*3.1+(PHC-_ph[CID])[:,None,2]))     # (v33) aleteo: con viento fuerte las puntas tiemblan rapido (6-11 Hz por pelo)
    vec=vec+(fl*sp)[...,None]*side+(0.6*fl*sp)[...,None]*up
    return vec
def toW(R,p,Xh): return (Xh-PIV)@R.T+PIV+p
def toH(R,p,Xw): return (Xw-p-PIV)@R+PIV
FRENADA=os.environ.get('FRENADA','0')=='1'; CAIDA=os.environ.get('CAIDA','0')=='1'
if GANI: head=head_gani
elif FRENADA:
    def head(t):                                                       # 4 m/s parejo, frena entre 0.5 y 0.7 s (2 g) y no se mueve mas
        z=4*t if t<0.5 else 2+4*min(t-0.5,0.2)-10*min(t-0.5,0.2)**2; return np.eye(3),np.array([0,0,z])
elif CAIDA: head=lambda t:(np.eye(3),np.zeros(3))                      # cabeza quieta: algo levanta el pelo (2.5 g hacia arriba) y lo suelta en t = 0.5 s
elif WTEST:
    def head(t):
        a=np.radians(2.0*np.sin(2*np.pi*0.25*t)); c,s_r=np.cos(a),np.sin(a); return np.array([[1,0,0],[0,c,-s_r],[0,s_r,c]]),np.array([0,0.004*np.sin(2*np.pi*0.25*t),0])
EXPO=np.clip(0.15+0.85*aoN,0.1,1.0)                                    # pelo de afuera = expuesto al viento, el de adentro tapado
# cohesion de mechon: rigidez hacia el centro del mechon (fuerte en la raiz, floja en la punta: la punta se abre)
KC=float(os.environ.get('KC','0.35'))*np.clip(1-s_,0,1)**1.5
_cnt=np.bincount(CID,minlength=CID.max()+1).astype(np.float64); NCL=CID.max()+1; _cnt=np.maximum(_cnt,1)
# ---- simulacion v31 (en la cabeza)
FT=float(os.environ.get('FT','3.4')); VARF=float(os.environ.get('VARF','0.12')); FPOW=float(os.environ.get('FPOW','1.5')); FROOT=float(os.environ.get('FROOT','15'))
ZETA=float(os.environ.get('ZETA','0.6')); ZL=float(os.environ.get('ZETA_L','0.4')); GK=float(os.environ.get('GK','1.0'))
KW=float(os.environ.get('KW','0.6')); KQ=float(os.environ.get('KQ','0.25')); KIN=float(os.environ.get('KIN','3.0')); YDEG=np.radians(float(os.environ.get('YDEG','1.0')))
PR=float(os.environ.get('PR','2.0')); TREC=float(os.environ.get('TREC','10.0')); TRR=float(os.environ.get('TRR','1.0')); ACT=0.0
J=M-1; E0=np.diff(X0,axis=1)/np.maximum(L0,1e-9)[...,None]            # direccion de reposo de cada tramo (cabeza)
segOK=L0>1e-7; E0[~segOK]=np.array([0,1.0,0])
mN=np.zeros((Ns,M)); mN[:,1:]+=0.5*L0; mN[:,:-1]+=0.5*L0; mN[:,0]=0      # masa por nodo (por metro de hebra; la escala se cancela)
# (v32) SUDOR 0..1: el pelo mojado absorbe ~30-45 % de su peso en agua (misma rigidez): pesa mas, cae mas y se junta en mechones (GTA 6)
SUDOR=float(os.environ.get('SUDOR','0')); mN=mN*(1+0.4*SUDOR)
VARFC=float(os.environ.get('VARFC','0.25')); NCL0=CID.max()+1
fT=np.clip(FT*(0.040/np.maximum(Lt,0.004))**FPOW,FT*0.8,FROOT)[:,None]*np.random.default_rng(5).uniform(1-VARF,1+VARF,(Ns,1))*np.random.default_rng(15).uniform(1-VARFC,1+VARFC,NCL0)[CID][:,None]
# (v34, Agustin 19:36 UTC: "la parte del flequillo se tendria que despeinar mas, y lo demas moverse con mas estilo propio pero mantener
# la forma un poquito mas") ZONAS: FLQ = 1 en el flequillo (raiz arriba adelante, z > ~9 cm, pelo de 3-5 cm), 0 en el resto.
# PELO REAL (para los valores): una hebra de 4 cm (d 75 um, E ~3.8 GPa) tiene f1 ~11 Hz y se comba ~3 mm con su peso; en mechon con
# friccion se mueve todavia menos. Un pelo corto peinado casi no cambia de forma al correr; lo que salta es el flequillo (5-15 mm).
import zonas_pelo as ZP
_g=lambda k,d: (lambda v,dv: np.array([0]+v+dv[len(v):]))([float(x) for x in os.environ.get(k,d).split(',')],[float(x) for x in d.split(',')])   # si mandan 5 valores, el 6 (borde) sale del de aca
ZON=S['zona'].astype(int) if 'zona' in S else ZP.zonas(X0[:,0],Lt,CID); _Lm=np.array([1.0]+[max(Lt[ZON==k].mean() if (ZON==k).any() else .02,.005) for k in range(1,7)])
FLQ=ZP.suave(X0[:,0],_g('ZSUELTO','1,0.8,0.8,0.25,0,0.2')[ZON])[:,None]     # 1 = zona suelta (se despeina y tarda en volver), 0 = firme
_fz=np.exp(ZP.suave(X0[:,0],np.log(_g('ZHZ','2.9,3.1,3.2,4.5,13,5.5' if 'zona' in S else '3.0,3.5,3.5,4.8,13,8')[ZON])))  # Hz de la hebra de largo medio de cada zona
fT=(_fz*np.clip(_Lm[ZON]/np.maximum(Lt,.004),.6,1.8))[:,None]*np.random.default_rng(5).uniform(1-VARF,1+VARF,(Ns,1))*np.random.default_rng(15).uniform(1-VARFC,1+VARFC,NCL0)[CID][:,None]
# (v36, Agustin 20:27 local: "tenes que adaptar las fisicas? con el pelo nuevo") PEINADO PARADO (strands_v36.npz, groom36.py). Con los Hz de un pelo
# acostado, el pelo parado se aplastaba de 12.5 a 7 mm y rebotaba hasta 18.6 mm en el festejo (medido). Un pelo de 3 cm que se sostiene parado contra su
# peso es mas duro (viga real de 3 cm: ~21 Hz) y lleva producto: PARADO = cuantas veces sube la frecuencia (y con ella la rigidez) de una hebra que
# sale a 30 grados o mas del cuero. Las acostadas no cambian: con strands_v34.npz da lo mismo que antes.
# (v36b, Agustin 22:15 local: "darle un poco mas de movimiento en las zonas que deberia", "algo natural") con 2.4 el frente y arriba adelante quedaban
# en 11 y 6 mm (p95 del festejo; v35: 17 y 15). Con las zonas nuevas: PARADO 1.4 (se balancea mas) y APLASTA 3 (solo al hundirse es 3 veces mas duro).
PARADO=float(os.environ.get('PARADO','1.4' if 'zona' in S else '2.4')); APLASTA=float(os.environ.get('APLASTA','3' if 'zona' in S else '1')); _n0=X0[:,0]-np.array([0,1.72,0.06]); _n0/=np.linalg.norm(_n0,axis=1,keepdims=True); _t=X0[np.arange(Ns),nn-1]-X0[:,0]
_el=np.degrees(np.arcsin(np.clip((_t*_n0).sum(1)/np.maximum(np.linalg.norm(_t,axis=1),1e-9),-1,1))); _pa=np.clip((_el-8)/22,0,1); fT=fT*(1+(PARADO-1)*_pa[:,None])
print('hebras paradas (mas de 30 grados del cuero): %d; su frecuencia p50 %.1f Hz'%(int((_pa>=1).sum()),np.median(fT[_pa>=1]) if (_pa>=1).any() else 0),flush=True)
ZETAZ=ZP.suave(X0[:,0],_g('ZFRENO','0.19,0.21,0.21,0.3,0.6,0.35')[ZON])[:,None]
print('flequillo: %d hebras (peso > 0.5)'%int((FLQ[:,0]>0.5).sum()),flush=True)
sJ=s_[:,:-1]                                                            # posicion de cada articulacion a lo largo de la hebra (0 raiz)
# rigidez de viga (no por articulacion): una hebra empotrada de largo L con frecuencia propia fT tiene EI/q = (2 pi fT / 3.516)^2 L^4
# (q = masa por metro); en la cadena kb_j = EI / largo del tramo. La raiz mas dura (foliculo + producto): x (1 + RAIZK (1-s)^2).
RAIZK=float(os.environ.get('RAIZK','1.5'))
EIq=((2*np.pi*fT/3.516)**2)*(Lt[:,None]**4)
ellJ=0.5*(L0+np.c_[L0[:,1:],L0[:,-1:]]); ellJ=np.maximum(ellJ,1e-4)
KB=EIq/ellJ*(1+RAIZK*(1-sJ)**2)
ZJ=ZETAZ*np.ones((Ns,M-1))*np.random.default_rng(6).uniform(0.85,1.15,(Ns,1))*np.random.default_rng(16).uniform(0.7,1.3,NCL0)[CID][:,None]
# (v32, Agustin 08:16 local: "el pelo se ve duro, no se despeina y no parece tener pelos individuales") el pelo real se afina hacia la punta
# (el diametro baja ~35 % en el ultimo tramo y la rigidez va con d^4): la punta latiguea y se dobla, no gira como una varilla entera.
TAPER=float(os.environ.get('TAPER','0.35')); KB=KB*(1-TAPER*np.clip((sJ-0.5)/0.5,0,1))**4
KWS=np.random.default_rng(8).uniform(1-float(os.environ.get('VARW','0.3')),1+float(os.environ.get('VARW','0.3')),(Ns,1,1))*np.random.default_rng(18).uniform(1-float(os.environ.get('VARWC','0.5')),1+float(os.environ.get('VARWC','0.5')),NCL0)[CID][:,None,None]   # (v34) cada mechon agarra distinto el aire, y cada pelo algo
if 'loose' in S and os.environ.get('SUELTOS','x')=='x': os.environ['SUELTOS']='1'          # (v34) los sueltos vienen del groom
if float(os.environ.get('SUELTOS','0'))>0:
    LOOSE=S['loose'].astype(bool) if 'loose' in S else (np.random.default_rng(17).random(Ns)<float(os.environ.get('SUELTOS','0')))&(lenF[:,0]>0.35)
    KB[LOOSE]*=0.7; ZJ[LOOSE]=0.3; KWS[LOOSE]*=1.3;   # (v32) pelos finos sueltos: mas blandos, agarran mas aire, sin mechon
    print('pelos sueltos', int(LOOSE.sum()), flush=True)
    RNDR_L=LOOSE
KCJ=(float(os.environ.get('KC','1.0'))+(float(os.environ.get('KC_FLQ','0.8'))-float(os.environ.get('KC','1.0')))*FLQ)*(1+2*SUDOR)*np.clip(1-sJ,0,1)**1.5
if float(os.environ.get('SUELTOS','0'))>0: KCJ[LOOSE]=0
EXS=np.clip((EXPO*(s_>0.3)).sum(1)/np.maximum((s_>0.3).sum(1),1),0,1)[:,None]   # (v33) cuan afuera esta cada hebra (0 adentro, 1 capa de arriba)
CAPA=float(os.environ.get('CAPA','1.2')); KB=KB*(1+CAPA*(1-EXS)**2); ZJ=ZJ+0.08*CAPA*(1-EXS)
WJ_cap=None
RNDR=np.random.default_rng(12).uniform(0.9,1.1,(Ns,1))*np.random.default_rng(19).uniform(0.7,1.3,NCL0)[CID][:,None]   # (v34) ritmo de vuelta por mechon
RNDR=RNDR*(float(os.environ.get('TRR_RESTO','0.4'))+(float(os.environ.get('TRR_FLQ','0.7'))-float(os.environ.get('TRR_RESTO','0.4')))*FLQ)   # el resto vuelve antes, el flequillo tarda
TRECZ=float(os.environ.get('TREC_RESTO','5'))+(float(os.environ.get('TREC_FLQ','14'))-float(os.environ.get('TREC_RESTO','5')))*FLQ
YDEGZ=np.radians(float(os.environ.get('YDEG_RESTO','2.5'))+(float(os.environ.get('YDEG_FLQ','0.8'))-float(os.environ.get('YDEG_RESTO','2.5')))*FLQ)[...,None]   # (Ns,1,1)
KWS=KWS*(1+(float(os.environ.get('KW_FLQ','1.3'))-1)*FLQ[...,None])
if float(os.environ.get('SUELTOS','0'))>0: RNDR[RNDR_L]*=3.0          # algunos pelos sueltos casi no vuelven (quedan rebeldes)
W1=2*np.pi*fT; ZMIN=float(os.environ.get('ZMIN','0.1')); ZMODO=os.environ.get('ZMODO','1')=='1'
KREP=float(os.environ.get('KREP','3.0')); FRIC=float(os.environ.get('FRIC','2.0')); VSLIP=float(os.environ.get('VSLIP','0.05')); GH=float(os.environ.get('GH','0.0015'))
_cm=(s_>0.2); _go=X0.reshape(-1,3).min(0)-0.02; _gn=np.ceil((X0.reshape(-1,3).max(0)+0.02-_go)/GH).astype(int)+1
def _cell(X):
    ii=np.clip(((X-_go)/GH).astype(np.int64),0,_gn-1); return (ii[...,0]*_gn[1]+ii[...,1])*_gn[2]+ii[...,2]
_C0=np.bincount(_cell(X0)[_cm],minlength=int(np.prod(_gn))).astype(np.float32)
def contacto(X,Vr):
    # (v33) EL PELO NO SE ATRAVIESA Y SE TRABA: (1) donde se juntan mas pelos que en el peinado, empujan hacia afuera del amontonamiento
    # (cada uno distinto segun por donde entra: rompe el bloque); (2) friccion con la velocidad media de la celda: si casi no resbalan se
    # traban (FRIC entero), si resbalan rapido solo un 25 % (se sueltan de a poco).
    c=_cell(X); cm=c[_cm]; n=np.bincount(cm,minlength=_C0.size).astype(np.float32); out=np.zeros_like(X)
    if KREP>0:
        ex=np.maximum(n-_C0-1.0,0); top_=ex.size-1                      # (v34) diferencia central solo en las celdas con pelo (antes: toda la grilla)
        g=np.stack([(ex[np.minimum(cm+q,top_)]-ex[np.maximum(cm-q,0)])/(2*GH) for q in (int(_gn[1]*_gn[2]),int(_gn[2]),1)],-1)
        out[_cm]+=-KREP*1e-3*g*np.clip(s_[_cm][:,None],0,1)
    if FRIC>0:
        vm=np.stack([np.bincount(cm,Vr[_cm][:,k],minlength=_C0.size) for k in range(3)],-1)/np.maximum(n,1)[:,None]
        dv=vm[cm]-Vr[_cm]; slip=np.linalg.norm(dv,axis=-1,keepdims=True); k=np.where(slip<VSLIP,1.0,0.25)
        out[_cm]+=FRIC*k*dv*(n[cm]>1)[:,None]
    return out
def suffix(a): return np.flip(np.cumsum(np.flip(a,1),1),1)
def torque(X,F):                                                       # momento en cada articulacion j (alrededor del nodo j-1, j=1..M-1)
    A=suffix(np.cross(X,F))[:,1:]; B=suffix(F)[:,1:]; return A-np.cross(X[:,:-1],B)
IJ=np.zeros((Ns,J))
for j in range(J):                                                     # inercia de lo que cuelga de cada articulacion (reposo)
    IJ[:,j]=(mN[:,j+1:]*((X0[:,j+1:]-X0[:,j:j+1])**2).sum(-1)).sum(1)
IJ=np.maximum(IJ,1e-12)
# (v35) POR QUE NO HABIA LATIGAZO en v31-v34: cada articulacion se resolvia sola con la inercia de lo que cuelga de ella, y asi oscila a
# 18-50 Hz (no a los 3-6 Hz de la hebra entera): la punta seguia al golpe en el mismo cuadro, sin retraso ni rebote, y todos los mechones
# iban en fase. En la hebra real las articulaciones estan acopladas y el primer modo es fT. Se usa la inercia MODAL (I = kb / w1^2): se
# dobla lo mismo bajo una carga quieta, pero tarda lo que tarda la hebra. LAT = cuanto mas lenta es la punta que la raiz.
if os.environ.get('MODAL','1')=='1': IJ=KB/np.maximum((2*np.pi*fT)*(1-float(os.environ.get('LAT','0.25'))*sJ),1.0)**2
WJ=np.sqrt(KB/IJ); WJ[~segOK]=50.0; WJ=np.minimum(WJ,2*np.pi*float(os.environ.get("WMAX","150")))
print('frecuencia por articulacion (Hz) raiz p50 %.1f, mitad p50 %.1f, punta p50 %.1f'%tuple(np.median(WJ[:,j][segOK[:,j]])/2/np.pi for j in (0,4,8)),flush=True)
def rod(Phi,e):                                                        # Rodrigues: gira e con el vector Phi
    a=np.linalg.norm(Phi,axis=-1,keepdims=True); k=Phi/np.maximum(a,1e-12); c=np.cos(a); s=np.sin(a)
    return e*c+np.cross(k,e)*s+k*((k*e).sum(-1,keepdims=True))*(1-c)
def pose(TH,EX=None):
    E=rod(np.cumsum(TH,1),E0); X=np.empty_like(X0); X[:,0]=X0[:,0]; X[:,1:]=X0[:,:1]+np.cumsum(E*(L0*(1 if EX is None else 1+EX))[...,None],1); return X,E
# (Agustin 07:36 local: "que se estire un poco") el pelo no se estira, pero la onda si: con el tiron se abre y el mechon se alarga, despues
# vuelve. Estiramiento elastico por tramo: ESTIRA = cuanto se alarga la punta de una hebra larga con 1 g de tiron (0.04 = 4 %), crece con
# s^2 (raiz casi nada) y con el largo (costados casi nada); tope -2 % / +ESTMAX.
ESTIRA=float(os.environ.get('ESTIRA','0.04')); ESTMAX=float(os.environ.get('ESTMAX','0.04'))
mJ=np.maximum(np.flip(np.cumsum(np.flip(mN,1),1),1)[:,1:],1e-9)       # masa que cuelga de cada tramo
cJ=ESTIRA*np.c_[s_[:,1:]]**2*lenF+1e-4; WA2=9.81/(cJ*np.maximum(L0,1e-4))   # w^2 axial (1 g -> cJ de estiramiento)
perp=lambda v: v-(v*E0).sum(-1,keepdims=True)*E0                       # sin torsion: solo giros perpendiculares al tramo
# normal de la piel bajo cada punta (para KIN) y si la hebra esta apoyada
_,kt=SKT.query(X0[np.arange(Ns),np.maximum(nn-1,0)],workers=-1); NT=SN[kt]; NEAR=(D0[np.arange(Ns),np.maximum(nn-1,0)]<0.012)
SUB=4; DT=1.0/(FPS*SUB); NF=int(DUR*FPS); TANG=float(os.environ.get('TANG','0.75'))
R0,p0=head(0.0); g0=np.array([0,-9.81,0.0])@R0
def loads(t,X,Vr):
    Rm,pm=head(t-DT); Rc,pc=head(t); Rp,pp=head(t+DT)
    Xm=toW(Rm,pm,X0); Xc=toW(Rc,pc,X0); Xp_=toW(Rp,pp,X0)
    aL=((Xp_-2*Xc+Xm)/(DT*DT))@Rc; vL=((Xp_-Xm)/(2*DT))@Rc; gL=np.array([0,-9.81,0.0])@Rc
    air=(wind(t,Xc)@Rc-vL-Vr)*EXPO[...,None]
    Tn=np.empty_like(X); Tn[:,:-1]=Ecur; Tn[:,-1]=Ecur[:,-1]; air=air-TANG*(air*Tn).sum(-1,keepdims=True)*Tn   # (v35) solo el aire de costado
    sp_=np.linalg.norm(air,axis=-1,keepdims=True)
    if CAIDA and t<0.5: aL=aL-np.array([0,34.3,0.0])*sm(0.0,0.3,t)      # neto: 2.5 g hacia arriba
    F=mN[...,None]*(g0+(gL-g0)*GK-aL+KWS*(KW+KQ*sp_)*air*s_[...,None])
    if KREP>0 or FRIC>0: F=F+mN[...,None]*contacto(X,Vr)
    return F
M0=torque(X0,(mN/(1+0.4*SUDOR))[...,None]*np.broadcast_to(g0,X0.shape))               # lo que el peinado ya aguanta (gravedad en reposo)
TH=np.zeros((Ns,J,3)); OM=np.zeros((Ns,J,3)); THo=np.zeros((Ns,J,3))
EX=np.zeros((Ns,J)); VX=np.zeros((Ns,J)); X,Ecur=pose(TH,EX); Xprev=X.copy()
B0=suffix(mN[...,None]*np.broadcast_to(g0,X0.shape))[:,1:]
def step(t,zk=1.0,tl=None):
    global TH,OM,THo,EX,VX,X,Ecur,Xprev
    Vr=(X-Xprev)/DT; Xprev=X
    Fl=loads(t if tl is None else tl,X,Vr); Mx=perp(torque(X,Fl)-M0)
    FA=((suffix(Fl)[:,1:]-B0)*Ecur).sum(-1)                             # tiron a lo largo de cada tramo (sin el del peinado en reposo)
    wa=np.sqrt(WA2); VX=(VX+DT*(FA/mJ/np.maximum(L0,1e-4)-WA2*EX))/(1+2*1.0*wa*DT+WA2*DT*DT); EX=np.clip(EX+DT*VX,-0.02,ESTMAX)
    u=((X[np.arange(Ns),TIPI]-X0[np.arange(Ns),TIPI])*NT).sum(-1)        # punta hacia la cabeza (<0) o hacia afuera
    kin=1+(KIN-1)*np.clip(-u/0.0015,0,1)*NEAR                            # hacia la cabeza: duro (piel y pelo abajo); hacia afuera: liviano
    if APLASTA>1: kin=kin+(APLASTA-1)*np.clip(-((X[np.arange(Ns),TIPI]-X0[np.arange(Ns),TIPI])*_n0).sum(-1)/0.003,0,1)*_pa    # (v36b) el pelo parado se balancea libre pero resiste que lo aplasten
    # (v34) la piel no cede: en la rampa de viento v33 el peinado "recordado" (THo) se iba metiendo en la cabeza (penetra p99 9.65 mm) porque el
    # resorte tiraba hacia THo. Hundida mas de 1.5 mm, ademas tira hacia el PEINADO (TH = 0), cada vez mas fuerte (KPIEL por cada 2 mm).
    kpi=(WJ*WJ)*(KPIEL*np.clip((-u-0.0015)/0.002,0,4)*NEAR)[:,None]
    dn=np.linalg.norm(X[np.arange(Ns),TIPI]-X0[np.arange(Ns),TIPI],axis=-1)/np.maximum(DNL*Lt,1e-3)
    knl=(WJ*WJ)*(KNL*np.minimum(dn*dn,9.0))[:,None]                      # (v35) cuanto mas lejos del peinado, mas duro (tira hacia el peinado)
    kpi=kpi+knl; w2=(WJ*WJ)*kin[:,None]/(1+ANI)+kpi; w=np.sqrt(w2)
    # (v32) EL FRENO VA CONTRA EL MODO DE TODA LA HEBRA (fT), no contra cada articulacion: con zeta por articulacion (20-50 Hz) el modo
    # de 2-4 Hz quedaba frenado x5-x10 (sobre-amortiguado): la punta seguia a la cabeza sin retraso ni rebote (se veia dura, sin timing).
    z=(np.maximum(ZJ*W1/w,ZMIN) if ZMODO else ZJ)*zk
    THc=np.stack([np.stack([np.bincount(CID,TH[:,j,k],minlength=NCL)/_cnt for k in range(3)],-1) for j in range(J)],1)[CID]
    coh=(WJ*WJ*KCJ)[...,None]*(TH-THc)                                   # (v32) cohesion del mechon: raices juntas, puntas libres
    wa2=w2*KA; rh=OM+DT*(Mx/IJ[...,None]-coh-w2[...,None]*TH+(w2-kpi)[...,None]*THo)
    d1=1+2*z*w*DT+w2*DT*DT; ra=(rh*AX).sum(-1)-DT*((wa2-w2)*((TH-THo)*AX).sum(-1)); d2=1+2*z*w*DT+wa2*DT*DT
    OM=rh/d1[...,None]+(ra/d2-(rh*AX).sum(-1)/d1)[...,None]*AX            # (v35) cada eje del mechon con su rigidez, implicito en los dos
    TH=perp(TH+DT*OM); OM=perp(OM)
    if zk==1.0:
        dev=np.linalg.norm(TH-THo,axis=-1,keepdims=True)                 # memoria del despeinado: pasado YDEG el reposo sigue un poco
        over=np.clip(dev/YDEGZ-1,0,1); THo=THo+(TH-THo)*over*min(PR*DT,1.0); 
        # (v33, Agustin 15:33 local: "que en reposo se vuelvan a peinar de a poco") con la cabeza tranquila y poco viento el peinado vuelve
        # solo: primero la raiz (~2.5 s) y despues la punta (~4.5 s), cada pelo a su ritmo; moviendose casi no vuelve (TREC 10 s).
        global ACT
        Rm_,pm_=head(t-DT); Rc_,pc_=head(t); Rp_,pp_=head(t+DT); _P=PREF[None]
        acc=np.linalg.norm(((toW(Rp_,pp_,_P)-2*toW(Rc_,pc_,_P)+toW(Rm_,pm_,_P))/(DT*DT))[0])/9.81
        ws=np.linalg.norm(wind(t,toW(Rc_,pc_,X0[:1,:1].reshape(1,3)))[:1].reshape(-1,3)[0]) if (WTEST or float(os.environ.get('BRISA','0'))>0) else 0.0
        ACT=ACT+(acc+ws/10.0-ACT)*min(DT/0.5,1.0); calm=float(np.clip((0.3-ACT)/0.15,0,1))
        rate=calm/(TRR*(1+0.8*sJ)*RNDR)+(1-calm)/TRECZ
        THo=THo*(1-np.minimum(DT*rate,1.0))[...,None]
    X,Ecur=pose(TH,EX)
TIPI=np.maximum(nn-1,0); KPIEL=float(os.environ.get('KPIEL','5')); KNL=float(os.environ.get('KNL','1.0')); DNL=float(os.environ.get('DNL','0.35'))
ANI=float(os.environ.get('ANI','0.5')); _ra=np.random.default_rng(35); _ax=nz(_ra.normal(size=(NCL0,3)))[CID][:,None,:]
AX=nz(perp(np.broadcast_to(_ax,E0.shape))); KA=(1+ANI)**2   # rigidez a lo largo del eje propio: x KA; al otro lado: / (1+ANI)
if os.environ.get('U_EQ','1')=='1':                                    # arranca quieto en el equilibrio de t=0 (0.75 s con la carga de t=0, muy frenado)
    for _ in range(90): step(0.0,zk=3.0,tl=2*DT); Xprev=X                # (2 DT: antes de t=0 el gani queda quieto y la aceleracion sale falsa)
frames=[]; tip=[]; hd=[]; t0_=time.time(); PREF=np.array([0,1.80,0.03])
for f in range(NF):
    for k in range(SUB):
        t=(f*SUB+k+1)*DT
        step(t)
    Xh=X.copy()                                                        # choque con la piel solo para dibujar (no entra mas que en reposo)
    Xf=Xh[:,1:].reshape(-1,3); _,ki=SKT.query(Xf,workers=-1); h=((Xf-SP[ki])*SN[ki]).sum(1); pen=np.maximum(HMIN-h,0)
    Xh[:,1:]=(Xf+np.minimum(pen,0.004)[:,None]*SN[ki]).reshape(Ns,M-1,3)
    frames.append(Xh.astype(np.float32))
    _Rm,_pm=head(t-1.0/FPS); _Rc,_pc=head(t); _Rp,_pp=head(t+1.0/FPS); _w=lambda R_,p_:toW(R_,p_,PREF[None])[0]
    hd.append(np.r_[((_w(_Rp,_pp)-_w(_Rm,_pm))*FPS/2)@_Rc,((_w(_Rp,_pp)-2*_w(_Rc,_pc)+_w(_Rm,_pm))*FPS*FPS)@_Rc])
    dd=np.linalg.norm(Xh-X0,axis=-1); tip.append((np.percentile(dd[:,-1],50),np.percentile(dd[:,-1],95),dd.max()))
    if f%15==0:
        print('cuadro %d/%d t=%.2f s, punta p50 / p95 / max %.1f / %.1f / %.1f mm, estira p99 %.1f %%, penetra p99 %.2f mm, despeinado p95 %.1f grados (%.0f s)'%(f,NF,t,*(np.array(tip[-1])*1000),np.percentile(EX,99)*100,np.percentile(pen,99)*1000,np.degrees(np.percentile(np.linalg.norm(THo,axis=-1),95)),time.time()-t0_),flush=True)
np.save(OUT+'/frames.npy',np.array(frames)); np.save(OUT+'/tip.npy',np.array(tip)); np.save(OUT+'/head.npy',np.array(hd,np.float32))
T_=np.array(frames); dX=np.linalg.norm(np.diff(T_[:,np.arange(Ns),TIPI],axis=0),axis=-1)*FPS*1000
for lo,hi in ((0,.012),(.012,.02),(.02,.03),(.03,.08)):
    m_=(Lt>=lo)&(Lt<hi)
    if m_.any(): print('  hebras de %2.0f-%2.0f mm: vel punta p50 / p95 / p99 %.0f / %.0f / %.0f mm/s'%(lo*1000,hi*1000,*np.percentile(dX[:,m_],[50,95,99])))
