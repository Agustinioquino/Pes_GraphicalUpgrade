# (21/12 mg7osx) mide la prueba FRENADA=1 de fisica35 (frena 0.5-0.7 s y queda quieta): por MECHON del flequillo, retraso, rebotes, asentado y vuelta
import numpy as np, sys
SIM,STR=sys.argv[1:3]; S=np.load(STR); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); nn=(np.r_[st[1:],len(sid)]-st)//2; b=st//2
cen=(V[0::2]+V[1::2])/2; sg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(cen,axis=0),axis=1))]; L=sg[b+nn-1]-sg[b]
F=np.load(SIM+'/frames.npy',mmap_mode='r'); D=np.asarray(F[:,np.arange(len(nn)),nn-1],float)-cen[b+nn-1]
m=(L>=.03)&(cen[b][:,2]>.085); c=np.unique(S['cid'][m],return_inverse=True)[1]; n=np.bincount(c); x=np.stack([np.stack([np.bincount(c,D[f,m,k]) for k in range(3)],-1) for f in range(len(D))])/n[None,:,None]
x=x[:,n>=8]; f1=21; R=[]
for i in range(x.shape[1]):
    y=x[:,i]; e=y[-1]; f=12+np.argmax(np.linalg.norm(y[12:33]-y[12],axis=1)); u=y[f]-y[12]; pk=np.linalg.norm(u); u=u/max(pk,1e-9); q=(y[f:]-e)@u; A=max(abs(q[0]),1e-9)
    ex=[j for j in range(1,len(q)-1) if (q[j]-q[j-1])*(q[j+1]-q[j])<0 and abs(q[j]-np.median(q[max(0,j-3):j+4]))>.05*A]
    big=np.flatnonzero(np.linalg.norm(y[f1:]-e,axis=1)>.1*pk); vel=np.linalg.norm(np.diff(y,axis=0),axis=1)*30; qv=np.flatnonzero(vel[f1:]>.1*vel.max())
    R.append((pk*1e3,f-15,len(ex),(qv[-1]+1)/30 if len(qv) else 0,(big[-1]+1)/30 if len(big) else 0,np.linalg.norm(y[min(f1+45,len(y)-1)])*1e3))
R=np.array(R); print('mechones %d'%len(R)); 
for k,t in enumerate(('pico mm','pico: cuadros desde que empieza a frenar','rebotes','quieto (velocidad < 10 %) s','peinado al 90 % s','resto a 1.5 s mm')): print('  %-42s p10 / p50 / p90  %.2f / %.2f / %.2f'%(t,*np.percentile(R[:,k],[10,50,90])))
