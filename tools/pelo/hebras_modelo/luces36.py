# (21/12 v36, Agustin 19:35 local: "como se veria de noche o con una luz de otra posicion y altura")
# Dibuja la cabeza quieta con varias luces. luces36.py sim_dir nombre "az,el;az,el;..." [noche]
# Guarda nombre.npy = [luces, PW, PW, 3] en luz LINEAL (antes de la curva de la pelicula), una imagen por luz: asi se suman reflectores.
# noche: cielo casi negro y tribuna apagada; el pasto y la camiseta siguen rebotando la luz de los reflectores.
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import numpy as np, prev4
sim,nom,luces=sys.argv[1:4]; noche=len(sys.argv)>4; L=[tuple(float(x) for x in l.split(',')) for l in luces.split(';')]; ESC=6.0
if noche: prev4.SKYZ=np.array([.004,.005,.009],np.float32); prev4.SKYH=np.array([.010,.012,.015],np.float32); prev4.STANDS=np.array([.045,.045,.05],np.float32)
prev4.aces=lambda x: np.clip(np.asarray(x)/0.42/ESC,0,1)                # sin curva: lineal / ESC (el gamma del guardado deja buena precision en lo oscuro)
PW_=int(os.environ.get('PW','640')); YAW=float(os.environ.get('YAW','-30')); s=open(H+'/fisica35_video.py').read(); a=s.index("VW=[('tres cuartos'"); b=s.index("# (21/12 v33)",a)
CAM=dict(pitch=-6,fpx=1500,cy=1.725,cz=0.02); CAM.update({k:float(v) for k,v in (x.split('=') for x in os.environ.get('CAM','').split(',') if x)})
s=s[:a]+"VW=[('luz%d'%i,dict(yaw=YAW_,sunAz=az,sunEl=el,**CAM_)) for i,(az,el) in enumerate(LUCES_)]\n"+s[b:]
def fondo_noche(i,n=PW_):                                                # tribuna oscura con luces fuera de foco; va en una sola de las luces (despues se suman)
    import cv2; im=np.zeros((n,n,3),np.float32)
    if i: return im
    g=np.random.default_rng(8); y=np.linspace(0,1,n)[:,None,None]; im+=np.where(y<.40,np.array([.004,.006,.012]),np.where(y<.70,np.array([.016,.018,.026]),np.array([.018,.060,.014]))).astype(np.float32); im=cv2.GaussianBlur(im,(0,0),n/40)
    B=np.zeros_like(im)
    for _ in range(170):                                                # celulares y pasillos de la tribuna
        c=np.array([1,.93,.8])*g.uniform(.02,.12) if g.random()<.7 else np.array([.6,.75,1])*g.uniform(.02,.1); d=np.zeros((n,n),np.uint8); cv2.circle(d,(int(g.uniform(0,n)),int(g.uniform(.40,.68)*n)),int(n*g.uniform(.006,.016)),255,-1,cv2.LINE_AA); B+=d[...,None]/255*c.astype(np.float32)
    for cx,cy in ((.10,.15),(.90,.12)):                                 # dos torres
        for ix in range(5):
            for iy in range(3): d=np.zeros((n,n),np.uint8); cv2.circle(d,(int((cx+(ix-2)*.026)*n),int((cy+(iy-1)*.030)*n)),int(n*.015),255,-1,cv2.LINE_AA); B+=d[...,None]/255*np.array([2.2,2.4,2.7],np.float32)
    im+=cv2.GaussianBlur(B,(0,0),n/500)+cv2.GaussianBlur(B,(0,0),n/14)*.35
    return np.clip(im/ESC,0,1)**(1/2.2)
if noche: s=s.replace("v['bg']=prev4.render(sc,W=PW,H=PW,ss=1,**_bk).astype(np.float32)/255","v['bg']=FONDO_(int(v['nm'][3:]))"); assert 'FONDO_' in s
if os.environ.get('GESTO_FIJO'):                                           # (22/12, Agustin: "proba con el gesto fuerte") cara quieta con un gesto: GESTO_FIJO=clip.gani, GESTO_PESO (1); los parpados quedan abiertos
    b_="    MAPAS.clear(); out=[]; t_c=time.time()\n"; assert s.count(b_)==1
    s=s.replace(b_,b_+"    import cara_pose as CP; sc.V=CP.Deform(sc.V,[FILL])([(CP.Clip(os.environ['GESTO_FIJO']),0,float(os.environ.get('GESTO_PESO','1')),0.0)]); preparar_escena(); sc._hao=(None,)\n")
os.environ['CERCA']='0'; os.environ.pop('VISTAS',None); # MACRO=n: cada pelo se dibuja como n lineas una al lado de la otra (de muy cerca un pelo mide varios pixeles)
MA=int(os.environ.get('MACRO','1'))
if MA>1:
    import pelo_luz_mov as PL; _d=PL.dibujar
    def dib(P0,P1,Z0,Z1,C0,C1,W0,W1,zb,W,H_):
        e=P1-P0; m=np.stack([-e[:,1],e[:,0]],1)/np.maximum(np.linalg.norm(e,axis=1),1e-6)[:,None]; k=(np.arange(MA)+.5)/MA-.5
        q=lambda A,w:np.concatenate([A+m*(w*x)[:,None] for x in k]).astype(np.float32); r=lambda a:np.concatenate([a]*MA)
        return _d(q(P0,W0),q(P1,W1),r(Z0),r(Z1),r(C0),r(C1),r(W0)/MA,r(W1)/MA,zb,W,H_)
    PL.dibujar=dib
sys.argv=['x',sim,sim+'/x.mp4']; G={'__name__':'luces','__file__':H+'/fisica35_video.py','LUCES_':L,'YAW_':YAW,'CAM_':CAM,'FONDO_':fondo_noche}
try: exec(compile(s,'fisica35_video.py','exec'),G)
except SystemExit: pass
np.save(nom,np.stack([(o.astype(np.float32)/255)**2.2*ESC for o in G['out']])); print('listo',nom)
