# (21/12 noche, Agustin: "sudor, cambios de luz", "lluvia, con luz volumetrica") TIMELAPSE DE LUZ Y CLIMA v37 (vista previa, render mio, NO es el juego).
#   clima37.py salida_dir PW N [parte] [total]   -> cuadros clave cl_0000.jpg (frente | perfil)
#   clima37.py armar salida_dir N salida.mp4     -> video de 60 s: funde los cuadros clave y dibuja encima la lluvia que cae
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
import prev4, sudor37; from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]; pw=int(sys.argv[2]); N=int(sys.argv[3]); part=int(sys.argv[4]) if len(sys.argv)>4 else 0; tot=int(sys.argv[5]) if len(sys.argv)>5 else 1; os.makedirs(out,exist_ok=True); E=os.environ
def font(z):
    for p in ('C:/Windows/Fonts/arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p,z)
    return ImageFont.load_default()
F1=font(max(12,pw//26)); F2=font(max(10,pw//36))
sc=prev4.Scene([E['STR'],E['FILL']],E['FACETEX']); own=np.asarray(Image.open(E['PESR']+'/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False
for a in ('F','K','M','Pv','PEL','KND'): setattr(sc,a,getattr(sc,a)[kp])
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.own=np.ascontiguousarray(own); prev4.prep(sc); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1; sc.hmod=5
MO=sudor37.Mojado(os.path.join(AQUI,'mojado_messi.npz')); C0={k:getattr(prev4,k).copy() for k in ('SKYZ','SKYH','GRASS','STANDS')}
VIEWS=[('frente',dict(yaw=6,pitch=-5,cy=1.70,cz=0.06)),('perfil',dict(yaw=70,pitch=-5,cy=1.70,cz=0.085))]; _hr=float(E.get('HROUGH','0.42')); _kc=float(E.get('KCE','2.0'))
def volumen(v,L,fpx,n=132,pasos=44):
    """luz volumetrica: el aire (bruma) entre la camara y 1.5 m detras de la cabeza se enciende donde le llega el sol y queda oscuro en la sombra
    que tira la cabeza (rayos contra la malla de verdad). Brillo por angulo: Henyey-Greenstein g 0.72 (mirando hacia la luz enciende mas)."""
    R=prev4.rotm(v['yaw'],v['pitch']); C=np.array([0,v['cy'],v['cz']]); cam=C+0.6*R[2]; k=fpx/pw; ejx=prev4.nz(np.cross([0,1.0,0],L)); g=(np.arange(n)+0.5)/n-0.5; dx,dy=np.meshgrid(g/k,-g/k); d=prev4.nz(np.stack([dx,dy,-np.ones_like(dx)],-1)@R).reshape(-1,3)
    o=np.repeat(cam[None],len(d),0); hit=np.full(len(d),1.9); lo,ir,_=sc.gr.intersects_location(o,d,multiple_hits=False); hit[ir]=np.linalg.norm(lo-cam,axis=1); ds=1.9/pasos; S=np.zeros(len(d),np.float32); j=np.random.default_rng(6).random(len(d))
    for i in range(pasos):
        s=(i+j)*ds; m=np.nonzero(s<hit)[0]
        if len(m): S[m]+=(~sc.gr.intersects_any(o[m]+d[m]*s[m,None],np.repeat(L[None],len(m),0)))*np.exp(-0.5*s[m])*ds*np.where(s[m]>0.80,0.05+2.1*(0.5+0.5*np.sin((o[m]+d[m]*s[m,None])@ejx*2*np.pi/0.16))**2,1.0)      # detras de la cabeza la luz entra entre las vigas del techo: rayos
    co=d@L; ph=(1-0.72**2)/(1+0.72**2-2*0.72*co)**1.5/(4*np.pi); return cv2.resize(cv2.GaussianBlur((S*(ph+0.11)).reshape(n,n).astype(np.float32),(0,0),1.5),(pw,pw),interpolation=cv2.INTER_CUBIC).clip(0,None)
for i in range(N):
    f=out+'/cl_%04d'%i
    if i%tot!=part or os.path.exists(f+'.jpg'): continue
    t0=time.time(); t=i/max(N-1,1)*SEG; q=guion(t); az,el=q['az'],q['el']; nb=q['nube']; no=q['noche']; mj=q['lluvia']
    gr=np.float32([0.42,0.45,0.50])
    for k in ('SKYZ','SKYH'): c=C0[k]*(1-nb)+gr*0.9*nb; setattr(prev4,k,(c*(1-no)+np.float32([0.095,0.103,0.125])*no).astype(np.float32))
    prev4.STANDS=(C0['STANDS']*(1-0.86*no)).astype(np.float32); prev4.GRASS=(C0['GRASS']*(1-0.70*no)).astype(np.float32); sc.fondok=1-0.70*no; sol=3.3*(1-0.90*nb)*(1-no)+2.9*no
    MO.poner(sc,q['sudor'],mj,t); os.environ['HROUGH']='%.3f'%(_hr*(1-0.25*mj)); os.environ['KCE']='%.3f'%(_kc*(1+0.35*mj))           # pelo mojado: mas oscuro y mas liso
    a_,e_=np.radians(az),np.radians(el); L=np.array([np.sin(a_)*np.cos(e_),np.sin(e_),np.cos(a_)*np.cos(e_)]); fr=Image.new('RGB',(pw*2,pw)); warm=np.float32([1,.98,.95]) if no else np.float32([1,.80,.56])+(np.float32([1,.97,.92])-np.float32([1,.80,.56]))*min(el/45,1)
    for n,(nm,v) in enumerate(VIEWS):
        back=max(0.0,np.cos(np.radians(az-(v['yaw']+180)))); expo=0.42+0.30*back*(1-no)+0.20*(1-min(el,40)/40)+0.55*nb*(1-no)+0.12*no
        img=prev4.render(sc,W=pw,H=pw,sunAz=az,sunEl=el,fpx=1620*pw/760,expo=expo,sun=sol,ss=int(E.get('TL_SS','2')),**v).astype(np.float32)/255
        if q['vol']>0.01: s=volumen(v,L,1620*pw/760)[...,None]*warm*q['vol']*(1-0.8*nb)*float(E.get('BRUMA','1.25')); a=1-np.exp(-s); img=1-(1-img)*(1-a)
        im=Image.fromarray((np.clip(img,0,1)*255+.5).astype(np.uint8)); ImageDraw.Draw(im).text((10,8),nm,fill=(255,255,255),font=F1); fr.paste(im,(n*pw,0))
    dr=ImageDraw.Draw(fr); dr.text((pw+pw//4,8),q['txt'],fill=(255,235,120),font=F1); dr.text((10,pw-pw//22-6),'Vista previa mia, no es captura del juego. Pelo quieto.  sudor %d %%  lluvia %d %%'%(100*q['sudor'],100*mj),fill=(230,230,230),font=F2)
    fr.save(f+'.tmp.jpg',quality=96); os.replace(f+'.tmp.jpg',f+'.jpg'); print('cuadro %d/%d %s  %.0f s'%(i,N,q['txt'],time.time()-t0),flush=True)
