# cuanto se corre lo negro (pupila) respecto del borde del iris segun el angulo de la vista: formula del shader con las texturas del juego
import numpy as np
from PIL import Image
J='/mnt/project-files/ojos/revision_20261116/juego/tex/common/'
H=np.asarray(Image.open(J+'cm_eye1_lens_hgm.dds').convert('RGB')).astype(float)[...,1]/255
C=np.asarray(Image.open('/mnt/project-files/ojos/v2/livecpk/eye_color_sub_02_lightbrown.png').convert('RGB')).astype(float)/255
def smp(T,u,v):
    h,w=T.shape[:2]; x=np.clip((u*w-.5),0,w-1.01); y=np.clip((v*h-.5),0,h-1.01); i=x.astype(int); j=y.astype(int); a=x-i; b=y-j
    if T.ndim==3: a=a[...,None]; b=b[...,None]
    return (T[j,i]*(1-a)+T[j,i+1]*a)*(1-b)+(T[j+1,i]*(1-a)+T[j+1,i+1]*a)*b
print('altura: centro %.2f, r=.1 %.2f, r=.2 %.2f r=.25 %.2f'%tuple(float(smp(H,np.array([.5+r]),np.array([.5]))[0]) for r in (0,.1,.2,.25)))
n=400; g=(np.arange(n)+.5)/n*.7+.15; U,V=np.meshgrid(g,g)
# globo: uv -> angulo (iris .214 = 29 grados)
K=np.radians(29)/.214
def run(th,hs,new=False,k=1.0,cap=None):
    du,dv=U-.5,V-.5; r=np.hypot(du,dv)+1e-9; a=r*K
    N=np.stack([du/r*np.sin(a),dv/r*np.sin(a),np.cos(a)],-1); T=np.stack([np.cos(a)*(du/r)**2+(dv/r)**2,(np.cos(a)-1)*du*dv/r/r,-np.sin(a)*du/r],-1); B=np.cross(N,T)
    Vw=np.array([np.sin(np.radians(th)),0,np.cos(np.radians(th))]); vx,vy,vz=(T@Vw),(B@Vw),(N@Vw); vis=vz>.05
    h=smp(H,U,V); m=1-(1-h)**4
    vzz=np.maximum(vz,.05); px,py=vx*h*hs*.25/vzz,vy*h*hs*.25/vzz
    s1=np.hypot(vx,vy); st=s1/1.336; ct=np.sqrt(np.maximum(1-st*st,.04)); L=np.minimum(st/ct*.03*(.6+.4*h)*m,.012)
    ox,oy=-px-vx/(s1+1e-9)*L,-py-vy/(s1+1e-9)*L
    if cap: l=np.hypot(ox,oy)+1e-9; q=cap*np.tanh(l/cap)/l; ox*=q; oy*=q
    qx,qy=U+ox-.5,V+oy-.5; R=np.hypot(qx,qy); rad=.214; p=.092/rad; rn=R/rad; pb=p*k; rs=np.where(rn<pb,rn/k,p+(1-p)*(rn-pb)/(1-pb)); rs=np.where(rn<1,rs,rn)
    pup=(rs<p)&vis&(m>.5); ir=(m>.5)&vis
    if not pup.any(): return None
    A=vis*vz # area vista
    cu=(U[pup]*A[pup]).sum()/A[pup].sum(); ci=(U[ir]*A[ir]).sum()/A[ir].sum()
    # posicion angular de lo negro sobre el globo respecto del centro del iris, en mm (r 12.2)
    return (cu-.5)*K*12.2,(cu-.5)/.214,pup.sum()/ir.sum()
if __name__=='__main__':
    for hs in (.2,.45,1.):
        print('HeightScale',hs)
        for th in (0,20,35,50,60,70,80):
            r=run(th,hs); r2=run(th,hs,k=.6); r3=run(th,hs,k=.6,cap=.03)
            print(' vista %2d: '%th,*['corrida %5.2f mm = %4.0f %% del iris'%(x[0],100*x[1]) if x else 'sin pupila' for x in (r,r2,r3)],sep=' | ')
