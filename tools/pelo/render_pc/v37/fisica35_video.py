# (21/12 mg7osx) fisica35_video.py = fisica26_video.py de la PC (camara que sigue + cara animada) con lo que pidio Agustin 17:20-17:36 local:
#  - la sombra del pelo sigue al movimiento (sobre el pelo, la frente, las cejas y la barba) y la luz es la aprobada (pelo_luz_mov.py);
#  - PELOS (3) pelos por hebra simulada, finos y gruesos, todos con la misma luz, rebote, translucidez y sombra (pelo_hijos.py);
#  - las hebras se reparten entre los 4 pixeles vecinos: no titilan al mover la camara; la penumbra no queda pegada a la pantalla.
#  Correr igual que antes: fisica35_video.py sim_dir salida.mp4, con STR = las mismas hebras que uso la fisica (strands_v34.npz).
# (21/12 q6o44g) fisica26_video.py: lo mismo con titulos de fisica26 (FASES = 't0:texto;t1:texto'), cara con la piel nueva (FACETEX, PORES).
# (20/12 noche q6o44g) VIDEO de la simulacion de fisica16.py: la cara (con barba, cejas, pestanas y nuca de fill) se dibuja UNA vez con
# prev4 (luz fisica HMOD 4); las hebras de la cabeza se dibujan en cada cuadro como lineas finas con luz simple (Kajiya-Kay + sombra de la
# piel + oclusion horneada aproximada; desde el 21/12 con hair_light2) y mezcla por cobertura con peso por profundidad. La camara y la luz siguen a la cabeza: lo que se
# mueve es el pelo respecto de la cabeza. Es para juzgar el MOVIMIENTO, no la luz.
# fisica16_video.py sim_dir salida.mp4
import os as _os_pr; _PR=(_os_pr.environ.get('PESR') or _os_pr.path.join(_os_pr.path.dirname(_os_pr.path.dirname(_os_pr.path.abspath(__file__))),'datos')).replace('\\','/')   # (paquete render_pelo) raiz de los datos
import sys, os, time, numpy as np, cv2, numba, subprocess, math
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,_PR+'/tmp/mr/scr'); sys.path.insert(0,HERE)
os.environ.setdefault('HMOD','4'); os.environ.setdefault('TT19','1'); os.environ.setdefault('HALO','0.75'); os.environ.setdefault('RBACK','0.85')
import prev4
from prev2 import rast, nz, rotm
import pelo_luz_mov as PL, pelo_hijos as PH; PL.valores_aprobados()
if os.environ.get('HILOS'): numba.set_num_threads(int(os.environ['HILOS']))       # varios procesos dibujando a la vez: hilos por proceso
from PIL import Image, ImageDraw, ImageFont
SIM=sys.argv[1]; OUTV=sys.argv[2]; PW=int(os.environ.get('PW','640')); SS=int(os.environ.get('PELOSS','4'))   # muestras por lado del pixel para el pelo y el borde de la cara (2 dejaba dientes)
STR=os.environ.get('STR',_PR+'/tmp/mr/strands_v34.npz'); FILL=os.environ.get('FILL',_PR+'/tmp/mr/fill_v25c.npz')
FR=np.load(SIM+'/frames.npy',mmap_mode='r'); HD=np.load(SIM+'/head.npy') if os.path.exists(SIM+'/head.npy') else None; NF,Ns,M,_=FR.shape; FPS=30
VW=[('tres cuartos',dict(yaw=-30,pitch=-6,sunAz=-40,sunEl=38,fpx=1500,cy=1.745,cz=0.02)),
    ('perfil',dict(yaw=-82,pitch=-4,sunAz=-55,sunEl=40,fpx=1350,cy=1.735,cz=0.06))]
# (21/12 v33) vista cercana a la parte de arriba adelante del pelo (zoom ~3x) para ver pelos sueltos; CERCA=0 la saca
if os.environ.get('CERCA','1')=='1': VW.append(('de cerca',dict(yaw=-25,pitch=-14,sunAz=-40,sunEl=38,fpx=float(os.environ.get('CERCA_FPX','4500')),cy=float(os.environ.get('CERCA_CY','1.815')),cz=float(os.environ.get('CERCA_CZ','0.05')))))
if os.environ.get('VISTAS'): VW=[v for v in VW if v[0] in os.environ['VISTAS'].split(',')]         # solo algunas vistas (pruebas)
# ---- datos de las hebras (los mismos que fisica16: color por uv2, oclusion por cuanto pelo hay por fuera)
S=dict(np.load(STR)); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]; nn=(en-st)//2
cen=(V[0::2]+V[1::2])/2; hw=np.linalg.norm(V[1::2]-V[0::2],axis=1)/2; nodeS=np.repeat(np.arange(Ns),nn); nodeJ=np.arange(len(cen))-np.repeat(st//2,nn)
HT=np.asarray(Image.open(_PR+'/tmp/mr/orig/hair_parts_bsm.png').convert('RGB')).astype(np.float32)/255
u2=S['UV2'][0::2]; col=HT[np.clip((u2[:,1]*HT.shape[0]).astype(int),0,HT.shape[0]-1),np.clip((u2[:,0]*HT.shape[1]).astype(int),0,HT.shape[1]-1)]
COL=np.zeros((Ns,M,3),np.float32); COL[nodeS,nodeJ]=np.clip(col**2.2*2.2,0.02,0.98);
NOR=np.zeros((Ns,M,3),np.float32); NOR[nodeS,nodeJ]=nz(S['N'][0::2]+S['N'][1::2]); XR=np.zeros((Ns,M,3)); XR[nodeS,nodeJ]=cen; XR=np.where(np.arange(M)[None,:,None]<nn[:,None,None],XR,XR[np.arange(Ns),nn-1][:,None])
HW=np.zeros((Ns,M),np.float32); HW[nodeS,nodeJ]=hw; VAL=np.zeros((Ns,M),bool); VAL[nodeS,nodeJ]=True
CID=S['cid'] if 'cid' in S else np.zeros(Ns,int)
def font(sz):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/usr/share/fonts/dejavu/DejaVuSans.ttf','C:/Windows/Fonts/arial.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p,sz)
    return ImageFont.load_default()
F1=font(18); F2=font(14)
_FS=[(float(x.split(':',1)[0]),x.split(':',1)[1]) for x in os.environ.get('FASES','0:').split(';') if x]
def phase(t):
    r=_FS[0][1]
    for t0,txt in _FS:
        if t>=t0: r=txt
    return r
# ---- cara fija por vista + profundidad + sombra de la piel vista desde el sol
sc=prev4.Scene([FILL],os.environ.get('FACETEX',_PR+'/tmp/mr/out/tex/face_bsm_alp.png')); own=np.asarray(Image.open(_PR+'/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False; sc.F,sc.K,sc.M,sc.Pv,sc.PEL,sc.KND=sc.F[kp],sc.K[kp],sc.M[kp],sc.Pv[kp],sc.PEL[kp],sc.KND[kp]; sc.own=np.ascontiguousarray(own)
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; prev4.prep(sc); sc.hmod=int(os.environ.get('VID_HMOD','5')); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1
def mkview(nm,kw,R,C,L,face):
    # R, C, L en el espacio de la cabeza (en reposo = mundo). face: imagen ya dibujada (uint8) de esa camara
    fpx=kw['fpx']; W=PW*SS; F=sc.F
    Sp=sc.proj(R,C,0.6,fpx*SS,W,W); zb,_,_=rast(Sp[F,0],Sp[F,1],Sp[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,W,0.35)
    up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); yy=np.cross(L,xx); RL=np.stack([xx,yy,L]); SW=3000; sfp=SW/0.36
    sk=sc.K!=1; Fs=F[sk]; SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=rast(SL[Fs,0],SL[Fs,1],SL[Fs,2],sc.UV[Fs,0],sc.UV[Fs,1],sc.K[sk],sc.ah,sc.af,SW,SW,0.35)
    return dict(nm=nm,kw=kw,face=face.astype(np.float32)/255,R=R,C=C,fpx=fpx*SS,W=W,zb=zb,L=L,RL=RL,sfp=sfp,SW=SW,zl=zl,cam=C+0.6*R[2])
def sunL(kw):
    az=np.deg2rad(kw['sunAz']); el=np.deg2rad(kw['sunEl']); return np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
# (21/12, Agustin: expresion de la cara que vaya con el clip y que las cejas tambien se muevan) CARAANIM=1 (con el gani del cuerpo): la
# cara hace el gesto del festejo (smil_soft.gani, entra desde neutra y queda al 80 %, mas un parpadeo cada 3-4 s) con la deformacion de
# cara_anim26.py (cara_pose.py): piel con sus pesos, barba / cejas / pestanas con los pesos W del juego. CARAANIM=0 lo apaga.
CARAANIM=os.environ.get('CARAANIM','1')=='1' and bool(os.environ.get('HEAD_GANI',''))
if CARAANIM:
    import cara_pose as CP
    DEF=CP.Deform(sc.V,[FILL]); CL_S=CP.Clip(CP.SMILE); CL_B=CP.Clip(CP.BLINK); V_REST=sc.V.copy()
    # (v35) el parpadeo salia al reves (ojos cerrados al empezar y al terminar, abiertos en el medio): el clip es aditivo y su primer cuadro es el
    # ojo ABIERTO. Se toma cada clave respecto del primer cuadro (en los parpados al reves, porque cara_pose les invierte el giro).
    _cj=lambda q:np.array([-q[0],-q[1],-q[2],q[3]])
    for n_,(R_,P_) in CL_B.TR.items():
        if R_: k0=R_[0][1]; R_[:]=[(f_,CP.qmul(_cj(q_),k0) if 'eyelid' in n_ else CP.qmul(_cj(k0),q_)) for f_,q_ in R_]
        if P_: p0_=P_[0][1]; P_[:]=[(f_,q_-p0_) for f_,q_ in P_]
    def cara_en(t):
        sc.V=DEF(CP.capas_en(t,CL_S,CL_B)); prev4.prep(sc); sc._hao=(None,)
    print('cara animada: %s (%d cuadros) + parpadeo (%d)'%(os.path.basename(CP.SMILE),CL_S.n,CL_B.n),flush=True)
# ---- pelos: hebras simuladas + hijos finos y gruesos, color de cada uno, rebote del cielo / pasto / camiseta / piel
sc.con_hebras=True; NP=int(os.environ.get('PELOS','3')); SAH=prev4.hair_sigma(np.where(VAL[...,None],COL,np.median(COL[VAL],0)).reshape(-1,3),np.repeat(np.random.default_rng(9).random((Ns,1)),M,1).ravel()).reshape(Ns,M,3)
HJ=PH.Hijos(XR,nn,CID,HW,VAL,NP); SAC=HJ.pigmento(SAH); print('pelos dibujados: %d (%d hebras x %d), ancho p5 / p50 / p95 %.0f / %.0f / %.0f micras'%(len(HJ.P),Ns,NP,*(np.percentile(HJ.HW[HJ.VAL],[5,50,95])*2e6)),flush=True)
VI,VJ=np.nonzero(VAL); RB=None; RELC=None; MAPAS={}; XF=None; YF=None; RUIDO=np.random.default_rng(12).uniform(0,2*np.pi,len(VI)).astype(np.float32); CFIJO=np.array([0,1.70,0.05])
_ds=prev4._dom_solo; prev4._dom_solo=lambda sc_,Ld,C,*a,**k:_ds(sc_,Ld,CFIJO,*a,**k)       # un solo centro: el mapa de la barba sirve para las tres camaras del cuadro
def mapas(L):
    k=PL._clave(L)
    if k not in MAPAS:
        ci=MAPAS.setdefault('cielo',None) or [PL.opacidad(XF,HW,VAL,d) for d,_ in PL.CIELO]; MAPAS['cielo']=ci; MAPAS[k]=(PL.opacidad(XF,HW,VAL,L),ci)
    return MAPAS[k]
def preparar_luz(L):
    global RB,RELC
    if RB is not None: return
    ca=SIM+'/rebote_reposo_%s.npz'%os.path.basename(STR).replace('.npz',''); full=None if os.path.exists(ca) else prev4.Scene([STR,FILL],os.environ.get('FACETEX',_PR+'/tmp/mr/out/tex/face_bsm_alp.png'))
    if full is not None:                                                # sin las tarjetas viejas del pelo del juego (783 caras), igual que sc: tapaban el cielo como un casco y el pelo en sombra quedaba negro
        k_=np.ones(len(full.F),bool); k_[np.nonzero(full.M==1)[0][:783]]=False
        for a_ in ('F','K','M','Pv','PEL','KND'): setattr(full,a_,getattr(full,a_)[k_])
        prev4.prep(full)
    PR_=XR[VI,VJ]; RELC=[prev4._dom_solo(sc,d,CFIJO)(PR_) for d,_ in PL.CIELO]
    ci=PL.cielo_en([PL.opacidad(XR,HW,VAL,d)(PR_)+r_ for (d,_),r_ in zip(PL.CIELO,RELC)]) if full is not None else None
    RB=PL.Rebote(PR_,NOR[VI,VJ],L,sc,ci,full,cache=ca)
    if full is not None: print('luz del cielo y rebote que queda entre pelos: capa de adentro %.2f, de afuera %.2f'%(RB.ty[0].mean(),RB.ty[-1].mean()),flush=True)
def a_nodos(v,k=()):
    o=np.zeros((Ns,M)+k,np.float32); o[VI,VJ]=v; return o[HJ.P]
def luz_pelo(v):
    """color de cada nodo de cada pelo en la vista v"""
    preparar_luz(v['L']); P=XF[VI,VJ]; q=(P-v['C'])@v['RL'].T
    n_=-(-len(P)//1024)*1024; g=lambda a:np.resize(a.astype(np.float32),n_).reshape(-1,1024)                          # lista de nodos como imagen (cv2.remap)
    vis=prev4.pcss(v['zl'],g(v['sfp']*q[:,0]+v['SW']/2),g(-v['sfp']*q[:,1]+v['SW']/2),g(q[:,2]-1.0),np.full((n_//1024,1024),0.6,np.float32),v['sfp'],g(RUIDO)).ravel()[:len(P)]
    Ea=RB(sc,P,v['L']); rs=prev4._dom_solo(sc,v['L'],CFIJO)(P)
    return PL.luz_nodos(YF,HJ.VAL,SAC,HJ.JIT,v['L'],v['cam'],a_nodos(vis),a_nodos(Ea,(3,)),mapas(v['L']),(a_nodos(rs),[a_nodos(x) for x in RELC]),tapa=(RB.tx,RB.ty))
_dc=float(os.environ.get('DESVIO','0.22'))
if _dc>0:                                                                          # costados: cada pelo y cada mechon apunta un poco distinto
    _r=XR[HJ.P,0]; _g=np.random.default_rng(21); _w=np.clip((np.abs(_r[:,0])-0.045)/0.015,0,1)*np.clip((1.800-_r[:,1])/0.02,0,1)
    _ic=np.unique(CID,return_inverse=True)[1][HJ.P]; PL.DT=((_g.normal(0,_dc,(len(_r),3))+_g.normal(0,_dc*0.7,(_ic.max()+1,3))[_ic])*_w[:,None])[:,None].astype(np.float32)
views=[]
for nm,kw in VW:
    kw=dict(kw); fpx=kw['fpx']*PW/760; kw['fpx']=fpx; cache=SIM+'/cara_%s_%d.png'%(nm.replace(' ','_'),PW)
    if os.environ.get('CARAFIJA','0')!='1': face=np.zeros((PW,PW,3),np.uint8)             # se dibuja en cada cuadro
    elif os.path.exists(cache): face=np.asarray(Image.open(cache).convert('RGB'))
    else: face=prev4.render(sc,W=PW,H=PW,**kw); Image.fromarray(face).save(cache)
    views.append(mkview(nm,kw,rotm(kw['yaw'],kw['pitch']),np.array([0,kw['cy'],kw['cz']]),sunL(kw),face))
    print('cara', nm, flush=True)
if os.environ.get('SOLO_CARAS'): preparar_luz(views[0]['L']); sys.exit(0)               # deja guardado el rebote de reposo para los demas procesos
# ---- (21/12, Agustin: "que la cabeza se mueva realmente y la camara la siga") CAMSIGUE=1: la cabeza (cara + pelo) va en MUNDO con la
# posicion y el giro del gani (HEAD_GANI, mismo suavizado GSM y GANI_T0 que la fisica); cada camara mira en una direccion FIJA del mundo y
# sigue la POSICION de la cabeza suavizada (gaussiana de CAMSUAVE s, como una camara de TV: sin retraso medio, pero la cabeza rebota, avanza
# y gira contra el cuadro). El sol queda fijo en el mundo. La cara se vuelve a dibujar en cada cuadro (FACESS: calidad, 2 = ~20 s por vista);
# el fondo (cielo / tribuna / pasto) es el de la camara fija, no gira con la cabeza. CAMSIGUE=0: como antes (camara pegada a la cabeza).
CAMSIGUE=os.environ.get('CAMSIGUE','1')=='1' and bool(os.environ.get('HEAD_GANI',''))
PERFRAME=CAMSIGUE or CARAANIM or os.environ.get('CARAFIJA','0')!='1'                    # la cara se dibuja en cada cuadro: la sombra del pelo sobre la piel se mueve
if not CAMSIGUE:
    HPOSE=[(np.eye(3),np.zeros(3))]*NF; PIV=np.array([0,1.62,0.0])
    for v in views: v['Cw']=np.repeat(v['C'][None],NF,0); v['Rw']=v['R']; v['Lw']=v['L']
if CAMSIGUE:
    sys.path.insert(0,_PR+'/repo/tools'); import gani_cuerpo as GB
    from scipy.ndimage import gaussian_filter1d as _gf
    _b=GB.Base(open(os.environ['HEAD_GANI'],'rb').read()); _HP=[]; _HQ=[]
    for _f in range(_b.n+1):
        _o=GB.fk(_b.rot[_f],_b.root[_f],_b.hips[_f]); _HP.append(_o['head'][0]); _HQ.append(_o['head'][1])
    _HP=np.array(_HP); _HQ=np.array(_HQ); _gs=float(os.environ.get('GSM','1.5')); G0=float(os.environ.get('GANI_T0','0'))
    if _gs>0:                                                          # igual que fisica29-33 (para que el pelo y la cabeza vayan juntos)
        for _i in range(1,len(_HQ)):
            if np.dot(_HQ[_i],_HQ[_i-1])<0: _HQ[_i]=-_HQ[_i]
        _pd=8; _k=np.arange(_pd,0,-1)[:,None]; _HP=np.r_[_HP[0]-_k*(_HP[1]-_HP[0]),_HP,_HP[-1]+_k[::-1]*(_HP[-1]-_HP[-2])]; _HP=_gf(_HP,_gs,axis=0)[_pd:-_pd]
        _HQ=_gf(_HQ,_gs,axis=0,mode='nearest'); _HQ/=np.linalg.norm(_HQ,axis=1,keepdims=True)
    def _qmat(q):
        x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    _f0=int(G0*30); _R0=_qmat(_HQ[_f0]); _P0=_HP[_f0]; PIV=np.array([0,1.62,0.0])
    def head_at(t):
        ft=np.clip(G0*30+t*30,0,len(_HP)-1.001); i=int(ft); a=ft-i
        return _qmat(GB.qslerp(tuple(_HQ[i]),tuple(_HQ[i+1]),a))@_R0.T, _HP[i]*(1-a)+_HP[i+1]*a-_P0
    HPOSE=[head_at((f+1)/FPS) for f in range(NF)]                      # el cuadro f de la simulacion es el estado en t=(f+1)/30
    CSU=float(os.environ.get('CAMSUAVE','0.15'))*FPS                    # la vista de cerca sigue mas pegada: con 3 veces de zoom la cabeza se salia del cuadro
    for v in views:
        tg=np.array([(v['C']-PIV)@Rh.T+PIV+ph for Rh,ph in HPOSE])     # el centro de la toma, llevado con la cabeza (mundo)
        _pd=int(4*CSU)+1; _k=np.arange(_pd,0,-1)[:,None]; tgx=np.r_[tg[0]-_k*(tg[1]-tg[0]),tg,tg[-1]+_k[::-1]*(tg[-1]-tg[-2])]
        v['Cw']=_gf(tgx,CSU*(0.35 if v['nm']=='de cerca' else 1),axis=0)[_pd:-_pd]; v['Rw']=v['R']; v['Lw']=v['L']
        print('camara %s: la cabeza se corre del centro de la toma hasta %.0f mm'%(v['nm'],1000*np.linalg.norm(tg-v['Cw'],axis=1).max()),flush=True)
_rotm0=prev4.rotm
P37=os.environ.get('PRUEBA37','0')=='1'; MO=None                                  # prueba de viento por etapas: el sol gira y baja, y la piel transpira cada vez mas
if P37: import viento37; HD=None
if P37 or os.environ.get('SUDOR'): import sudor37; MO=sudor37.Mojado(os.path.join(os.path.dirname(os.path.abspath(__file__)),'mojado_messi.npz'))
if PERFRAME:
    for v in views:
        _bk=dict(v['kw']); _bk['cy']+=500.0; v['bg']=prev4.render(sc,W=PW,H=PW,ss=1,**_bk).astype(np.float32)/255   # solo fondo: la toma corrida 500 m hacia arriba (corrida 50 m de costado, de perfil se veia la cabeza chiquita al fondo)
def view_now(v,f):
    if P37: a_,e_=viento37.sol((f+1)/FPS); v=dict(v,Lw=sunL(dict(sunAz=a_,sunEl=e_)))
    Rh,ph=HPOSE[f]; Rc=v['Rw']@Rh; Cc=(v['Cw'][f]-PIV-ph)@Rh+PIV; Lc=v['Lw']@Rh   # camara y sol pasados al espacio de la cabeza
    kw=dict(v['kw']); kw['sunEl']=float(np.degrees(np.arcsin(np.clip(Lc[1],-1,1)))); kw['sunAz']=float(np.degrees(np.arctan2(Lc[0],Lc[2])))
    kw.pop('cy'); kw.pop('cz'); kw.pop('cx',None)
    if sc.con_hebras: PL.poner_hebras(mapas(Lc),Lc); sc._hao=(None,)                      # antes de dibujar la cara: las hebras de este cuadro le hacen sombra
    prev4.rotm=lambda y_,p_: Rc
    try: face=prev4.render(sc,W=PW,H=PW,ss=int(os.environ.get('FACESS','2')),cx=Cc[0],cy=Cc[1],cz=Cc[2],**kw)
    finally: prev4.rotm=_rotm0
    nv=mkview(v['nm'],v['kw'],Rc,Cc,Lc,face)
    m=cv2.resize((nv['zb']>-1e8).astype(np.float32),(PW,PW),interpolation=cv2.INTER_AREA)[...,None]    # cabeza encima del fondo fijo
    nv['fondo']=v['bg']; nv['face']=nv['face']*m+v['bg']*(1-m)
    return nv
def proj(P,R,C,fpx,W):
    q=(P-C)@R.T; zc=0.6-q[...,2]; k=fpx/zc; return np.stack([k*q[...,0]+W/2,-k*q[...,1]+W/2],-1),-zc,k
def suave(Y,k=float(os.environ.get('ALISA','0.35')),veces=2):
    """saca los codos de un nodo suelto (ruido del peinado y de la simulacion): cada nodo se acerca al medio de sus vecinos; raiz y punta quedan"""
    m=HJ.VAL[:,2:]
    for _ in range(veces if k>0 else 0): Y=Y.copy(); Y[:,1:-1]+=np.where(m[...,None],k*(0.5*(Y[:,:-2]+Y[:,2:])-Y[:,1:-1]),0)
    return Y
tmp=SIM+'/fr'; os.makedirs(tmp,exist_ok=True)
# (21/12) CUADROS='i/N': este proceso dibuja solo los cuadros f %% N == i (varios procesos en paralelo, ver correr_video.py);
# los cuadros que ya existen se saltean (se puede cortar y seguir). El video se arma cuando estan todos.
_ci,_cn=[int(x) for x in os.environ.get('CUADROS','0/1').split('/')]
FFMPEG=os.environ.get('FFMPEG','ffmpeg')
for f in range(NF):
    if f%_cn!=_ci or os.path.exists(tmp+'/%04d.jpg'%f): continue
    XF=np.asarray(FR[f],np.float64); XF=np.where(np.arange(M)[None,:,None]<nn[:,None,None],XF,XF[np.arange(Ns),nn-1][:,None]); YF=suave(HJ(XF)); MAPAS.clear(); out=[]; t_c=time.time()
    if MO is not None: MO.poner(sc,viento37.sudor((f+1)/FPS) if P37 else float(os.environ['SUDOR']),0,(f+1)/FPS+20)
    if CARAANIM: cara_en((f+1)/FPS+float(os.environ.get('GANI_T0','0')))
    vnow=[view_now(v0,f) for v0 in views] if PERFRAME else views
    for v in vnow:
        P,Z,k=proj(YF,v['R'],v['C'],v['fpx'],v['W']); c=luz_pelo(v); wpx=(HJ.HW*2*k).astype(np.float32)          # ancho en pixeles
        sg=HJ.VAL[:,1:]&HJ.VAL[:,:-1]
        P0=P[:,:-1][sg].astype(np.float32); P1=P[:,1:][sg].astype(np.float32)
        Z0_,Z1_,c0_,c1_,w0_,w1_=Z[:,:-1][sg].astype(np.float32),Z[:,1:][sg].astype(np.float32),c[:,:-1][sg],c[:,1:][sg],wpx[:,:-1][sg],wpx[:,1:][sg]
        # (21/12 noche) pelos quebrados en zigzag de cerca: entre nodo y nodo se dibujaba una recta. CURVA tramos con Catmull-Rom (pasa por los nodos)
        nq=int(os.environ.get('CURVA','4')) if np.median(np.linalg.norm(P1-P0,axis=1))>8 else 1
        if nq>1:
            Pp=np.concatenate([P[:,:1],P[:,:-2]],1)[sg].astype(np.float32); Pn=np.concatenate([P[:,2:],P[:,-1:]],1)[sg].astype(np.float32)
            cr=lambda t:0.5*(2*P0+(P1-Pp)*t+(2*Pp-5*P0+4*P1-Pn)*t*t+(3*P0-Pp-3*P1+Pn)*t**3); mz=lambda a,b,t:a+(b-a)*t; tt=np.linspace(0,1,nq+1).astype(np.float32); pt=[cr(t) for t in tt]
            J=lambda a,b:(np.concatenate([mz(a,b,t) for t in tt[:-1]]),np.concatenate([mz(a,b,t) for t in tt[1:]]))
            P0,P1=np.concatenate(pt[:-1]),np.concatenate(pt[1:]); (Z0_,Z1_),(c0_,c1_),(w0_,w1_)=J(Z0_,Z1_),J(c0_,c1_),J(w0_,w1_)
        ac,aw,tr=PL.dibujar(P0,P1,Z0_,Z1_,c0_,c1_,w0_,w1_,v['zb'],v['W'],v['W'])
        hc=ac/np.maximum(aw,1e-6)[...,None]; cov=1-tr
        # cara, fondo y pelo se juntan al doble de resolucion: antes el borde de la frente (mezclado con el cielo) quedaba como dientes claros contra el pelo
        hc=prev4.aces(hc*0.42)**(1/2.2); ce=(v['zb']>-1e8); gr=lambda a:np.repeat(np.repeat(a,SS,0),SS,1)
        m1=(cv2.resize(ce.astype(np.float32),(PW,PW),interpolation=cv2.INTER_AREA)>0.99).astype(np.float32); wq=cv2.GaussianBlur(m1,(0,0),1.2); lim=cv2.GaussianBlur(v['face']*m1[...,None],(0,0),1.2)/np.maximum(wq,1e-4)[...,None]
        piel=np.where(((m1>0)|(wq<0.02))[...,None],v['face'],lim); ba=np.where(ce[...,None],gr(piel),gr(v['fondo'])) if v.get('fondo') is not None else gr(v['face'])
        img=cv2.resize((ba*tr[...,None]+hc*cov[...,None]).astype(np.float32),(PW,PW),interpolation=cv2.INTER_AREA); out.append((np.clip(img,0,1)*255+0.5).astype(np.uint8))
    fr=Image.fromarray(np.concatenate(out,1)); d=ImageDraw.Draw(fr); t=f/FPS
    if HD is not None:                                # (v30, Agustin: "el movimiento de la cabeza para ver hacia donde deberia moverse")
        vh=HD[f,:3]; ah=HD[f,3:]                      # flecha verde = hacia donde va la cabeza; naranja = hacia donde la inercia empuja el pelo (-aceleracion)
        for iv,v in enumerate(vnow):
            ox=iv*PW+PW-70; oy=70
            for vec,col,sc_,mx in ((vh,(90,255,120),40.0,55),(-ah,(255,170,60),4.0,55)):
                q=v['R']@vec; dx,dy=q[0]*sc_,-q[1]*sc_; L_=math.hypot(dx,dy)
                if L_>mx: dx,dy=dx*mx/L_,dy*mx/L_
                if L_>2: d.line((ox,oy,ox+dx,oy+dy),fill=col,width=3); d.ellipse((ox+dx-4,oy+dy-4,ox+dx+4,oy+dy+4),fill=col)
            d.ellipse((ox-3,oy-3,ox+3,oy+3),fill=(255,255,255))
        d.text((12,PW-50),'verde: hacia donde va la cabeza (%.1f m/s)   naranja: hacia donde la inercia empuja el pelo'%np.linalg.norm(vh),fill=(230,230,230),font=F2)
    d.text((12,10),'%.2f s  %s'%(t,viento37.texto(t) if P37 else phase(t)),fill=(255,255,255),font=F1)
    d.text((12,PW-26),'Vista previa mia (no es captura del juego). '+('Cabeza quieta: viento por etapas, el sol gira y baja, y la piel transpira cada vez mas.' if P37 else 'La cabeza se mueve como en el gani; la camara la sigue (suave) y el sol queda fijo.' if CAMSIGUE else 'Camara y luz siguen a la cabeza: se ve cuanto se mueve el pelo respecto de ella.'),fill=(230,230,230),font=F2)
    fr.save(tmp+'/%04d.tmp.jpg'%f,quality=92); os.replace(tmp+'/%04d.tmp.jpg'%f,tmp+'/%04d.jpg'%f)
    print('cuadro',f,NF,'%.0f s'%(time.time()-t_c),flush=True)
if _cn>1 or any(not os.path.exists(tmp+'/%04d.jpg'%f) for f in range(NF)): sys.exit(0)   # faltan cuadros de otros procesos
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS),'-i',tmp+'/%04d.jpg','-vf','tpad=stop_mode=clone:stop_duration=0.6','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV],check=True)
# lento: la misma toma a un cuarto de velocidad (para ver el rebote de las puntas)
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS/4),'-i',tmp+'/%04d.jpg','-r','30','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV.replace('.mp4','_lento.mp4')],check=True)
print(OUTV)
