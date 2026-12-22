# forma de la pierna con TODA la tension (como el juego: PesLegMorphT -> C por musculo + PesLegBulge), contraccion kc
import sys, os, struct, numpy as np
sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox/piernas'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox')
from exportar import assemble
from geom import vnormals, weld_index
from fmdl import Fmdl, meshes
kc=float(sys.argv[1]) if len(sys.argv)>1 else 1.0
LG=sys.argv[2] if len(sys.argv)>2 else 'short'
A_=np.array(eval(os.environ['PLB_A'])); K_=np.array(eval(os.environ['PLB_K'])); C_=np.array(eval(os.environ['PLB_C']))
M=meshes(Fmdl('out_B/thigh_%s.fmdl'%LG))[0]; P0=M['pos'].astype(float); N0=M['nrm'][:,:3].astype(float)
VB,UV,F,_=assemble('B',LG); VC=assemble('C',LG)[0]
assert np.abs(VB-P0).max()<1e-5
b=open('out_B/textures/pes_limb_thigh2_%s.dds'%LG,'rb').read(); h,w=struct.unpack_from('<II',b,12); L=np.frombuffer(b,np.float32,count=h*w*4,offset=148).reshape(h,w,4)
Wv=L[1]; wm=np.clip(2*np.stack([Wv[:,2],Wv[:,0],Wv[:,1],Wv[:,3]],1),0,1); sw=wm.sum(1); act=np.ones(4)   # cuadriceps, isquios, gemelo, canilla / aductores (canal w)
own=(wm@act)/np.maximum(sw,1e-3); rest3=0.33; ten=np.clip((rest3*(1-np.clip(sw,0,1))+own*np.clip(sw,0,1))*kc,0,1)
P=VB+(VC-VB)*ten[:,None]
p=np.stack([np.abs(P0[:,0]),P0[:,1],P0[:,2]],1); au=(A_-K_)/np.linalg.norm(A_-K_); ad=(K_-C_)/np.linalg.norm(K_-C_)
q=p-K_; up=(q@au)>0; ax=np.where(up[:,None],au,ad); s=(q*ax).sum(1); r=q-s[:,None]*ax
fw=np.array([0,0,1.0])-ax[:,2:3]*ax; fw/=np.linalg.norm(fw,axis=1,keepdims=True); lt=np.cross(ax,fw); lt/=np.linalg.norm(lt,axis=1,keepdims=True); lt*=np.where(lt[:,0:1]<0,-1,1)
th=np.degrees(np.arctan2((r*lt).sum(1),(r*fw).sum(1)))
def G(s0,t0,ss_,st): d=(th-t0+540)%360-180; return np.exp(-((s-s0)/ss_)**2-(d/st)**2)
sz,sx,sy,w4=wm[:,0],wm[:,1],wm[:,2],wm[:,3]
# igual que PesLegBulge (pes_limbs.hlsli, tipo >= 4), por grupo; los tendones van con su musculo
bug=np.stack([0.0042*sz*G(0.075,-55,0.030,26)+0.0030*sz*G(0.160,70,0.055,30)+0.0026*sz*G(0.200,0,0.065,20)+0.0010*sz*G(-0.045,0,0.020,11),
              0.0030*sx*G(0.150,180,0.060,40)+0.0013*sx*(G(0.030,140,0.035,9)+G(0.030,-142,0.035,9)),
              0.0040*sy*G(-0.125,-150,0.045,26)+0.0028*sy*G(-0.100,148,0.040,22)+0.0020*sy*G(-0.250,180,0.060,60)+0.0014*sy*G(-0.300,180,0.050,8),
              0.0026*w4*G(-0.140,24,0.060,18)+0.0018*w4*G(-0.150,92,0.060,20)+0.0022*w4*G(0.170,-100,0.060,24)+0.0009*w4*G(-0.330,12,0.050,7)],1)
bu=bug.sum(1)
sm=lambda a,b_,x: (lambda t:t*t*(3-2*t))(np.clip((x-a)/(b_-a),0,1))
fE=sm(-0.400,-0.365,s)*(1-sm(0.259,0.294,s)); bu=np.clip(bu,-0.003,0.007)*kc*fE*1.6
# normal hacia afuera
nv=len(P)//2; out=np.zeros_like(P)
for hh in (0,1):
    Vh=P0[hh*nv:(hh+1)*nv].reshape(-1,65,3); out[hh*nv:(hh+1)*nv]=P0[hh*nv:(hh+1)*nv]-np.repeat(Vh[:,:-1].mean(1),65,0)
Ng=vnormals(VB,F,weld_index(VB)); Ng*=np.sign((Ng*out).sum(1))[:,None]
P=P+Ng*bu[:,None]
N=vnormals(P,F,weld_index(P)); N*=np.sign((N*N0).sum(1))[:,None]
NC=vnormals(VC,F,weld_index(VC)); NC*=np.sign((NC*N0).sum(1))[:,None]
np.savez('/tmp/uv/tension_kc%.2f%s.npz'%(kc,'' if LG=='short' else '_'+LG),P=P.astype(np.float32),VC=VC.astype(np.float32),NC=NC.astype(np.float32),NG=Ng.astype(np.float32),WM=wm.astype(np.float32),BUG=(bug*fE[:,None]*1.6).astype(np.float32),N=np.concatenate([N,np.zeros((len(N),1))],1).astype(np.float32))
d=np.linalg.norm(P-VB,axis=1)*1000; print('kc',kc,'mueve mm p50 %.1f p95 %.1f max %.1f'%tuple(np.percentile(d,[50,95,100])),'bulto max %.1f mm'%(bu.max()*1000))
