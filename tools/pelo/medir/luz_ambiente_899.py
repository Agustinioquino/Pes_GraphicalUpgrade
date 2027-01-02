import numpy as np
g=np.load('/home/user/sim/m42/g0.npz'); C=g['C']; print(C.dtype,C.shape,C[:3]); G=C[:,1].astype(float); G=G*255 if C.max()<=1 else G
import sys; sys.path[:0]=['tools/ojos']; import ftexio
_,t=ftexio.load('/tmp/j1/tex/sourceimages_windx11_hair_parts_bsm.ftex'); h,w=t.shape[:2]; uv=g['UV2']; s=t[np.clip((uv[:,1]*h).astype(int),0,h-1),np.clip((uv[:,0]*w).astype(int),0,w-1),:3]/255.
L=np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4); Y=L@[.299,.587,.114]; Yq=np.maximum((np.rint(np.sqrt(Y)*255)/255)**2,.0015)
cl=np.select([G>127.5,G<79.5,G<111.5,G<119.5],[4,0,1,2],3); ci=np.clip(np.select([cl==4,cl==0,cl==1,cl==2],[(G-140)/115,G/79,(G-80)/31,(G-112)/7],(G-120)/6),0,1); ci=np.rint(ci*50)/50
K={0:(1.9,(.743,1.037,1.388)),1:(1.9,(.743,1.037,1.388)),2:(2.05,(.599,1.064,1.551)),3:(1.7,(.61,1.015,1.996)),4:(4.7,(.365,1.011,2.759))}
yy=np.clip(2.2*Yq,1e-4,.98); s_=(np.log(yy)/5.88841475)**2; out=np.zeros(len(Y))
for k,(a,v) in K.items():
    m=cl==k
    if not m.any(): continue
    sa=a*s_[m][:,None]*np.array(v); af=.044+.835*np.exp(-2.066*sa); q=np.maximum(ci[m],1e-3)[:,None]; S=q**(2.274-1.82*af); tp=np.clip(((np.array([-1.756,-1.847,-2.075])*q+[2.893,3.139,3.555])*q+[-.209,-.349,-.521])*q+[.033,.029,.034],0,1) if k==0 else 1
    kk={0:1.536,4:1.152,2:.832}.get(k,.64); out[m]=((np.exp(-5.88841475*np.sqrt(sa))+.139)*tp*S*kk)@[.2126,.7152,.0722]
da=Yq*(.45+.55*ci)*1.08; f=1+.7*(np.clip(out/da,1,6)-1)
P=g['V']; 
for n,m in (('cabeza',cl==0),('  costados (|x| > 6 cm)',(cl==0)&(abs(P[:,0])>.06)),('nuca y patilla',cl==1),('barba',(cl==4)&~g['pel'].astype(bool))):
    print('%-24s hoy %.4f  pedido %.4f  con x899 0.7: %.4f  veces p5/50/95 %s'%(n,da[m].mean(),out[m].mean(),(da*f)[m].mean(),np.percentile(f[m],[5,50,95]).round(1)))
