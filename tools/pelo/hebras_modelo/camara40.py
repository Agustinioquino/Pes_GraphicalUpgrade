# (22/12 q6o44g, Agustin 23:58 local: "nos falta mucho para el fotorealismo") Lo que comparten las fotos sueltas (clima39.py) y los videos (fisica35_video.py),
# medido contra fotos reales de Messi (/mnt/project-files/pelo/referencias_luz_20261222): VISTA PREVIA, no toca el juego.
#   atm(el)     cuanto sol llega segun su altura: el aire apaga el sol bajo y el cielo no, por eso en la foto con sol a 20 grados la sombra no es negra
#   camara(im)  el lente (halo leve, nitidez real), la curva y el grano de una foto. CAMARA=0 lo apaga
#   Entrecerrar gesto de mirar con sol: parpados a medias (clip de parpadeo del juego) y arrugas de profundidad del mod (entrecejo y costado del ojo)
import os, numpy as np, cv2
E=os.environ; CLIMA=False; SOL=3.3; EXPO=0.42; CIELOK=float(E.get('CIELOK','1.35'))
def _ma(h): h=max(float(h),1.0); return 1/(np.sin(np.radians(h))+0.50572*(h+6.07995)**-1.6364)      # masa de aire (Kasten y Young 1989)
def atm(el): return float(np.exp(-0.25*(_ma(el)-1.15))) if E.get('SOLATM','1')=='1' else 1.0        # 0.25: aire claro en el verde; 1.15 = sol a 60 grados
def expo(a): return a**-float(E.get('EXPOATM','0.8'))                                                # la camara abre cuando hay menos sol
def medir(sc,yaw,pitch,az,el,a):
    """fotometro: cuanta de la cara que ve la camara esta al sol. Con el sol atras el fotografo abre para la cara (en la foto con sol a 21 grados de atras la mejilla en sombra mide L 55)"""
    if E.get('FOTOMETRO','1')!='1': return 1.0
    n=np.asarray(sc.N)[:20000]; P=np.asarray(sc.V)[:len(n)]; y,p=np.radians(yaw),np.radians(pitch); v=np.array([np.sin(y)*np.cos(p),-np.sin(p),np.cos(y)*np.cos(p)]); z,e=np.radians(az),np.radians(el); L=np.array([np.sin(z)*np.cos(e),np.sin(e),np.cos(z)*np.cos(e)])
    k=(n@v>0.35)&(P[:,1]>1.62)&(P[:,1]<1.77)&(P[:,2]>0.03); lit=float(np.clip(n[k]@L,0,None).mean()) if k.any() else 0.4
    return float(np.clip((0.36/(0.70*lit*a+0.13))**0.5,0.92,1.7))
def camara(im,pw):
    if E.get('CAMARA','1')!='1': return im
    im=np.clip(im,0,1).astype(np.float32); k=pw/900; l=im**2.2; w=np.clip((l.max(-1,keepdims=True)-0.55)/0.45,0,1)
    l=l*0.965+0.035*cv2.GaussianBlur(l,(0,0),9*k)+0.06*cv2.GaussianBlur(l*w,(0,0),3.5*k); l=cv2.GaussianBlur(l,(0,0),max(float(E.get('LENTE','0.40'))*k,0.35)); im=np.clip(l,0,1)**(1/2.2)
    im=im+(im*im*(3-2*im)-im)*float(E.get('CONTRASTE','0.22'))
    rg=np.random.default_rng(3); g=cv2.GaussianBlur(rg.standard_normal(im.shape[:2]).astype(np.float32),(0,0),0.65); g/=g.std(); c=cv2.GaussianBlur(rg.standard_normal(im.shape).astype(np.float32),(0,0),1.3); c/=c.std()      # el grano es FIJO: en video no titila
    return np.clip(im+(g[...,None]*0.010+c*0.0045)*float(E.get('GRANO','0.45'))*(0.55+0.9*np.sqrt(np.clip(im*(1-im)*4,0,1))),0,1)
ARRU=[float(x) for x in E.get('ARRU','0.1,1.0,0.6,0.2,0.1,0.15,0,0.05').split(',')]
def arrugas(en): return [[x*en for x in ARRU[:4]],[x*en for x in ARRU[4:]]]
class Entrecerrar:
    def __init__(s,sc,fill):
        import cara_pose as CP; s.DEF=CP.Deform(sc.V,[fill]); s.CB=CP.Clip(CP.BLINK); cj=lambda q:np.array([-q[0],-q[1],-q[2],q[3]]); s.en=0.0; s.V0=sc.V.copy()
        for n_,(R_,P_) in s.CB.TR.items():
            if R_: k0=R_[0][1]; R_[:]=[(f_,CP.qmul(cj(q_),k0) if 'eyelid' in n_ else CP.qmul(cj(k0),q_)) for f_,q_ in R_]
            if P_: p0_=P_[0][1]; P_[:]=[(f_,q_-p0_) for f_,q_ in P_]
    def __call__(s,sc,en,preparar):
        if abs(en-s.en)<0.02: return
        s.en=en; sc.V=s.DEF([(s.CB,4.0,en*0.35)]) if en>0.02 else s.V0.copy(); preparar(); sc._hao=(None,); sc.wrW=arrugas(en) if en>0.02 else None
