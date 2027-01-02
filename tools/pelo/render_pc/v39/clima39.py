# (21/12 noche, Agustin: "sudor, cambios de luz", "lluvia, con luz volumetrica") TIMELAPSE DE LUZ Y CLIMA v38, y prueba de 8 luces, con el PELO v36 (fisica35_video.py) y la piel v38 (vista previa, render mio, NO es el juego).
#   clima39.py tiempo salida_dir PW N [parte] [total]   -> cuadros clave cl_0000.jpg (frente | perfil)
#   clima39.py luces  salida_dir PW 8 [parte] [total]   -> cl_0000..0007.jpg, una por luz (LUCES)
#   clima39.py armar salida_dir N salida.mp4     -> video de 60 s: funde los cuadros clave y dibuja encima la lluvia que cae
# Etapas: dia seco / sudor / nube / atardecer con luz volumetrica / lluvia / noche con reflector y lluvia que para.
import sys, os, time, subprocess, numpy as np, cv2
AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,AQUI)
SEG=60.0; I=lambda t,x,y: float(np.interp(t,x,y))
def guion(t):
    """todo lo que cambia, en funcion del segundo del video"""
    d=dict(az=I(t,[0,14,28,36,44,46,60],[-120,-10,75,125,196,196,196]) if t<45.9 else I(t,[45.9,60],[-60,50]), el=I(t,[0,8,16,28,36,44],[10,48,60,40,16,7]) if t<45.9 else 38.0)
    d['sudor']=I(t,[8,24,46,48],[0,1,1,0.6]); d['lluvia']=I(t,[43,48,55,60],[0,1,1,0.55]); d['nube']=max(I(t,[22,24,27,29],[0,1,1,0]),I(t,[42,45],[0,1]) if t<45.9 else 0)
    d['noche']=0.0 if t<45.9 else 1.0; d['vol']=I(t,[29,34,41,44,45.9,48],[0,1,1,0.4,0.4,0.9]); d['cae']=I(t,[43,46,56,59.5],[0,1,1,0])
    d['txt']='dia, piel seca' if t<8 else 'aparece el sudor' if t<22 else 'pasa una nube' if t<29 else 'atardecer, luz volumetrica' if t<43 else 'empieza a llover' if t<45.9 else 'noche con reflector y lluvia' if t<56 else 'para de llover: queda mojado'
    return d
#        nombre                      az   el  nube noche lluvia sudor
LUCES=[('mediodia de frente',15,58,0,0,0,0.0),('sol bajo de costado',80,14,0,0,0,0.0),('contraluz',168,22,0,0,0,0.0),('atardecer',-50,8,0,0,0,0.3),('nublado',20,50,1,0,0,0.0),
       ('noche con focos',-45,38,0,1,0,0.4),('reflector de arriba',10,80,0,1,0,0.0),('lluvia, mojado',35,35,0.7,0,1,0.5)]
if 'FAZ' in os.environ: LUCES[0]=('',float(os.environ['FAZ']),float(os.environ.get('FEL','24')),float(os.environ.get('FNB','0')),0,0,float(os.environ.get('FSU','0')))      # una toma con la pose y el sol de una foto (FAZ, FEL, FY, FP)
if sys.argv[1]=='armar':
    o,N,out=sys.argv[2],int(sys.argv[3]),sys.argv[4]; fps=30; seg=float(os.environ.get('SEG_V',SEG)); nf=int(seg*fps); a=cv2.imread(o+'/cl_0000.jpg'); H,W=a.shape[:2]; rg=np.random.default_rng(2)
    ns=520; X=rg.random(ns)*1.2-0.1; Y0=rg.random(ns); Zp=rg.uniform(0.35,1,ns); ff=os.environ.get('FFMPEG','ffmpeg')
    p=subprocess.Popen([ff,'-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s','%dx%d'%(W,H),'-r',str(fps),'-i','-','-c:v','libx264','-crf','17','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE); ca={}
    def cu(i):
        if i not in ca:
            for k in [k for k in ca if k<i-1]: del ca[k]
            ca[i]=cv2.imread(o+'/cl_%04d.jpg'%i); assert ca[i] is not None,i
        return ca[i]
    for f in range(nf):
        t=f/max(nf-1,1)*SEG; x=t/SEG*(N-1); i=min(int(x),N-2) if N>1 else 0; w=x-i; ta,tb=i/(N-1)*SEG,(i+1)/(N-1)*SEG
        if ta<45.9<=tb: w=float(t>=45.9)                                             # el paso a la noche es un corte, no un fundido
        im=cv2.addWeighted(cu(i),1-w,cu(i+1),w,0); g=guion(t)
        if g['cae']>0.01:
            cap=np.zeros((H,W),np.uint8); pw=W//2; n=int(ns*g['cae']); s=f/fps
            for k in range(2):
                for j in range(n):
                    z=Zp[j]; y=((Y0[j]+s*(1.6+1.9*z))%1.15-0.1)*H; xx=(X[j]*pw+0.05*y); L=H*(0.020+0.045*z); x0=k*pw+int(xx); 
                    if not k*pw<=x0<(k+1)*pw-4: continue
                    cv2.line(cap,(x0,int(y)),(min(int(x0+0.05*L),(k+1)*pw-1),int(y+L)),int(60+110*z),max(1,int(round(pw/900*(0.6+1.1*z)))),cv2.LINE_AA)
            q=cv2.GaussianBlur(cap,(0,0),0.8*pw/900).astype(np.float32)[...,None]/255*(0.55 if g['noche'] else 0.40); im=(im+(np.float32([235,228,220])-im)*q).clip(0,255).astype(np.uint8)
        p.stdin.write(im.tobytes())
    p.stdin.close(); assert p.wait()==0; print('VIDEO:',out); sys.exit()
modo,out=sys.argv[1:3]; pw=int(sys.argv[3]); N=int(sys.argv[4]); part=sys.argv[5] if len(sys.argv)>5 else '0'; tot=sys.argv[6] if len(sys.argv)>6 else '1'; os.makedirs(out,exist_ok=True); E=os.environ
import prev4, sudor37, pelo_luz_mov as PL, camara40 as C40; C40.CLIMA=True
def volumen(sc,v,L,fpx,pw,n=132,pasos=44):
    """luz volumetrica: el aire (bruma) entre la camara y 1.5 m detras de la cabeza se enciende donde le llega el sol y queda oscuro en la sombra
    que tira la cabeza (rayos contra la malla de verdad). Brillo por angulo: Henyey-Greenstein g 0.72 (mirando hacia la luz enciende mas)."""
    R=prev4.rotm(v['yaw'],v['pitch']); C=np.array([0,v['cy'],v['cz']]); cam=C+0.6*R[2]; k=fpx/pw; ejx=prev4.nz(np.cross([0,1.0,0],L)); g=(np.arange(n)+0.5)/n-0.5; dx,dy=np.meshgrid(g/k,-g/k); d=prev4.nz(np.stack([dx,dy,-np.ones_like(dx)],-1)@R).reshape(-1,3)
    o=np.repeat(cam[None],len(d),0); hit=np.full(len(d),1.9); lo,ir,_=sc.gr.intersects_location(o,d,multiple_hits=False); hit[ir]=np.linalg.norm(lo-cam,axis=1); ds=1.9/pasos; S=np.zeros(len(d),np.float32); j=np.random.default_rng(6).random(len(d))
    for i in range(pasos):
        s=(i+j)*ds; m=np.nonzero(s<hit)[0]
        if len(m): S[m]+=(~sc.gr.intersects_any(o[m]+d[m]*s[m,None],np.repeat(L[None],len(m),0)))*np.exp(-0.5*s[m])*ds*np.where(s[m]>0.80,0.05+2.1*(0.5+0.5*np.sin((o[m]+d[m]*s[m,None])@ejx*2*np.pi/0.16))**2,1.0)      # detras de la cabeza la luz entra entre las vigas del techo: rayos
    co=d@L; ph=(1-0.72**2)/(1+0.72**2-2*0.72*co)**1.5/(4*np.pi); return cv2.resize(cv2.GaussianBlur((S*(ph+0.11)).reshape(n,n).astype(np.float32),(0,0),1.5),(pw,pw),interpolation=cv2.INTER_CUBIC).clip(0,None)
# El pelo, la barba y las cejas nuevas solo existen en fisica35_video.py: se usa ESE dibujo con la cabeza quieta (hebras en reposo) y aca se cambia, en cada
# cuadro, el cielo, el sol, la exposicion, el sudor y la lluvia. Cada cambio de texto se verifica: si fisica35_video.py cambia, avisa en vez de dibujar mal.
s=open(os.path.join(AQUI,'fisica35_video.py')).read()
def r(a,b):
    global s
    assert s.count(a)==1,('fisica35_video.py cambio: ',s.count(a),a[:80]); s=s.replace(a,b)
a=s.index("VW=[('tres cuartos'"); b=s.index("# (21/12 v33)",a); s=s[:a]+"VW=[('frente',dict(yaw=6,pitch=-5,cy=1.70,cz=0.06,fpx=1620,sunAz=20,sunEl=45)),('perfil',dict(yaw=70,pitch=-5,cy=1.70,cz=0.085,fpx=1620,sunAz=20,sunEl=45))]\n"+s[b:]
if 'FAZ' in E: a=s.index("VW=[('frente'"); b=s.index('\n',a); s=s[:a]+"VW=[('foto',dict(yaw=float(os.environ.get('FY','-62')),pitch=float(os.environ.get('FP','4')),cy=float(os.environ.get('FCY','1.70')),cz=0.05,fpx=float(os.environ.get('FPX','1500')),sunAz=30,sunEl=25))]"+s[b:]
a=s.index("FR=np.load(SIM+'/frames.npy'"); b=s.index("FPS=30",a); s=s[:a]+"HD=None; _q=np.load(STR)['sid']; _q=np.diff(np.r_[np.flatnonzero(np.r_[True,np.diff(_q)!=0]),len(_q)])//2; NF,Ns,M=N_,len(_q),int(_q.max()); "+s[b:]
r("XF=np.asarray(FR[f],np.float64)","XF=MOJAR_(XR,VAL)"); r("aces(hc*C40.EXPO)","aces(hc*v['kw']['expo'])")
r("interpolation=cv2.INTER_AREA); out.append((np.clip(img if C40","interpolation=cv2.INTER_AREA); img=POST_(v,img,_kl); out.append((np.clip(img if C40")
a=s.index("    vnow=[view_now(v0,f)"); b=s.index("\n",s.index("img=POST_(v,img,_kl)"))+1; s=s[:a]+"    for _kl in range(LUCES_DE_(f)):\n        GUION_(f,globals(),_kl); out=[]\n"+''.join('    '+l+'\n' for l in s[a:b].split('\n')[:-1])+s[b:]      # de noche, una pasada por foco
a=s.index("    d.text((12,10),'%.2f s"); b=s.index("    fr.save(tmp+",a); s=s[:a]+"    ROTULO_(f,d,F1,F2)\n"+s[b:]; s=s.replace("tmp=SIM+'/fr'","tmp=SIM").replace("tmp+'/%04d","tmp+'/cl_%04d"); s=s[:s.index("if _cn>1 or any(")]
C0={k:getattr(prev4,k).copy() for k in ('SKYZ','SKYH','GRASS','STANDS')}; SOL=[3.3]; Q={}; MO=sudor37.Mojado(os.path.join(AQUI,'mojado_messi.npz')); _cs=PL.color_sol; PL.color_sol=lambda L,sun=None: _cs(L,SOL[0]); TMP={}
def estado(i):
    if modo=='luces': nm,az,el,nb,no,mj,su=LUCES[i]; return dict(txt=nm,az=az,el=el,nube=nb,noche=no,lluvia=mj,sudor=su,vol=0.0,t=20.0)
    t=i/max(N-1,1)*SEG; return dict(guion(t),t=t)
# (hilo mg7osx, luces36.py) DE NOCHE un estadio ilumina desde varias torres: un solo foco dejaba media cara negra. Se dibuja una vez por foco en luz lineal
# (sin la curva de la pelicula) y se suma. az relativo al foco principal, altura, fuerza. El cielo, el fondo y el rebote van solo en el primero.
FOCOS=[(0,None,0.80),(88,34,0.42),(192,30,0.75)]; ESC=6.0; _ac=prev4.aces; SUMA={}
def LUCES_DE_(i): return len(FOCOS) if estado(i)['noche'] and E.get('FOCOS','1')=='1' else 1
# (21/12, Agustin: "como se veria con lluvia"; en la prueba de 8 luces la cara estaba mojada y el pelo seco) PELO MOJADO: el agua pega los pelos vecinos en
# mechones que terminan en punta, los baja contra el cuero, los oscurece (menos reflejo entre pelo y aire) y los deja lisos (brillo angosto y fuerte).
def _grupos(X0,paso):
    """a que mechon va cada pelo: semillas separadas 'paso' (m) en la raiz; el mechon sigue al pelo mas cercano a la semilla"""
    from scipy.spatial import cKDTree
    c=X0[:,0]; _,q=np.unique(np.round(c/paso+np.random.default_rng(4).normal(0,0.35,c.shape)).astype(int),axis=0,return_index=True); return q[cKDTree(c[q]).query(c)[1]]
def _juntar(X,nn,G,K,h):
    """X [N,M,3], nn nodos validos, G pelo guia de cada uno, K cuanto se junta en la punta, h cuanto se aplasta"""
    X=np.asarray(X,np.float64); M=X.shape[1]; n1=np.maximum(nn-1,1)[:,None]; f=np.minimum(np.arange(M)[None]/n1,1.0); ng=np.maximum(nn[G]-1,1)[:,None]; u=f*ng; j=np.minimum(u.astype(int),ng-1); t=(u-j)[...,None]
    Xg=X[G]; ii=np.arange(len(X))[:,None]; guia=Xg[ii,j]*(1-t)+Xg[ii,np.minimum(j+1,M-1)]*t; w=(K*np.clip(f/0.85,0,1)**0.7)[...,None]; Y=X*(1-w)+guia*w
    if h>0: r0=X[:,:1]; n_=r0-np.array([0,1.72,0.02]); n_/=np.linalg.norm(n_,axis=-1,keepdims=True); al=((Y-r0)*n_).sum(-1,keepdims=True); Y=Y-n_*np.maximum(al,0)*h
    return Y
def MOJAR_(XR,VAL):
    mj=Q['q']['lluvia'] if Q else 0
    if mj<0.02: return XR.copy()
    nn=VAL.sum(1).astype(int)
    if 'G' not in TMP: TMP['G']=_grupos(XR,float(E.get('MECHON_AGUA','6.0'))*1e-3)
    return _juntar(XR,nn,TMP['G'],0.80*mj,0.45*mj)
def _barba_mojada(R,mj):
    """barba, cejas y nuca: mechoncitos cortos, mas oscuros y con brillo"""
    if 'X0' not in R.__dict__: R.X0=R.X; R.SA0=R.SA; R.ro0=R.rough; R.br0=R.brillo; R.GM=_grupos(R.X0(),2.2e-3)
    R.SA=R.SA0*(1+0.55*mj); R.rough=R.ro0*(1-0.45*mj); R.brillo=R.br0*(1+0.35*mj)
    R.X=R.X0 if mj<0.02 else (lambda: _juntar(R.X0(),R.nn,R.GM,0.62*mj,0.0).astype(np.float32))
def GUION_(i,g,kl=0):
    if not TMP:                                           # lo que se mide una sola vez, con luz de dia (de noche no hay luz para medir)
        TMP.update(sac=g['SAC'],hr=float(E.get('HROUGH','0.42'))); L0=g['views'][0]['L']; g['preparar_luz'](L0)
        for R_ in (g['RF'],g['RP']): R_.RB=PL.Rebote(R_.X().reshape(-1,3).astype(np.float64),R_.nor.reshape(-1,3),L0,g['scL'],None,NM=5000)
    q=Q['q']=estado(i); az,el,nb,no,mj=q['az'],q['el'],q['nube'],q['noche'],q['lluvia']; sc=g['sc']; gr=np.float32([0.42,0.45,0.50])
    for k in ('SKYZ','SKYH'): c=C0[k]*(1-nb)+gr*0.9*nb; setattr(prev4,k,(c*(1-no)+np.float32([0.095,0.103,0.125])*no).astype(np.float32))
    prev4.STANDS=(C0['STANDS']*(1-0.86*no)).astype(np.float32); prev4.GRASS=(C0['GRASS']*(1-0.70*no)).astype(np.float32); sc.fondok=1-0.70*no; SOL[0]=3.3*(1-0.90*nb)*(1-no)+2.9*no
    nl=LUCES_DE_(i); prev4.aces=_ac if nl==1 else (lambda x: np.clip(np.asarray(x)/ESC,0,1))
    if nl>1:
        da,e2,w=FOCOS[kl]; az+=da; el=e2 or el; SOL[0]*=w
        if kl: sc.fondok=0.0; [setattr(prev4,k,(getattr(prev4,k)*0.02).astype(np.float32)) for k in ('SKYZ','SKYH','STANDS')]
    TMP['nl']=nl
    if not no:                                              # (22/12) el aire apaga el sol bajo; tribuna y cielo iluminan mas la sombra
        q['atm']=C40.atm(el); SOL[0]*=q['atm']
        for k in ('SKYZ','SKYH','STANDS'): setattr(prev4,k,(getattr(prev4,k)*C40.CIELOK).astype(np.float32))
    if float(E.get('ESTUDIO','0'))>0:                         # (22/12, videos de ejemplo de Agustin) luz de estudio: una sola luz blanda de costado y fondo negro, para comparar igual con igual
        for k in ('SKYZ','SKYH','STANDS','GRASS'): setattr(prev4,k,(getattr(prev4,k).mean()*np.float32([1,1,1.04])*float(E['ESTUDIO'])).astype(np.float32))
        sc.fondok=0.10
    if 'ENT' not in TMP: TMP['ENT']=C40.Entrecerrar(sc,g['FILL'])
    if kl==0:                                               # con sol de frente se entrecierran los ojos (en todas las fotos al sol lo hace); de noche, nublado o contraluz casi nada
        fr=float(np.clip(0.35+0.75*np.cos(np.radians(q['az']))*np.cos(np.radians(q['el'])),0,1)) if abs(q['az'])<110 else 0.0; TMP['ENT'](sc,float(E['ENTRE']) if 'ENTRE' in E else fr*(1-0.85*nb)*(1-0.7*no)+0.12,g['preparar_escena'])
    if q['sudor']>0 or mj>0: MO.poner(sc,q['sudor'],mj,q['t'])
    else: sc.swF=sc.swH=sc.swT=None
    _barba_mojada(g['RF'],mj); E['HROUGH']='%.3f'%(TMP['hr']*(1-0.42*mj)); g['SAC']=TMP['sac']*(1+0.75*mj)                     # pelo mojado: mas oscuro y mas liso
    for v in g['views']:
        kw=v['kw']; back=max(0.0,np.cos(np.radians(q['az']-(kw['yaw']+180)))); kw.update(sunAz=az,sunEl=el,sun=SOL[0],expo=0.42+0.04*back*(1-no)+0.20*(1-min(q['el'],40)/40)+0.40*nb*(1-no)+0.12*no); kw['expo']*=C40.expo(q.get('atm',1.0)); kw['expo']*=C40.medir(sc,kw['yaw'],kw['pitch'],az,el,q.get('atm',1.0)*(1-0.9*nb)) if not no and nb<0.5 else 1.0; v['Lw']=v['L']=g['sunL'](kw)
        v['bg']=prev4.render(sc,W=pw,H=pw,ss=1,**dict(kw,cy=kw['cy']+500.0)).astype(np.float32)/255
    TMP['sc']=sc
def POST_(v,img,kl=0):
    q=Q['q']; img=volumetrica(v,img,q)
    if TMP['nl']==1: return C40.camara(img,pw)
    S_=SUMA[v['nm']]=(0 if kl==0 else SUMA[v['nm']])+np.clip(img,0,1).astype(np.float32)**2.2*ESC; return C40.camara(_ac(S_)**(1/2.2),pw)
def volumetrica(v,img,q):
    if q['vol']<=0.01: return img
    kw=v['kw']; el=q['el']; warm=np.float32([1,.98,.95]) if q['noche'] else np.float32([1,.80,.56])+(np.float32([1,.97,.92])-np.float32([1,.80,.56]))*min(el/45,1)
    h=volumen(TMP['sc'],kw,v['L'],kw['fpx'],pw)[...,None]*warm*q['vol']*(1-0.8*q['nube'])*float(E.get('BRUMA','1.25')); a=1-np.exp(-h)
    if TMP['nl']>1: return np.clip((np.clip(img,0,1)**2.2*ESC*(1-a)+a*0.55*min(SOL[0]/2.9,1))/ESC,0,1)**(1/2.2)          # en luz lineal: la bruma de cada foco se suma
    return 1-(1-img)*(1-a)
def ROTULO_(i,d,F1,F2):
    q=Q['q']; d.text((12,8),q['txt'],fill=(255,235,120),font=F1); d.text((12,pw-24),'Vista previa mia, no es captura del juego. Pelo quieto.  sudor %d %%  lluvia %d %%'%(100*q['sudor'],100*q['lluvia']),fill=(230,230,230),font=F2)
E['PW']=str(pw); E['CERCA']='0'; E['CUADROS']=part+'/'+tot
for k in ('VISTAS','HEAD_GANI','PRUEBA37','SUDOR','CARAFIJA'): E.pop(k,None)
sys.argv=['x',out,out+'/x.mp4']; exec(compile(s,'fisica35_video.py','exec'),{'__name__':'clima','__file__':os.path.join(AQUI,'fisica35_video.py'),'N_':N,'GUION_':GUION_,'LUCES_DE_':LUCES_DE_,'POST_':POST_,'MOJAR_':MOJAR_,'ROTULO_':ROTULO_})
