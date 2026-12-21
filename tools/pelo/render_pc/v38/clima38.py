# (21/12 noche, Agustin: "sudor, cambios de luz", "lluvia, con luz volumetrica") TIMELAPSE DE LUZ Y CLIMA v38, y prueba de 8 luces, con el PELO v36 (fisica35_video.py) y la piel v38 (vista previa, render mio, NO es el juego).
#   clima38.py tiempo salida_dir PW N [parte] [total]   -> cuadros clave cl_0000.jpg (frente | perfil)
#   clima38.py luces  salida_dir PW 8 [parte] [total]   -> cl_0000..0007.jpg, una por luz (LUCES)
#   clima38.py armar salida_dir N salida.mp4     -> video de 60 s: funde los cuadros clave y dibuja encima la lluvia que cae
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
import prev4, sudor37, pelo_luz_mov as PL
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
a=s.index("FR=np.load(SIM+'/frames.npy'"); b=s.index("FPS=30",a); s=s[:a]+"HD=None; _q=np.load(STR)['sid']; _q=np.diff(np.r_[np.flatnonzero(np.r_[True,np.diff(_q)!=0]),len(_q)])//2; NF,Ns,M=N_,len(_q),int(_q.max()); "+s[b:]
r("XF=np.asarray(FR[f],np.float64)","XF=XR.copy()"); r("    vnow=[view_now(v0,f)","    GUION_(f,globals())\n    vnow=[view_now(v0,f)"); r("aces(hc*0.42)","aces(hc*v['kw']['expo'])")
r("interpolation=cv2.INTER_AREA); out.append((np.clip(img,0,1)","interpolation=cv2.INTER_AREA); img=POST_(v,img); out.append((np.clip(img,0,1)")
a=s.index("    d.text((12,10),'%.2f s"); b=s.index("    fr.save(tmp+",a); s=s[:a]+"    ROTULO_(f,d,F1,F2)\n"+s[b:]; s=s.replace("tmp=SIM+'/fr'","tmp=SIM").replace("tmp+'/%04d","tmp+'/cl_%04d"); s=s[:s.index("if _cn>1 or any(")]
C0={k:getattr(prev4,k).copy() for k in ('SKYZ','SKYH','GRASS','STANDS')}; SOL=[3.3]; Q={}; MO=sudor37.Mojado(os.path.join(AQUI,'mojado_messi.npz')); _cs=PL.color_sol; PL.color_sol=lambda L,sun=None: _cs(L,SOL[0]); TMP={}
def estado(i):
    if modo=='luces': nm,az,el,nb,no,mj,su=LUCES[i]; return dict(txt=nm,az=az,el=el,nube=nb,noche=no,lluvia=mj,sudor=su,vol=0.0,t=20.0)
    t=i/max(N-1,1)*SEG; return dict(guion(t),t=t)
def GUION_(i,g):
    if not TMP:                                           # lo que se mide una sola vez, con luz de dia (de noche no hay luz para medir)
        TMP.update(sac=g['SAC'],hr=float(E.get('HROUGH','0.42'))); L0=g['views'][0]['L']; g['preparar_luz'](L0)
        for R_ in (g['RF'],g['RP']): R_.RB=PL.Rebote(R_.X().reshape(-1,3).astype(np.float64),R_.nor.reshape(-1,3),L0,g['scL'],None,NM=5000)
    q=Q['q']=estado(i); az,el,nb,no,mj=q['az'],q['el'],q['nube'],q['noche'],q['lluvia']; sc=g['sc']; gr=np.float32([0.42,0.45,0.50])
    for k in ('SKYZ','SKYH'): c=C0[k]*(1-nb)+gr*0.9*nb; setattr(prev4,k,(c*(1-no)+np.float32([0.095,0.103,0.125])*no).astype(np.float32))
    prev4.STANDS=(C0['STANDS']*(1-0.86*no)).astype(np.float32); prev4.GRASS=(C0['GRASS']*(1-0.70*no)).astype(np.float32); sc.fondok=1-0.70*no; SOL[0]=3.3*(1-0.90*nb)*(1-no)+2.9*no
    if q['sudor']>0 or mj>0: MO.poner(sc,q['sudor'],mj,q['t'])
    else: sc.swF=sc.swH=sc.swT=None
    E['HROUGH']='%.3f'%(TMP['hr']*(1-0.25*mj)); g['SAC']=TMP['sac']*(1+0.35*mj)                     # pelo mojado: mas oscuro y mas liso
    for v in g['views']:
        kw=v['kw']; back=max(0.0,np.cos(np.radians(az-(kw['yaw']+180)))); kw.update(sunAz=az,sunEl=el,sun=SOL[0],expo=0.42+0.30*back*(1-no)+0.20*(1-min(el,40)/40)+0.40*nb*(1-no)+0.12*no); v['Lw']=v['L']=g['sunL'](kw)
        v['bg']=prev4.render(sc,W=pw,H=pw,ss=1,**dict(kw,cy=kw['cy']+500.0)).astype(np.float32)/255
    TMP['sc']=sc
def POST_(v,img):
    q=Q['q']
    if q['vol']<=0.01: return img
    kw=v['kw']; el=q['el']; warm=np.float32([1,.98,.95]) if q['noche'] else np.float32([1,.80,.56])+(np.float32([1,.97,.92])-np.float32([1,.80,.56]))*min(el/45,1)
    h=volumen(TMP['sc'],kw,v['L'],kw['fpx'],pw)[...,None]*warm*q['vol']*(1-0.8*q['nube'])*float(E.get('BRUMA','1.25')); a=1-np.exp(-h); return 1-(1-img)*(1-a)
def ROTULO_(i,d,F1,F2):
    q=Q['q']; d.text((12,8),q['txt'],fill=(255,235,120),font=F1); d.text((12,pw-24),'Vista previa mia, no es captura del juego. Pelo quieto.  sudor %d %%  lluvia %d %%'%(100*q['sudor'],100*q['lluvia']),fill=(230,230,230),font=F2)
E['PW']=str(pw); E['CERCA']='0'; E['CUADROS']=part+'/'+tot
for k in ('VISTAS','HEAD_GANI','PRUEBA37','SUDOR','CARAFIJA'): E.pop(k,None)
sys.argv=['x',out,out+'/x.mp4']; exec(compile(s,'fisica35_video.py','exec'),{'__name__':'clima','__file__':os.path.join(AQUI,'fisica35_video.py'),'N_':N,'GUION_':GUION_,'POST_':POST_,'ROTULO_':ROTULO_})
