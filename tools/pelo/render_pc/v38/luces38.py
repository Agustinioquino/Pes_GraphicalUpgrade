# PRUEBA DE LUCES v38 (vista previa, render mio, NO es el juego). Agustin 21/12 20:05: "busca fotorealismo y que en varios tipos de luz se vea bien".
#   luces38.py carpeta_codigo salida N,N,...   -> salida_<vista>_<n>.png por cada luz pedida (0..7). PW, VISTAS (cara,perfil)
import sys, os, time, numpy as np
AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,AQUI); sys.path.insert(0,sys.argv[1])
import prev4, sudor37; from PIL import Image
E=os.environ; out=sys.argv[2]; pw=int(E.get('PW','900'))
#        nombre                      az   el  nube noche lluvia sudor
LUCES=[('mediodia de frente',        15,  58, 0,   0,    0,     0.0),
       ('sol bajo de costado',       80,  14, 0,   0,    0,     0.0),
       ('contraluz',                168,  22, 0,   0,    0,     0.0),
       ('atardecer',                -50,   8, 0,   0,    0,     0.3),
       ('nublado',                   20,  50, 1,   0,    0,     0.0),
       ('noche con focos',          -45,  38, 0,   1,    0,     0.4),
       ('reflector de arriba',       10,  80, 0,   1,    0,     0.0),
       ('lluvia, mojado',            35,  35, 0.7, 0,    1,     0.5)]
VISTAS=dict(cara=dict(yaw=14,pitch=-5,cy=1.695,cz=0.08,fpx=2500),perfil=dict(yaw=68,pitch=-5,cy=1.695,cz=0.075,fpx=2100),ojo=dict(yaw=24,pitch=-5,cy=1.708,cz=0.08,fpx=7600))
if __name__=='__main__':
    sc=prev4.Scene([E['STR'],E['FILL']],E['FACETEX']); own=np.asarray(Image.open(E['PESR']+'/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
    kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False
    for a in ('F','K','M','Pv','PEL','KND'): setattr(sc,a,getattr(sc,a)[kp])
    sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.own=np.ascontiguousarray(own); prev4.prep(sc); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1; sc.hmod=5
    MO=sudor37.Mojado(os.path.join(AQUI,'mojado_messi.npz')); C0={k:getattr(prev4,k).copy() for k in ('SKYZ','SKYH','GRASS','STANDS')}; hr=float(E.get('HROUGH','0.42')); kc=float(E.get('KCE','2.0'))
    for j in [int(x) for x in sys.argv[3].split(',')]:
        nm,az,el,nb,no,mj,su=LUCES[j]; t0=time.time(); gr=np.float32([0.42,0.45,0.50])
        for k in ('SKYZ','SKYH'): c=C0[k]*(1-nb)+gr*0.9*nb; setattr(prev4,k,(c*(1-no)+np.float32([0.095,0.103,0.125])*no).astype(np.float32))
        prev4.STANDS=(C0['STANDS']*(1-0.86*no)).astype(np.float32); prev4.GRASS=(C0['GRASS']*(1-0.70*no)).astype(np.float32); sc.fondok=1-0.70*no; sol=3.3*(1-0.90*nb)*(1-no)+2.9*no
        if su or mj: MO.poner(sc,su,mj,20.0)
        else: sc.swF=sc.swH=sc.swT=None
        os.environ['HROUGH']='%.3f'%(hr*(1-0.25*mj)); os.environ['KCE']='%.3f'%(kc*(1+0.35*mj))
        for vn in E.get('VISTAS','cara,perfil').split(','):
            v=dict(VISTAS[vn]); f=v.pop('fpx')*pw/760; back=max(0.0,np.cos(np.radians(az-(v['yaw']+180)))); expo=0.42+0.30*back*(1-no)+0.20*(1-min(el,40)/40)+0.55*nb+0.12*no
            im=prev4.render(sc,W=pw,H=pw,sunAz=az,sunEl=el,fpx=f,expo=expo,sun=sol,ss=2,**v); Image.fromarray(im).save('%s_%s_%d.png'%(out,vn,j)); print(nm,vn,'%.0f s'%(time.time()-t0),flush=True)
