# (21/12 q6o44g) fisica26_video.py: lo mismo con titulos de fisica26 (FASES = 't0:texto;t1:texto'), cara con la piel nueva (FACETEX, PORES).
# (20/12 noche q6o44g) VIDEO de la simulacion de fisica16.py: la cara (con barba, cejas, pestanas y nuca de fill) se dibuja UNA vez con
# prev4 (luz fisica HMOD 4); las hebras de la cabeza se dibujan en cada cuadro como lineas finas con luz simple (Kajiya-Kay + sombra de la
# piel + oclusion horneada aproximada; desde el 21/12 con hair_light2) y mezcla por cobertura con peso por profundidad. La camara y la luz siguen a la cabeza: lo que se
# mueve es el pelo respecto de la cabeza. Es para juzgar el MOVIMIENTO, no la luz.
# fisica16_video.py sim_dir salida.mp4
import sys, os, numpy as np, cv2, numba, subprocess, math
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,'/tmp/mr/scr'); sys.path.insert(0,HERE)
os.environ.setdefault('HMOD','4'); os.environ.setdefault('TT19','1'); os.environ.setdefault('HALO','0.75'); os.environ.setdefault('RBACK','0.85')
import prev4
from prev2 import rast, nz, rotm
from PIL import Image, ImageDraw, ImageFont
SIM=sys.argv[1]; OUTV=sys.argv[2]; PW=int(os.environ.get('PW','640')); SS=2
STR=os.environ.get('STR','/tmp/mr/strands_v15.npz'); FILL=os.environ.get('FILL','/tmp/mr/fill_v15.npz')
FR=np.load(SIM+'/frames.npy',mmap_mode='r'); HD=np.load(SIM+'/head.npy') if os.path.exists(SIM+'/head.npy') else None; NF,Ns,M,_=FR.shape; FPS=30
VW=[('tres cuartos',dict(yaw=-30,pitch=-6,sunAz=-40,sunEl=38,fpx=1500,cy=1.745,cz=0.02)),
    ('perfil',dict(yaw=-82,pitch=-4,sunAz=-55,sunEl=40,fpx=1350,cy=1.735,cz=0.06))]
# ---- datos de las hebras (los mismos que fisica16: color por uv2, oclusion por cuanto pelo hay por fuera)
S=dict(np.load(STR)); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]; nn=(en-st)//2
cen=(V[0::2]+V[1::2])/2; hw=np.linalg.norm(V[1::2]-V[0::2],axis=1)/2; nodeS=np.repeat(np.arange(Ns),nn); nodeJ=np.arange(len(cen))-np.repeat(st//2,nn)
HT=np.asarray(Image.open('/tmp/mr/orig/hair_parts_bsm.png').convert('RGB')).astype(np.float32)/255
u2=S['UV2'][0::2]; col=HT[np.clip((u2[:,1]*HT.shape[0]).astype(int),0,HT.shape[0]-1),np.clip((u2[:,0]*HT.shape[1]).astype(int),0,HT.shape[1]-1)]
from scipy.spatial import cKDTree
KT=cKDTree(cen); outv=nz(cen-np.array([0,1.74,0.05])); tau=np.zeros(len(cen))
for t_ in (0.002,0.005,0.009): tau+=KT.query_ball_point(cen+outv*t_,0.0018,return_length=True,workers=-1)
ao=np.exp(-tau/max(np.percentile(tau,60)/0.3,1.0))
COL=np.zeros((Ns,M,3),np.float32); COL[nodeS,nodeJ]=np.clip(col**2.2*2.2,0.02,0.98); AO=np.ones((Ns,M),np.float32); AO[nodeS,nodeJ]=ao
HW=np.zeros((Ns,M),np.float32); HW[nodeS,nodeJ]=hw; VAL=np.zeros((Ns,M),bool); VAL[nodeS,nodeJ]=True
A_=np.zeros((Ns,M),np.float32); A_[nodeS,nodeJ]=nodeJ/np.maximum(nn[nodeS]-1,1)            # 0 raiz .. 1 punta; COL como prev4: hc = albedo x 2.2
@numba.njit(cache=True)
def draw(P0,P1,Z0,Z1,C0,C1,W0,W1,zb,W,H,pas):
    # pas 0: profundidad del pelo mas cercano; pas 1: suma con peso por cercania a ese frente (mezcla por cobertura, sin orden)
    zf=np.full((H,W),-1e9,np.float32); ac=np.zeros((H,W,3),np.float32); aw=np.zeros((H,W),np.float32); tr=np.ones((H,W),np.float32)
    for ps in range(2):
        for i in range(P0.shape[0]):
            x0,y0=P0[i,0],P0[i,1]; x1,y1=P1[i,0],P1[i,1]; L=math.hypot(x1-x0,y1-y0); n=int(L*2)+1
            for k in range(n+1):
                f=k/max(n,1); x=x0+(x1-x0)*f; y=y0+(y1-y0)*f; ix=int(x); iy=int(y)
                if ix<0 or iy<0 or ix>=W or iy>=H: continue
                z=Z0[i]+(Z1[i]-Z0[i])*f
                if z<zb[iy,ix]-0.0015: continue                       # detras de la piel / la barba
                if ps==0:
                    if z>zf[iy,ix]: zf[iy,ix]=z
                else:
                    a=min(0.9,(W0[i]+(W1[i]-W0[i])*f)*0.5)               # 2 muestras por pixel: cobertura total ~ ancho en pixeles
                    w=a*math.exp(-(zf[iy,ix]-z)/0.003)
                    for c in range(3): ac[iy,ix,c]+=w*(C0[i,c]+(C1[i,c]-C0[i,c])*f)
                    aw[iy,ix]+=w; tr[iy,ix]*=1.0-a
    return ac,aw,tr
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
sc=prev4.Scene([FILL],os.environ.get('FACETEX','/tmp/mr/out/tex/face_bsm_alp.png')); own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False; sc.F,sc.K,sc.M,sc.Pv,sc.PEL,sc.KND=sc.F[kp],sc.K[kp],sc.M[kp],sc.Pv[kp],sc.PEL[kp],sc.KND[kp]; sc.own=np.ascontiguousarray(own)
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; prev4.prep(sc); sc.hmod=int(os.environ.get('VID_HMOD','5')); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1
views=[]
for nm,kw in VW:
    kw=dict(kw); fpx=kw['fpx']*PW/760; kw['fpx']=fpx; cache=SIM+'/cara_%s_%d.png'%(nm.replace(' ','_'),PW)
    if os.path.exists(cache): face=np.asarray(Image.open(cache).convert('RGB'))
    else: face=prev4.render(sc,W=PW,H=PW,**kw); Image.fromarray(face).save(cache)
    C=np.array([0,kw['cy'],kw['cz']]); R=rotm(kw['yaw'],kw['pitch']); W=PW*SS; F=sc.F
    Sp=sc.proj(R,C,0.6,fpx*SS,W,W); zb,_,_=rast(Sp[F,0],Sp[F,1],Sp[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,W,0.35)
    az=np.deg2rad(kw['sunAz']); el=np.deg2rad(kw['sunEl']); L=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
    up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); yy=np.cross(L,xx); RL=np.stack([xx,yy,L]); SW=2048; sfp=SW/0.36
    sk=sc.K!=1; Fs=F[sk]; SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=rast(SL[Fs,0],SL[Fs,1],SL[Fs,2],sc.UV[Fs,0],sc.UV[Fs,1],sc.K[sk],sc.ah,sc.af,SW,SW,0.35)
    zl=cv2.erode(zl,np.ones((3,3),np.uint8))
    # grosor de pelo hacia el sol en reposo (lo que usa hair_light2): profundidad del pelo mas cercano al sol menos la del nodo
    X0=np.asarray(FR[0],np.float64); q=(X0-C)@RL.T; lx=(q[...,0]*sfp+SW/2).astype(np.int32).clip(0,SW-1); ly=(-q[...,1]*sfp+SW/2).astype(np.int32).clip(0,SW-1)
    zh=np.full((SW,SW),-1e9,np.float32); np.maximum.at(zh,(ly.ravel(),lx.ravel()),(q[...,2]-1.0).ravel().astype(np.float32)); zh=cv2.dilate(zh,np.ones((5,5),np.uint8))
    thick=np.clip(zh[ly,lx]-(q[...,2]-1.0),0,0.05).astype(np.float32)+0.0012
    views.append(dict(nm=nm,face=face.astype(np.float32)/255,R=R,C=C,fpx=fpx*SS,W=W,zb=zb,L=L,RL=RL,sfp=sfp,SW=SW,zl=zl,cam=C+0.6*R[2],thick=thick))
    print('cara', nm, flush=True)
if os.environ.get('SOLO_CARAS'): sys.exit(0)
def proj(P,R,C,fpx,W):
    q=(P-C)@R.T; zc=0.6-q[...,2]; k=fpx/zc; return np.stack([k*q[...,0]+W/2,-k*q[...,1]+W/2],-1),-zc,k
sunc=np.array([1.0,0.95,0.86],np.float32)*3.3; amb=np.array([0.20,0.24,0.30],np.float32)*0.9; JIT=np.repeat(np.random.default_rng(9).random((Ns,1)),M,1).astype(np.float32)
tmp=SIM+'/fr'; os.makedirs(tmp,exist_ok=True)
# (21/12) CUADROS='i/N': este proceso dibuja solo los cuadros f %% N == i (varios procesos en paralelo, ver correr_video.py);
# los cuadros que ya existen se saltean (se puede cortar y seguir). El video se arma cuando estan todos.
_ci,_cn=[int(x) for x in os.environ.get('CUADROS','0/1').split('/')]
FFMPEG=os.environ.get('FFMPEG','ffmpeg')
for f in range(NF):
    if f%_cn!=_ci or os.path.exists(tmp+'/%04d.jpg'%f): continue
    X=np.asarray(FR[f],np.float64); out=[]
    for v in views:
        T=nz(np.diff(X,axis=1)); P,Z,k=proj(X,v['R'],v['C'],v['fpx'],v['W'])
        # sombra de la piel desde el sol en cada nodo
        q=(X-v['C'])@v['RL'].T; lx=(q[...,0]*v['sfp']+v['SW']/2).astype(np.int32).clip(0,v['SW']-1); ly=(-q[...,1]*v['sfp']+v['SW']/2).astype(np.int32).clip(0,v['SW']-1)
        lz=q[...,2]-1.0; vis=(lz>v['zl'][ly,lx]-0.002).astype(np.float32)
        Tn=np.concatenate([T,T[:,-1:]],1); Nn=nz(X-np.array([0,1.72,0.0])); Vn=nz(v['cam']-X)
        sunH,ambC=prev4.hair_light2(Tn,Nn,Vn,v['L'],COL,JIT,vis,v['thick'])       # la MISMA luz fisica de la vista previa de la barba
        c=(sunH*sunc+COL*amb*1.6*AO[...,None]*ambC).astype(np.float32); wpx=(HW*2*k).astype(np.float32)*(1-0.6*A_)          # ancho en pixeles (la punta mas fina)
        sg=VAL[:,1:]&VAL[:,:-1]
        P0=P[:,:-1][sg].astype(np.float32); P1=P[:,1:][sg].astype(np.float32)
        ac,aw,tr=draw(P0,P1,Z[:,:-1][sg].astype(np.float32),Z[:,1:][sg].astype(np.float32),c[:,:-1][sg],c[:,1:][sg],wpx[:,:-1][sg],wpx[:,1:][sg],v['zb'],v['W'],v['W'],0)
        hc=ac/np.maximum(aw,1e-6)[...,None]; cov=1-tr
        hc=prev4.aces(hc*0.42)**(1/2.2); hc=cv2.resize(hc*cov[...,None],(PW,PW),interpolation=cv2.INTER_AREA); cv_=cv2.resize(cov,(PW,PW),interpolation=cv2.INTER_AREA)[...,None]
        img=v['face']*(1-cv_)+hc; out.append((np.clip(img,0,1)*255+0.5).astype(np.uint8))
    fr=Image.fromarray(np.concatenate(out,1)); d=ImageDraw.Draw(fr); t=f/FPS
    if HD is not None:                                # (v30, Agustin: "el movimiento de la cabeza para ver hacia donde deberia moverse")
        vh=HD[f,:3]; ah=HD[f,3:]                      # flecha verde = hacia donde va la cabeza; naranja = hacia donde la inercia empuja el pelo (-aceleracion)
        for iv,v in enumerate(views):
            ox=iv*PW+PW-70; oy=70
            for vec,col,sc_,mx in ((vh,(90,255,120),40.0,55),(-ah,(255,170,60),4.0,55)):
                q=v['R']@vec; dx,dy=q[0]*sc_,-q[1]*sc_; L_=math.hypot(dx,dy)
                if L_>mx: dx,dy=dx*mx/L_,dy*mx/L_
                if L_>2: d.line((ox,oy,ox+dx,oy+dy),fill=col,width=3); d.ellipse((ox+dx-4,oy+dy-4,ox+dx+4,oy+dy+4),fill=col)
            d.ellipse((ox-3,oy-3,ox+3,oy+3),fill=(255,255,255))
        d.text((12,PW-50),'verde: hacia donde va la cabeza (%.1f m/s)   naranja: hacia donde la inercia empuja el pelo'%np.linalg.norm(vh),fill=(230,230,230),font=F2)
    d.text((12,10),'%.2f s  %s'%(t,phase(t)),fill=(255,255,255),font=F1)
    d.text((12,PW-26),'Vista previa mia (no es captura del juego). Camara y luz siguen a la cabeza: se ve cuanto se mueve el pelo respecto de ella.',fill=(230,230,230),font=F2)
    fr.save(tmp+'/%04d.tmp.jpg'%f,quality=92); os.replace(tmp+'/%04d.tmp.jpg'%f,tmp+'/%04d.jpg'%f)
    if f%20==0: print('cuadro',f,NF,flush=True)
if _cn>1 or any(not os.path.exists(tmp+'/%04d.jpg'%f) for f in range(NF)): sys.exit(0)   # faltan cuadros de otros procesos
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS),'-i',tmp+'/%04d.jpg','-vf','tpad=stop_mode=clone:stop_duration=0.6','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV],check=True)
# lento: la misma toma a un cuarto de velocidad (para ver el rebote de las puntas)
subprocess.run([FFMPEG,'-y','-loglevel','error','-framerate',str(FPS/4),'-i',tmp+'/%04d.jpg','-r','30','-c:v','libx264','-pix_fmt','yuv420p','-crf','19',OUTV.replace('.mp4','_lento.mp4')],check=True)
print(OUTV)
