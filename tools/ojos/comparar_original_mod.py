# (23/12 mhop1p) Ojo del juego: shader ORIGINAL contra el del mod (ini de Agustin) y el arreglado, con las texturas del juego. Mide cuanto se
# corre lo negro (centro de lo oscuro dentro del iris) respecto del original, parte por parte. Port a mano de fccd955f (albedo).
import numpy as np, sys
from PIL import Image, ImageDraw
J='/mnt/project-files/ojos/revision_20261116/juego/tex/common/'; V='/mnt/project-files/ojos/v2/livecpk/'
ld=lambda p:np.asarray(Image.open(p).convert('RGB')).astype(np.float32)/255
lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
H=ld(J+'cm_eye1_lens_hgm.dds')[...,1]; S=lin(ld(J+'cm_eyes0_def_bsm.dds'))
def smp(T,u,v):
    h,w=T.shape[:2]; x=np.clip(u*w-.5,0,w-1.01); y=np.clip(v*h-.5,0,h-1.01); i=x.astype(int); j=y.astype(int); a=x-i; b=y-j
    if T.ndim==3: a=a[...,None]; b=b[...,None]
    return (T[j,i]*(1-a)+T[j,i+1]*a)*(1-b)+(T[j+1,i]*(1-a)+T[j+1,i+1]*a)*b
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
lerp=lambda a,b,t:a+(b-a)*t
W=np.array([.2126,.7152,.0722]); K=np.radians(29)/.214
def ojo(C,th,L,modo,hs=.2,lux=.9,n=260,**o):
    """th = giro horizontal del ojo respecto de la camara (grados); L = luz en vista. modo: orig, mod. o: quitar partes"""
    # rayo ortografico al globo (radio 1); ejes de vista x der, y arriba, z a la camara
    g=(np.arange(n)+.5)/n*2-1; X,Y=np.meshgrid(g*1.02,-g*1.02); r2=X*X+Y*Y; vis=r2<.97; Z=np.sqrt(np.maximum(1-r2,1e-4)); N=np.stack([X,Y,Z],-1)
    t=np.radians(th+o.get('mirada',0)); R=np.array([[np.cos(t),0,np.sin(t)],[0,1,0],[-np.sin(t),0,np.cos(t)]])   # ojo -> vista
    P=N@R   # en el ojo
    a=np.arccos(np.clip(P[...,2],-1,1)); q=np.hypot(P[...,0],P[...,1])+1e-6; du,dv=P[...,0]/q,-P[...,1]/q; rr=a/K; u,v=.5+du*rr,.5+dv*rr; vis=vis&(rr<.5)
    ca,sa=np.cos(a),np.sin(a); er=np.stack([ca*P[...,0]/q,ca*P[...,1]/q,-sa],-1); et=np.stack([-P[...,1]/q,P[...,0]/q,0*q],-1)
    cx,cy=P[...,0]/q,P[...,1]/q; T=er*cx[...,None]-et*cy[...,None]; Bup=er*cy[...,None]+et*cx[...,None]; B=-Bup   # B = +v (abajo)
    Vw=np.array([0,0,1.])@R; vx,vy,vz=T@Vw,B@Vw,P@Vw; Le=np.asarray(L)/np.linalg.norm(L)@R
    h=smp(H,u,v); m=1-(1-h)**4; scl=smp(S,u,v); uvx,uvy=u,v
    tope=o.get('tope'); dz=np.maximum(vz,.05) if tope else np.maximum(vz,1e-3)
    sg=-1. if o.get('ojo')=='der' else 1.   # el juego usa la horizontal al reves en el ojo derecho del jugador (w = -1 en la tangente)
    if o.get('arreglado'): sg=1.
    ox,oy=-sg*vx*h*hs*.25/dz,-vy*h*hs*.25/dz
    if modo=='orig':
        c=smp(C,u+ox,v+oy); col=lerp(scl,c,m[...,None]); return col*vis[...,None],vis,m,N
    s1=np.hypot(vx,vy)+1e-6; st=s1/1.336; ct=np.sqrt(np.maximum(1-st*st,.04))
    if o.get('refr',1): l=np.minimum(st/ct*.03*(.6+.4*h)*m,.012); ox-=sg*vx/s1*l; oy-=vy/s1*l
    if tope: l=np.hypot(ox,oy)+1e-9; f=tope*np.tanh(l/tope)/l; ox*=f; oy*=f
    dx,dy=u+ox-.5,v+oy-.5; d=np.hypot(dx,dy)+1e-6; ux,uy=dx/d,dy/d
    irad=np.full(d.shape,.245); found=np.zeros(d.shape,bool); pe=np.ones(d.shape); pr=.06
    for k in range(16):
        q2=.08+.016*k; e=1-(1-smp(H,.5+ux*q2,.5+uy*q2))**4; hit=(~found)&(e<.5); irad=np.where(hit,pr+(q2-pr)*np.clip((pe-.5)/np.maximum(pe-e,1e-4),0,1),irad); found|=hit; pe=e; pr=q2
    irad=np.clip(irad,.12,.30); ir=d/irad
    so=smp(S,.5+ux*irad*1.5,.5+uy*irad*1.5); scl=lerp(so,scl,ss(1.2,1.5,ir)[...,None])
    pf=np.clip(.092/irad,.30,.55); rs=ir
    x,y=u+ox,v+oy
    if o.get('pupila',1):
        F=float(np.dot(np.array([0,0,1.]),Le)); face=ss(-.25,.55,F); el=lux*lerp(.65,1,face); k=lerp(1,lerp(.48,.24,el)/pf,min(.34*1.5,1))
        tt=np.arctan2(dy,dx); shp=1+.025*np.cos(2*tt)+.018*np.sin(5*tt+.7)+.012*np.sin(9*tt+2.1); pb=pf*k*shp
        rs=np.where(ir<pb,ir*pf/pb,pf+(1-pf)*(ir-pb)/np.maximum(1-pb,1e-3)); rs=np.where(ir<1,rs,ir); x,y=.5+dx*rs/ir,.5+dy*rs/ir
    ir=rs; iin=(1-ss(.97,1.03,ir))*ss(pf-.06,pf+.01,ir); c=smp(C,x,y)
    if o.get('graze',1): c=c*(1-.15*ss(.15,.5,1-np.clip(vz,0,1))*iin)[...,None]
    lum=(c@W)[...,None]; c=lerp(c,lerp(lum,c,1.0)*.87,(iin*.78)[...,None])
    base=lerp(scl,c,m[...,None])
    lx,ly=T@Le,B@Le; ll=np.hypot(lx,ly)+1e-6; lx,ly=lx/ll,ly/ll; nl=np.clip(P@Le,0,1); cd=o.get('cresDir',1.); dop=np.clip(-(ux*lx+uy*ly),0,1)
    caus=lerp(.32,dop,cd)*np.clip(ll*2,0,1); vt=np.clip((ir-pf)/(1-pf),0,1)
    base=base*(1+.7*(nl*.5+.5)*(.35*caus+.12)*iin*.78*(1-.5*vt))[...,None]
    sm=np.clip(1-iin,0,1)*ss(1,1.25,ir); base=lerp(base,base*1.12,(.7*sm)[...,None]); base=base*(1+.6*.35*(iin*(.08+.3*nl)+(1-iin)*(.05+.15*nl)))[...,None]
    if o.get('limbo',1):
        base=base*(1-ss(.85,1,ir)*(1-ss(1.05,1.3,ir))*(.02+.1*(1-np.clip(vz,0,1))))[...,None]; base=base*(1-.22*np.exp(-((ir-.98)/.10)**2))[...,None]
    cres=lerp(.32,dop,cd)*np.clip(ll*2.5,0,1)*ss(pf,pf+.19,ir)*(1-ss(.8,1,ir)); li=base@W; dark=1-ss(.08,.30,li)
    ic=base*(1+(.30+.45*cres*(nl*.6+.4))*lerp(.2,1,dark))[...,None]; lc=ic@W; ic=ic*np.where(lc>.3,.3/np.maximum(lc,1e-6),1)[...,None]
    base=lerp(base,ic,(iin*.6)[...,None])
    return base*vis[...,None],vis,m,N
def negro(col,vis,m,N):
    """centro de lo negro contra el centro del iris (mascara), en mm en pantalla (radio 12.2)"""
    l=np.sqrt(np.maximum(col@W,0)); I=vis&(m>.5); th=.55*np.median(l[I]); w=np.where(I,np.clip(th-l,0,None),0); X=N[...,0]*12.2; Y=N[...,1]*12.2
    s=w.sum(); a=I.sum(); return ((w*X).sum()/s-X[I].mean(),(w*Y).sum()/s-Y[I].mean(),w.astype(bool).sum()/a)
srgb=lambda c:(np.clip(np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,1e-9)**(1/2.4)-.055),0,1)*255).astype(np.uint8)
if __name__=='__main__':
    sal=sys.argv[1]; C=lin(ld(V+'eye_color_sub_02_lightbrown.png')); L=(-.4,.5,.75)
    casos=[('juego original','orig',{}),('mod de hoy','mod',{}),('mod arreglado','mod',dict(arreglado=1,cresDir=.3))]
    G=[-50,-35,-20,0,20,35,50]; im=Image.new('RGB',(130+len(G)*300,len(casos)*190),(60,60,60)); D=ImageDraw.Draw(im)
    for j,(nm,md,o) in enumerate(casos):
        D.text((8,j*190+85),nm,fill=(255,255,255))
        for i,t in enumerate(G):
            D.text((135+i*300,j*190+4),'mira %d grados al costado'%t,fill=(255,255,0)); v=[]
            for e,ojo_ in enumerate(('der','izq')):   # de frente al jugador: su ojo derecho queda a la izquierda de la foto
                r=ojo(C,t,L,md,.2,n=140,**dict(o,ojo=ojo_)); v.append(negro(*r)[0]); lit=(np.clip(r[3]@(np.array(L)/np.linalg.norm(L)),0,1)*.8+.45)[...,None]
                im.paste(Image.fromarray(srgb(np.where(r[1][...,None],r[0]*lit*1.4,.04))),(135+i*300+e*146,j*190+22))
            D.text((135+i*300,j*190+168),'lo negro contra el centro: %+.1f / %+.1f mm'%tuple(v),fill=(255,255,255)); print(nm,t,'der %+.2f izq %+.2f mm'%tuple(v))
    im.save(sal+'.png')
