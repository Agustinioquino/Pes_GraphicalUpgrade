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
import camara40 as C40
if os.environ.get('HILOS'): numba.set_num_threads(int(os.environ['HILOS']))       # varios procesos dibujando a la vez: hilos por proceso
from PIL import Image, ImageDraw, ImageFont
SIM=sys.argv[1]; OUTV=sys.argv[2]; PW=int(os.environ.get('PW','640')); SS=int(os.environ.get('PELOSS','2'))   # 2 alcanza con el borde de 16 muestras y las capas (v36); el v37 del otro hilo usaba 4
STR=os.environ.get('STR',_PR+'/tmp/mr/strands_v34.npz'); FILL=os.environ.get('FILL',_PR+'/tmp/mr/fill_v25c.npz')
FR=np.load(SIM+'/frames.npy',mmap_mode='r'); HD=np.load(SIM+'/head.npy') if os.path.exists(SIM+'/head.npy') else None; NF,Ns,M,_=FR.shape; FPS=30
VW=[('tres cuartos',dict(yaw=-30,pitch=-6,sunAz=-40,sunEl=38,fpx=1500,cy=1.745,cz=0.02)),
    ('perfil',dict(yaw=-82,pitch=-4,sunAz=-55,sunEl=40,fpx=1350,cy=1.735,cz=0.06))]
# (21/12 v33) vista cercana a la parte de arriba adelante del pelo (zoom ~3x) para ver pelos sueltos; CERCA=0 la saca
if os.environ.get('CERCA','1')=='1': VW.append(('de cerca',dict(yaw=-25,pitch=-14,sunAz=-40,sunEl=38,fpx=float(os.environ.get('CERCA_FPX','4500')),cy=float(os.environ.get('CERCA_CY','1.815')),cz=float(os.environ.get('CERCA_CZ','0.05')))))
for _t in filter(None,os.environ.get('VISTA_KW','').split(';')):                                    # (22/12) cambiar una toma: 'perfil:yaw=40,fpx=1200;tres cuartos:cy=1.72'. En la caida el perfil quedaba mirando el cuello por adentro
    _n,_k=_t.split(':'); [kw.update({q.split('=')[0]:float(q.split('=')[1]) for q in _k.split(',')}) for nm,kw in VW if nm==_n]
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
_mk=os.environ.get('FACETEX','')[:-4]+'_mascara.png'                    # (v36) nuca sin la punta en V: nuca_tex36.py deja la textura y esta mascara
if os.path.exists(_mk): own[...,2]*=1-cv2.resize(cv2.imread(_mk,0),own.shape[1::-1],interpolation=cv2.INTER_AREA).astype(np.float32)/255; sc.own=np.ascontiguousarray(own)
# (v36b, Agustin 22:20 local: "que no quede la sombra vieja, ademas de proyectar sombra con este pelo") el mapa horneado trae tambien la sombra del
# peinado VIEJO del juego (tarjetas) sobre el cuero, la sien y el borde de la frente, con un borde recto. La sombra de las hebras ya se calcula en
# cada cuadro (sol y cielo, pelo_luz_mov), asi que era doble y no seguia al peinado. Quedan solo parpados, nariz, boca y orejas. OCCVIEJA=1 = como antes.
def sin_sombra_vieja(o):
    n=o.shape[0]; r=np.roll(o,n//2,1); k=n/1024; yy,xx=np.mgrid[:n,:n].astype(np.float32)/k
    ore=np.zeros_like(r)                                                 # las orejas (dos ovalos) conservan lo suyo; atras de la oreja se funde de a poco
    for cx in (364,660): ore=np.maximum(ore,np.clip((1.12-np.sqrt(((xx-cx)/36)**2+((yy-478)/104)**2))/0.24,0,1))
    m=cv2.morphologyEx(((r>0.5)&(ore<0.5)).astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); _,l,st_,_=cv2.connectedComponentsWithStats(m); q=np.isin(l,1+np.nonzero(st_[1:,4]>20000*k*k)[0]).astype(np.uint8)
    q=cv2.morphologyEx(q,cv2.MORPH_CLOSE,np.ones((25,25),np.uint8)); q=cv2.dilate(q,np.ones((21,21),np.uint8)); q[yy<200]=1                 # la parte de arriba de la textura es toda cuero cabelludo
    q=cv2.GaussianBlur(q.astype(np.float32),(0,0),2.5*k)*(1-ore); return np.roll(r*(1-q),-(n//2),1).astype(np.float32)
if os.environ.get('OCCVIEJA','0')!='1': own[...,2]=sin_sombra_vieja(own[...,2]); sc.own=np.ascontiguousarray(own)
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; prev4.prep(sc); sc.hmod=int(os.environ.get('VID_HMOD','5')); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1
# ---- (v36, Agustin 19:15 local: "revisa erores de antialiasing") barba, nuca / patillas, cejas y pestanas salian del dibujo de triangulos de prev4:
# un pelo de 0.1 mm mide menos que una muestra y quedaba como puntitos sueltos. Ahora se dibujan igual que el pelo de la cabeza (cada pelo tapa
# lo que mide). En la cara siguen haciendo la misma sombra (scL = la escena con todo) pero ya no se dibujan ahi.
import copy
from scipy.spatial import cKDTree
scL=copy.copy(sc); _rq=~(sc.KND>=0)                       # tambien la pelusa (4 y 5): con la luz de costado salia como puntitos blancos en la frente
for _a in ('F','K','M','Pv','PEL','KND','jit'): setattr(sc,_a,getattr(sc,_a)[_rq])
RF=None
def sombra_como_se_ve(V):
    # (v36b, Agustin 22:20 local: "que no quede la sombra vieja") barba, nuca y cejas se dibujan con menos pelos, mas finos y mas cortos que los del
    # relleno original, pero la sombra seguia saliendo del relleno original: una ceja y una patilla macizas pintadas en la piel. Aca cada pelo del
    # relleno hace sombra con el ancho y el largo con que se dibuja (0 = sacado).
    V=V.copy(); a=_o0+np.arange(0,len(_fs),2); h=np.repeat(np.arange(len(_st)),_nf); c=(V[a]+V[a+1])/2; w=(V[a+1]-V[a])/2*RF.sAN[h][:,None]; r=c[(_st//2)[h]]; c=r+(c-r)*RF.sLA[h][:,None]
    V[a]=c-w; V[a+1]=c+w; return V
def preparar_escena():
    scL.V=sc.V if RF is None or os.environ.get('SOMVIEJA','0')=='1' else sombra_como_se_ve(sc.V); prev4.prep(scL)
    for a_ in ('gm','gr','gAlb','gN','gC','gH'): setattr(sc,a_,getattr(scL,a_))
preparar_escena()
_FD=np.load(FILL); _fs=_FD['sid']; _st=np.flatnonzero(np.r_[True,np.diff(_fs)!=0]); _nf=(np.r_[_st[1:],len(_fs)]-_st)//2; _kf=_FD['kind'][_st]; _o0=len(sc.V)-len(_fs)
CEJA_MAS=float(os.environ.get('CEJA_MAS','0.9')); CEJA_ANCHO=float(os.environ.get('CEJA_ANCHO','1.6'))*1e-3     # (v36d, Agustin 23:20 local: "le falta ser mas anchas") copias de los pelos de la ceja y cuanto se corren hacia arriba / abajo. Con el relleno de ceja_forma36.py (ceja ya sembrada con el contorno de la textura original) no hacen falta
CEJA_NUEVA='ceja36' in _FD.files
if CEJA_NUEVA: CEJA_MAS=0.0
BOCA_Y=float(os.environ.get('BOCA_Y','1.655'))   # altura de los labios (m, cabeza en reposo)
class Relleno:
    """pelos quietos (barba, nuca, cejas, pestanas): se mueven solo con la cara (sc.V de este cuadro)"""
    fis=None
    def __init__(s,tipos=(0,1,2,3)):
        g=np.random.default_rng(21); r=np.concatenate([np.repeat(np.flatnonzero(_kf==k),3 if k==1 else 1) for k in tipos])
        # (Agustin 19:47 local: "en la barba y cejas?") fotos 2026: menton y perilla tupidos, cachete ralo. Los pelos del menton van dobles, corridos
        p0=sc.V[_o0+_st[r]]; me=(_kf[r]==0)&(np.abs(p0[:,0])<0.034)&(p0[:,1]<BOCA_Y-0.018); pa_=np.flatnonzero((_kf[r]==1)&(np.abs(p0[:,0])>0.055)&(p0[:,2]>0.06)&(p0[:,1]<1.722)); pa_=np.unique(r[pa_]); ce_=np.flatnonzero(_kf[r]==2); ce_=r[ce_[g.random(len(ce_))<CEJA_MAS]]; q_=[len(r),int(me.sum()),3*len(pa_),len(ce_)]; r=np.r_[r,r[me],np.tile(pa_,3),ce_]; s.k=_kf[r]; n=len(r)
        q_=np.repeat(np.arange(4),q_); s.extra=q_==1; s.puente=q_==2; s.ceja2=q_==3; s.nn=_nf[r]; M=int(s.nn.max()); j=np.minimum(np.arange(M)[None],s.nn[:,None]-1); s.ix=_o0+_st[r][:,None]+2*j
        s.VAL=np.arange(M)[None]<s.nn[:,None]; vv=sc.V; hw=np.linalg.norm(vv[s.ix+1]-vv[s.ix],axis=2)/2; f=np.arange(M)[None]/(s.nn[:,None]-1); hw0=np.where(s.VAL,hw,0).sum(1); s.HW=(hw*(1-0.6*np.clip((f-0.6)/0.4,0,1))*np.exp(g.normal(0,0.25,n))[:,None]*np.where(s.k==1,1/3,1.0)[:,None]).astype(np.float32)
        s.d=(g.normal(size=(n,1,3))*np.where(s.k==1,0.25e-3,0)[:,None,None]).astype(np.float32); s.JIT=np.repeat(g.random((n,1)),M,1).astype(np.float32); u=sc.UV2[s.ix]; c=HT[np.clip((u[...,1]*HT.shape[0]).astype(int),0,HT.shape[0]-1),np.clip((u[...,0]*HT.shape[1]).astype(int),0,HT.shape[1]-1)]
        # barba: con cada pelo entero se notaba color paja; mas melanina y menos canas (fotos 2026: marron rojizo apagado, canas sueltas en el menton)
        kk=np.repeat(s.k[:,None],M,1).ravel(); gb_={k_:os.environ.get(k_) for k_ in ('GRIS_BAR','PHEO_BAR')}; os.environ.update(GRIS_BAR=os.environ.get('GRIS_BAR36','0.07'),PHEO_BAR=os.environ.get('PHEO_BAR36','0.75')); s.SA=prev4.hair_sigma(np.clip(c**2.2*2.2,0.02,0.98).reshape(-1,3),s.JIT.ravel(),None,kk==0,kk==2).reshape(n,M,3); [os.environ.__setitem__(k_,v_) if v_ is not None else os.environ.pop(k_) for k_,v_ in gb_.items()]
        q=(s.k==1)|(s.k==2); s.SA[q]=PH.apagar(s.SA[q]); s.SA*=(np.exp(g.normal(0,np.where(s.k==0,0.35,0.2),n))*np.where(s.k==0,float(os.environ.get('BARBA_SA','1.3')),1.0))[:,None,None].astype(np.float32); s.SA[s.k==0]*=np.array([float(x) for x in os.environ.get('BARBA_COLOR','0.74,1.15,1.45').split(',')],np.float32)
        s.incl=(0.12*g.normal(size=(n,1,3))).astype(np.float32); s.brillo=(np.exp(g.normal(0,0.4,n))*np.where(s.k==2,float(os.environ.get('CEJA_SPEC','0.9')),np.where(s.k==0,float(os.environ.get('BARBA_SPEC','0.6')),1.0))).astype(np.float32)
        s.rough=np.where(s.k==2,0.46,float(os.environ['HROUGH']))[:,None].astype(np.float32); s.nor=nz(sc.N[s.ix]+sc.N[s.ix+1]); s.RB=None
        # el borde de la barba y de las cejas se pierde de a poco (fotos): cerca del borde quedan menos pelos, mas cortos y finos. Donde la barba
        # sigue en la patilla no hay borde; contra los labios el borde es corto.
        s.largo=np.ones(n,np.float32); raiz=(vv[s.ix[:,0]]+vv[s.ix[:,0]+1])/2; cab=cKDTree(np.r_[XR[:,0],raiz[s.k==1]]); az=g.random(n)
        if tipos[0]>=4: s.SA[:]=np.array([0.05,0.08,0.13],np.float32); s.HW*=0.35; s.brillo[:]=1.0; return     # pelusa: vello casi sin pigmento, transparente (opacidad 0.35 como en prev4)
        e=np.flatnonzero(s.ceja2)
        if len(e):                                                       # cejas mas anchas: los pelos agregados van corridos hacia los dos bordes (un poco mas hacia abajo) y apoyados en la piel; los de la cola, menos
            pk=np.unique(sc.F[(sc.M==0)&(sc.K==0)]); tk=cKDTree(sc.V[pk]); ax=np.abs(raiz[e,0]); co=np.clip((ax-0.040)/0.014,0,1); dy=np.where(g.random(len(e))<0.55,-1,0.8)*np.abs(g.normal(0.75,0.35,len(e)))*CEJA_ANCHO*(1-0.45*co)
            p1=raiz[e]+np.c_[g.normal(0,0.5e-3,len(e)),dy,np.zeros(len(e))]; dd_,jj=tk.query(p1,k=6); w_=1/np.maximum(dd_,1e-5)**2; w_/=w_.sum(1,keepdims=True); pn=nz((sc.N[pk[jj]]*w_[...,None]).sum(1)); pp=(sc.V[pk[jj]]*w_[...,None]).sum(1)
            p0_=raiz[e]; d0,j0=tk.query(p0_,k=6); w0=1/np.maximum(d0,1e-5)**2; w0/=w0.sum(1,keepdims=True); n0_=nz((sc.N[pk[j0]]*w0[...,None]).sum(1)); q0=(sc.V[pk[j0]]*w0[...,None]).sum(1)
            p1-=pn*(((p1-pp)*pn).sum(1)-((p0_-q0)*n0_).sum(1))[:,None]; s.d[e]=(p1-p0_)[:,None]; raiz[e]=p1                  # misma altura sobre la piel que el pelo original
        for kk_,paso,lejos,largo_ in ((0,1.5e-3,0.25,9e-3),(2,0.8e-3,0.25,1.1e-3)):
            q=np.flatnonzero(s.k==kk_); p=raiz[q]; gr=np.unique((p/paso).round(),axis=0)*paso; dn,ni=cKDTree(gr).query(gr,k=25); bo=np.linalg.norm(gr[ni].mean(1)-gr,axis=1)/dn[:,-1]; bd=gr[bo>lejos+0.1]
            if kk_==0: bd=bd[cab.query(bd)[0]>8e-3]
            d=cKDTree(bd).query(p)[0]; fr_=np.where((np.abs(p[:,0])<0.030)&(kk_==0),3e-3,largo_); u=np.clip(d/fr_,0,1); u=u*u*(3-2*u)
            s.HW[q]*=((0.55+0.45*u)*(az[q]<0.25+0.75*u))[:,None]; s.largo[q]=0.45+0.55*u
        b=s.k==0; s.HW[b]*=float(os.environ.get('BARBA_HW','0.80')); s.largo[b]*=float(os.environ.get('BARBA_LARGO','0.88'))      # (v36e) en las fotos la barba es fina y corta: la base marron de la piel (nuca_tex36.py) hace la mancha
        # largos y gruesos mezclados: recien cortada, pero ningun pelo mide igual que el de al lado
        b=s.k==0; s.largo[b]*=np.clip(np.exp(g.normal(-0.18,0.32,b.sum())),0.4,1.3); s.HW[b]*=(np.exp(g.normal(-0.05,0.25,b.sum())))[:,None]
        e=np.flatnonzero(s.extra); t=g.normal(size=(len(e),3))*0.45e-3; N0=nz(s.nor[e,0]); s.d[e]=(t-(t*N0).sum(1,keepdims=True)*N0)[:,None]
        # cejas: menos pelos, mas finos y con distinto tono, para que se vea la piel entre ellos y no una mancha; el verde sobraba (mas absorcion en G)
        c_=np.flatnonzero(s.k==2); s.HW[c_]*=(0.62*np.exp(g.normal(0,0.3,len(c_)))*(g.random(len(c_))<0.75))[:,None]; s.largo[c_]*=np.clip(np.exp(g.normal(0,0.2,len(c_))),0.6,1.25)
        s.SA[c_]*=(float(os.environ.get('CEJA_SA','0.62'))*np.exp(g.normal(0,0.35,len(c_))))[:,None,None]*np.array([float(x) for x in os.environ.get('CEJA_COLOR','0.88,1.12,1.22').split(',')],np.float32)      # (v36b) 0.93 -> 0.75: en la foto de estudio la ceja mide 0.36 de la piel, no negra. (v36d) 0.62 y algo mas marron, mirando la ceja pintada original; con 0.45 y mas rojo se ponia naranja con el sol bajo (rojo / azul 4.6, asi 3.3)
        # (v36b, "verifica la forma de las cejas") en las fotos el cuerpo esta en el medio y la cola se afina y se pierde; aca terminaba cuadrada
        ax=np.abs(raiz[c_,0]); x0,x1=np.percentile(ax,[50,97]); co=np.clip((ax-x0)/(x1-x0),0,1); co=co*co*(3-2*co); co=co*(not CEJA_NUEVA); s.HW[c_]*=((1-0.20*co)*(g.random(len(c_))<1-0.20*co))[:,None]; s.largo[c_]*=1-0.12*co     # la ceja nueva ya trae su cola
        # nuca (igual que en pelo_hijos): sin la punta en V
        q=np.flatnonzero(s.k==1); un=np.clip((raiz[q,1]-PH.NUCA_Y)/0.016,0,1); un=np.where(raiz[q,2]<0.02,un*un*(3-2*un),1.0); s.largo[q]*=0.5+0.5*un; s.HW[q]*=((0.4+0.6*un)*(g.random(len(q))<0.08+0.92*un))[:,None]
        # entre la patilla y la barba las fotos muestran barba corta que las une y aca quedaba piel pelada: copias de los pelos de abajo de la patilla,
        # corridas 3 a 20 mm hacia abajo y apoyadas sobre la piel, mas cortas y finas
        e=np.flatnonzero(s.puente)
        if len(e):
            pk=np.unique(sc.F[(sc.M==0)&(sc.K==0)]); tk=cKDTree(sc.V[pk]); p1=raiz[e]+np.c_[g.normal(0,1.5e-3,len(e)),-g.uniform(3e-3,20e-3,len(e)),g.normal(0,2.5e-3,len(e))]; ii=pk[tk.query(p1)[1]]; nn_=nz(sc.N[ii]); p1-=nn_*((p1-sc.V[ii])*nn_).sum(1,keepdims=True)
            s.d[e]=(p1-raiz[e])[:,None]; s.largo[e]*=g.uniform(0.3,0.6,len(e)); s.HW[e]*=g.uniform(0.5,0.8,(len(e),1)); s.k[e]=9; raiz[e]=p1                    # 9: ya no los toca la cuenta de la patilla
        # patillas: el pelo se pierde hacia abajo delante de la oreja y la barba arranca de a poco a la altura del lobulo
        for kk_,uu in ((1,np.clip((raiz[:,1]-PH.PATILLA_Y)/0.040,0,1)),(0,0.5+0.5*np.clip((PH.PATILLA_Y-0.015-raiz[:,1])/0.030,0,1))):
            q=np.flatnonzero((s.k==kk_)&(np.abs(raiz[:,0])>0.055)&(raiz[:,2]>0.045)); v_=uu[q]; v_=1-(1-v_*v_*(3-2*v_))*np.clip((raiz[q,2]-0.045)/0.015,0,1); s.largo[q]*=0.45+0.55*v_; s.HW[q]*=((0.45+0.55*v_)*(g.random(len(q))<0.45+0.55*v_))[:,None]
        # lo que cada pelo del relleno original termina tapando (para su sombra): suma de sus copias
        q=~s.puente; an=np.where(s.VAL,s.HW,0).sum(1)/np.maximum(hw0,1e-9); s.sAN=np.bincount(r[q],an[q],len(_st)); s.sLA=np.bincount(r[q],s.largo[q],len(_st))/np.maximum(np.bincount(r[q],minlength=len(_st)),1); s.sLA=np.where(np.bincount(r[q],minlength=len(_st))>0,s.sLA,1.0)
        s.sAN=np.where(np.bincount(r[q],minlength=len(_st))>0,s.sAN,1.0).clip(0,2.5)
    def X(s): a=(sc.V[s.ix]+sc.V[s.ix+1])/2; x=(a[:,:1]+(a-a[:,:1])*s.largo[:,None,None]+s.d).astype(np.float32); return x if s.fis is None else x+s.fis
    def mover(s,f):
        """(Agustin 20:28 local: barba y cejas "no tienen fisica como el pelo") la misma cuenta que el pelo, a su escala: cada pelo es una varilla con resorte en
        la raiz, y su frecuencia sube con 1 / largo^2 (la hebra de 20.5 mm de fisica35.py da 6.1 Hz -> 4 mm: 160 Hz, 8 mm: 40 Hz). Tan duro responde al
        instante: la punta se corre (gravedad vista desde la cabeza - aceleracion de la raiz) / w^2, sin memoria (cada cuadro se puede dibujar solo)."""
        s.fis=None; x=s.X(); m=np.maximum(s.nn-1,1); tip=x[np.arange(len(x)),m]; t=tip-x[:,0]; Lh=np.maximum(np.linalg.norm(t,axis=1),3e-4); t/=Lh[:,None]
        w2=(2*np.pi*FREF_BAR*(0.0205/Lh)**2)**2; g_=np.array([0,-9.81,0]); P=lambda i: (x[:,0]-PIV)@HPOSE[min(max(i,0),NF-1)][0].T+PIV+HPOSE[min(max(i,0),NF-1)][1]
        aw=(P(f+1)-2*P(f)+P(f-1))*FPS**2 if 0<f<NF-1 else np.zeros((len(x),3)); d=((g_-aw)@HPOSE[f][0]-g_)/w2[:,None]; d-=t*(d*t).sum(1,keepdims=True)
        q=np.linalg.norm(d,axis=1); d*=np.minimum(1,0.35*Lh/np.maximum(q,1e-12))[:,None]; fr=np.clip(np.arange(x.shape[1])[None]/m[:,None],0,1); s.fis=(d[:,None]*((3*fr**2-fr**3)/2)[...,None]).astype(np.float32)
        return np.linalg.norm(d,axis=1),np.linalg.norm(aw,axis=1)
FREF_BAR=float(os.environ.get('FREF_BAR','6.1'))                        # Hz de la hebra de 20.5 mm; 0 apaga la fisica de barba y cejas
RF=Relleno(); preparar_escena(); RP=Relleno((4,5)); sc.sa_ref=np.median(RF.SA[RF.VAL],0)
def mkview(nm,kw,R,C,L,face):
    # R, C, L en el espacio de la cabeza (en reposo = mundo). face: imagen ya dibujada (uint8) de esa camara
    fpx=kw['fpx']; W=PW*SS; F=sc.F
    Sp=sc.proj(R,C,0.6,fpx*SS,W,W); zb,_,_=rast(Sp[F,0],Sp[F,1],Sp[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,W,0.35)
    up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); yy=np.cross(L,xx); RL=np.stack([xx,yy,L]); SW=3000; sfp=SW/0.36
    sk=sc.K!=1; Fs=F[sk]; SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=rast(SL[Fs,0],SL[Fs,1],SL[Fs,2],sc.UV[Fs,0],sc.UV[Fs,1],sc.K[sk],sc.ah,sc.af,SW,SW,0.35)
    Sf=Sp*np.array([2,2,1.0]); zf,_,_=rast(Sf[Fs,0],Sf[Fs,1],Sf[Fs,2],sc.UV[Fs,0],sc.UV[Fs,1],sc.K[sk],sc.ah,sc.af,2*W,2*W,0.35); cub=cv2.resize((zf>-1e8).astype(np.float32),(W,W),interpolation=cv2.INTER_AREA)      # borde de la cabeza con 16 muestras por pixel
    return dict(cub=cub,nm=nm,kw=kw,face=face.astype(np.float32)/255,R=R,C=C,fpx=fpx*SS,W=W,zb=zb,L=L,RL=RL,sfp=sfp,SW=SW,zl=zl,cam=C+0.6*R[2])
def sunL(kw):
    az=np.deg2rad(kw['sunAz']); el=np.deg2rad(kw['sunEl']); return np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
# (21/12, Agustin: expresion de la cara que vaya con el clip y que las cejas tambien se muevan) CARAANIM=1 (con el gani del cuerpo): la
# cara hace el gesto del festejo (smil_soft.gani, entra desde neutra y queda al 80 %, mas un parpadeo cada 3-4 s) con la deformacion de
# cara_anim26.py (cara_pose.py): piel con sus pesos, barba / cejas / pestanas con los pesos W del juego. CARAANIM=0 lo apaga.
ENTRE_V=float(os.environ.get('ENTRE_V','0.5'))      # (22/12) ojos algo entrecerrados por el sol durante el gesto (camara40.py)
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
        sc.V=DEF(CP.capas_en(t,CL_S,CL_B)+([(CL_B,4.0,0.35*ENTRE_V)] if ENTRE_V>0 else [])); sc.wrW=C40.arrugas(ENTRE_V) if ENTRE_V>0 else None; preparar_escena(); sc._hao=(None,)
    print('cara animada: %s (%d cuadros) + parpadeo (%d)'%(os.path.basename(CP.SMILE),CL_S.n,CL_B.n),flush=True)
# ---- pelos: hebras simuladas + hijos finos y gruesos, color de cada uno, rebote del cielo / pasto / camiseta / piel
sc.con_hebras=True; NP=int(os.environ.get('PELOS','3')); SAH=prev4.hair_sigma(np.where(VAL[...,None],COL,np.median(COL[VAL],0)).reshape(-1,3),np.repeat(np.random.default_rng(9).random((Ns,1)),M,1).ravel()).reshape(Ns,M,3)
HJ=PH.Hijos(XR,nn,CID,HW,VAL,NP,nor=NOR[:,0]); SAC=HJ.pigmento(SAH); print('pelos dibujados: %d (%d hebras x %d), ancho p5 / p50 / p95 %.0f / %.0f / %.0f micras'%(len(HJ.P),Ns,NP,*(np.percentile(HJ.HW[HJ.VAL],[5,50,95])*2e6)),flush=True)
VI,VJ=np.nonzero(VAL); RB=None; RELC=None; MAPAS={}; XF=None; YF=None; RUIDO=np.random.default_rng(12).uniform(0,2*np.pi,len(VI)).astype(np.float32); CFIJO=np.array([0,1.70,0.05])
_ds=prev4._dom_solo; prev4._dom_solo=lambda sc_,Ld,C,*a,**k:_ds(scL,Ld,CFIJO,*a,**k)       # un solo centro: el mapa de la barba sirve para las tres camaras del cuadro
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
    return PL.luz_nodos(YF,HJ.VAL,SAC,HJ.JIT,v['L'],v['cam'],a_nodos(vis),a_nodos(Ea,(3,)),mapas(v['L']),(a_nodos(rs),[a_nodos(x) for x in RELC]),tapa=(RB.tx,RB.ty),incl=HJ.incl,brillo=HJ.brillo)
def sombra_cabeza(v,P,ru):
    q=(P-v['C'])@v['RL'].T; n_=-(-len(P)//1024)*1024; g=lambda a:np.resize(a.astype(np.float32),n_).reshape(-1,1024)
    return prev4.pcss(v['zl'],g(v['sfp']*q[:,0]+v['SW']/2),g(-v['sfp']*q[:,1]+v['SW']/2),g(q[:,2]-1.0),np.full((n_//1024,1024),0.6,np.float32),v['sfp'],g(ru)).ravel()[:len(P)]
def luz_relleno(v,X,RF=RF):
    preparar_luz(v['L']); sh=RF.VAL.shape; P=X.reshape(-1,3).astype(np.float64)
    if RF.RB is None: RF.RB=PL.Rebote(P,RF.nor.reshape(-1,3),v['L'],scL,None,NM=5000)
    Ea=RF.RB(scL,P,v['L']).reshape(sh+(3,)); vis=sombra_cabeza(v,P,np.random.default_rng(5).uniform(0,2*np.pi,len(P))).reshape(sh)
    r6=[prev4._dom_solo(sc,d,CFIJO)(X) for d,_ in PL.CIELO]
    RF.sol=vis
    return PL.luz_nodos(X,RF.VAL,RF.SA,RF.JIT,v['L'],v['cam'],vis,Ea,mapas(v['L']),(prev4._dom_solo(sc,v['L'],CFIJO)(X),r6),incl=RF.incl,brillo=RF.brillo,amb=np.where(RF.k==0,float(os.environ.get('BARBA_AMB','1.8')),np.where(RF.k==2,float(os.environ.get('CEJA_AMB','1.3')),1.0)).astype(np.float32) if RF.k[0]<4 else 0.4,neu=float(os.environ.get('BARBA_NEU','0.9')) if RF.k[0]<4 else 0.0,rough=RF.rough)
def tramos(v,X,VAL,HW_,c):
    """segmentos en pantalla de un grupo de pelos, con la curva entre nodos"""
    P,Z,k=proj(PH.curvar(X),v['R'],v['C'],v['fpx'],v['W']); c=PH.medios(c); w=(PH.medios(HW_)*2*k).astype(np.float32); sg=np.repeat(VAL[:,1:]&VAL[:,:-1],2,1); e=lambda a:(a[:,:-1][sg].astype(np.float32),a[:,1:][sg].astype(np.float32))
    return [*e(P),*e(Z),*e(c),*e(w)]
def pelo_en(v):
    S_=tramos(v,YF,HJ.VAL,HJ.HW,luz_pelo(v))
    X=RF.X(); S_=[np.concatenate(q) for q in zip(S_,tramos(v,X,RF.VAL,RF.HW,luz_relleno(v,X)))]
    if os.environ.get('PELF','1')=='1':
        X=RP.X(); Vw=nz(v['cam']-X); back=-(Vw*v['L']).sum(-1)
        if (back>-0.3).any():                                           # solo de cerca y con el sol de costado o de atras (como pes_hairown)
            c=luz_relleno(v,X,RP); k_=prev4.pel_vis(Vw,v['L'],RP.sol,0.6/(v['fpx']/SS)*1000*PW/1920); S_=[np.concatenate(q) for q in zip(S_,tramos(v,X,RP.VAL,RP.HW*k_,c))]
    return PL.dibujar(*S_,v['zb'],v['W'],v['W'])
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
    if os.environ['HEAD_GANI'].endswith('.npz'): _q=np.load(os.environ['HEAD_GANI']); _HP=list(_q['HP']); _HQ=list(_q['HQ']); _b=type('B',(),dict(n=len(_HP)-1))      # (22/12) pista de la cabeza ya armada por pista39.py (varios clips del juego unidos)
    else:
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
    _f0=int(G0*30); _R0=np.eye(3) if os.environ['HEAD_GANI'].endswith('.npz') else _qmat(_HQ[_f0]); _P0=_HP[_f0]; PIV=np.array([0,1.62,0.0])
    def head_at(t):
        ft=np.clip(G0*30+t*30,0,len(_HP)-1.001); i=int(ft); a=ft-i
        return _qmat(GB.qslerp(tuple(_HQ[i]),tuple(_HQ[i+1]),a))@_R0.T, _HP[i]*(1-a)+_HP[i+1]*a-_P0
    HPOSE=[head_at((f+1)/FPS) for f in range(NF)]                      # el cuadro f de la simulacion es el estado en t=(f+1)/30
    CSU=float(os.environ.get('CAMSUAVE','0.15'))*FPS                    # la vista de cerca sigue mas pegada: con 3 veces de zoom la cabeza se salia del cuadro
    for v in views:
        tg=np.array([(v['C']-PIV)@Rh.T+PIV+ph for Rh,ph in HPOSE])     # el centro de la toma, llevado con la cabeza (mundo)
        _pd=int(4*CSU)+1; _k=np.arange(_pd,0,-1)[:,None]; tgx=np.r_[tg[0]-_k*(tg[1]-tg[0]),tg,tg[-1]+_k[::-1]*(tg[-1]-tg[-2])]
        v['Cw']=_gf(tgx,CSU*(0.35 if v['nm']=='de cerca' else 1),axis=0)[_pd:-_pd]; v['Rw']=v['R']; v['Lw']=v['L']
        if v['nm']!='de cerca' and os.environ.get('ENCUADRE','1')=='1':     # (22/12, festejo v39) en el cabezazo de los 3,5 s la cabeza se salia por la derecha: la camara se corre lo justo, y de a poco, para que entre entera
            ph_=np.r_[XR[::97,0],XR[::97,-1],[[0,1.69,0.165],[0,1.70,0.13]]].astype(np.float64); fp_=v['kw']['fpx']; lim=0.485*PW; co=np.zeros((NF,2))
            for f_,(Rh,ph) in enumerate(HPOSE):
                q_=((ph_-PIV)@Rh.T+PIV+ph-v['Cw'][f_])@v['Rw'].T; k_=fp_/(0.6-q_[:,2]); a_,b_=k_*q_[:,0],k_*q_[:,1]
                co[f_]=(max(a_.max()-lim,0)+min(a_.min()+lim,0),max(b_.max()-lim,0))
            from scipy.ndimage import maximum_filter1d as _mx
            cs=_gf(np.stack([_mx(np.maximum(co[:,0],0),9)-_mx(np.maximum(-co[:,0],0),9),_mx(co[:,1],9)],1),2.5,axis=0,mode='nearest'); cs[np.abs(cs).max(1)<0.5]=0
            v['Cw']=v['Cw']+(cs[:,:1]*v['Rw'][0]+cs[:,1:]*v['Rw'][1])*0.6/fp_; v['corrida']=cs
            print('encuadre %s: la camara se corre hasta %.0f px en los cuadros %s'%(v['nm'],np.abs(cs).max(),' '.join(map(str,np.flatnonzero(np.abs(cs).max(1)>0)))),flush=True)
        print('camara %s: la cabeza se corre del centro de la toma hasta %.0f mm'%(v['nm'],1000*np.linalg.norm(tg-v['Cw'],axis=1).max()),flush=True)
_rotm0=prev4.rotm
if not C40.CLIMA:
    for k_ in ('SKYZ','SKYH','STANDS'): setattr(prev4,k_,(getattr(prev4,k_)*C40.CIELOK).astype(np.float32))
    _cs0=PL.color_sol; PL.color_sol=lambda L,sun=None: _cs0(L,C40.SOL)
if PERFRAME:
    for v in views:
        _bk=dict(v['kw']); _bk['cy']+=500.0; v['bg']=prev4.render(sc,W=PW,H=PW,ss=1,**_bk).astype(np.float32)/255   # solo fondo: la toma corrida 500 m hacia arriba (corrida 50 m de costado, de perfil se veia la cabeza chiquita al fondo)
# (v37, hilo q6o44g) prueba de viento por etapas, sol que gira y piel que transpira: se enganchan aca tal cual estaban en su copia
P37=os.environ.get('PRUEBA37','0')=='1'; MO=None
if P37: import viento37; HD=None
if P37 or os.environ.get('SUDOR'): import sudor37; MO=sudor37.Mojado(os.path.join(os.path.dirname(os.path.abspath(__file__)),'mojado_messi.npz'))
def view_now(v,f):
    if P37: a_,e_=viento37.sol((f+1)/FPS); v=dict(v,Lw=sunL(dict(sunAz=a_,sunEl=e_)))
    Rh,ph=HPOSE[f]; Rc=v['Rw']@Rh; Cc=(v['Cw'][f]-PIV-ph)@Rh+PIV; Lc=v['Lw']@Rh   # camara y sol pasados al espacio de la cabeza
    kw=dict(v['kw']); kw['sunEl']=float(np.degrees(np.arcsin(np.clip(Lc[1],-1,1)))); kw['sunAz']=float(np.degrees(np.arctan2(Lc[0],Lc[2])))
    kw.pop('cy'); kw.pop('cz'); kw.pop('cx',None)
    if not C40.CLIMA:                                      # (22/12) sol segun su altura en el mundo (no la de la cabeza) y la camara que lo compensa
        a_=C40.atm(np.degrees(np.arcsin(np.clip(v['Lw'][1],-1,1)))); C40.SOL=3.3*a_; C40.EXPO=0.42*C40.expo(a_); kw['sun']=C40.SOL; kw['expo']=C40.EXPO
    if sc.con_hebras: PL.poner_hebras(mapas(Lc),Lc); sc._hao=(None,)                      # antes de dibujar la cara: las hebras de este cuadro le hacen sombra
    prev4.rotm=lambda y_,p_: Rc
    try: face=prev4.render(sc,W=PW,H=PW,ss=int(os.environ.get('FACESS','2')),cx=Cc[0],cy=Cc[1],cz=Cc[2],**kw)
    finally: prev4.rotm=_rotm0
    nv=mkview(v['nm'],v['kw'],Rc,Cc,Lc,face)
    nv['fondo']=v['bg']
    return nv
def proj(P,R,C,fpx,W):
    q=(P-C)@R.T; zc=0.6-q[...,2]; k=fpx/zc; return np.stack([k*q[...,0]+W/2,-k*q[...,1]+W/2],-1),-zc,k
tmp=SIM+'/fr'; os.makedirs(tmp,exist_ok=True)
# (21/12) CUADROS='i/N': este proceso dibuja solo los cuadros f %% N == i (varios procesos en paralelo, ver correr_video.py);
# los cuadros que ya existen se saltean (se puede cortar y seguir). El video se arma cuando estan todos.
_ci,_cn=[int(x) for x in os.environ.get('CUADROS','0/1').split('/')]
FFMPEG=os.environ.get('FFMPEG','ffmpeg')
for f in range(NF):
    if f%_cn!=_ci or os.path.exists(tmp+'/%04d.jpg'%f): continue
    XF=np.asarray(FR[f],np.float64); XF=np.where(np.arange(M)[None,:,None]<nn[:,None,None],XF,XF[np.arange(Ns),nn-1][:,None]); XF=PH.suavizar(XF.astype(np.float32),HJ.nn,PH.SUAVE).astype(np.float64); YF=HJ(XF)
    if FREF_BAR>0:
        _d,_a=RF.mover(f); print('barba y cejas, cuadro %d: sacudon de la raiz p95 %.1f m/s2; punta corrida mm p50 / p95 / max: barba %s  cejas %s  nuca %s'%((f,np.percentile(_a,95))+tuple(np.array2string(np.r_[np.percentile(_d[RF.k==k_],[50,95]),_d[RF.k==k_].max()]*1e3,precision=3) for k_ in (0,2,1))),flush=True)
    if MO is not None: MO.poner(sc,viento37.sudor((f+1)/FPS) if P37 else float(os.environ['SUDOR']),0,(f+1)/FPS+20)
    MAPAS.clear(); out=[]; t_c=time.time()
    if CARAANIM: cara_en((f+1)/FPS+float(os.environ.get('GANI_T0','0')))
    vnow=[view_now(v0,f) for v0 in views] if PERFRAME else views
    for v in vnow:
        ac,aw,tr=pelo_en(v)
        hc=ac/np.maximum(aw,1e-6)[...,None]; cov=1-tr
        # cara, fondo y pelo se juntan al doble de resolucion. En el borde de la cabeza (frente contra el pelo de atras) cada pixel lleva las dos cosas:
        # lo de adelante (piel + pelo) y lo de atras (pelo + fondo), cada una completada desde sus vecinos y mezcladas segun cuanto tapa la cabeza (cub)
        hc=prev4.aces(hc*C40.EXPO)**(1/2.2); ce=(v['zb']>-1e8); gr=lambda a:cv2.resize(a,(v['W'],v['W']),interpolation=cv2.INTER_LINEAR)
        m1=(cv2.resize(ce.astype(np.float32),(PW,PW),interpolation=cv2.INTER_AREA)>0.99).astype(np.float32)
        def completar(a,ok,s_):                                         # a donde ok; lo demas, el promedio de los vecinos con ok
            w_=cv2.GaussianBlur(ok,(0,0),s_); return np.where((ok>0)[...,None],a,cv2.GaussianBlur(a*ok[...,None],(0,0),s_)/np.maximum(w_,1e-5)[...,None]).astype(np.float32)
        t3=tr[...,None]
        if v.get('fondo') is None: im=gr(v['face'])*t3+hc*(1-t3)
        else:
            cu=v['cub']; cuf=ce.astype(np.float32); den=gr(completar(v['face'],m1,1.2))*t3+hc*(1-t3); afu=gr(v['fondo'])*t3+hc*(1-t3)
            im=completar(den,cuf,1.0)*cu[...,None]+completar(afu,1-cuf,1.0)*(1-cu)[...,None]
        img=cv2.resize(im.astype(np.float32),(PW,PW),interpolation=cv2.INTER_AREA); out.append((np.clip(img if C40.CLIMA else C40.camara(img,PW),0,1)*255+0.5).astype(np.uint8))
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
    d.text((12,PW-26),'Vista previa mia (no es captura del juego). '+('La cabeza se mueve como en el gani; la camara la sigue (suave) y el sol queda fijo.' if CAMSIGUE else 'Camara y luz siguen a la cabeza: se ve cuanto se mueve el pelo respecto de ella.'),fill=(230,230,230),font=F2)
    fr.save(tmp+'/%04d.tmp.jpg'%f,quality=92); os.replace(tmp+'/%04d.tmp.jpg'%f,tmp+'/%04d.jpg'%f)
    print('cuadro',f,NF,'%.0f s'%(time.time()-t_c),flush=True)
if _cn>1 or any(not os.path.exists(tmp+'/%04d.jpg'%f) for f in range(NF)): sys.exit(0)   # faltan cuadros de otros procesos
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS),'-i',tmp+'/%04d.jpg','-vf','tpad=stop_mode=clone:stop_duration=0.6','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV],check=True)
# lento: la misma toma a un cuarto de velocidad (para ver el rebote de las puntas)
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS/4),'-i',tmp+'/%04d.jpg','-r','30','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV.replace('.mp4','_lento.mp4')],check=True)
print(OUTV)
