# (21/12 mg7osx, Agustin 17:23 local: "... fuerza del movimiento caida etc") CAIDA: algo levanta el pelo y lo suelta en t = 0.5 s (fisica35, CAIDA=1).
# fis_caida.py sim_dir strands.npz : por zona, cuanto sube, cuanto tarda en bajar y cuanto tardaria una piedra desde la misma altura.
import numpy as np, sys
import zonas_pelo as ZP
SIM,STR=sys.argv[1:3]; S=np.load(STR); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); nn=(np.r_[st[1:],len(sid)]-st)//2; b=st//2
cen=(V[0::2]+V[1::2])/2; sg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(cen,axis=0),axis=1))]; L=sg[b+nn-1]-sg[b]; zn=ZP.zonas(cen[b],L,S['cid'])
F=np.load(SIM+'/frames.npy',mmap_mode='r'); D=np.asarray(F[:,np.arange(len(nn)),nn-1],float)-cen[b+nn-1]; f0=14            # cuadro f = estado en (f+1)/30; se suelta en 0.5 s
print('%-20s %8s %10s %12s %10s %12s'%('zona','sube mm','baja 90 % s','piedra s','pasa mm','vel max mm/s'))
for z in range(1,6):
    m=(zn==z)&(L>=.012)
    if m.sum()<30: continue
    c=np.unique(S['cid'][m],return_inverse=True)[1]; n=np.bincount(c); x=np.stack([np.stack([np.bincount(c,D[f,m,k]) for k in range(3)],-1) for f in range(len(D))])/n[None,:,None]; x=x[:,n>=8]
    u=x[f0]; h=np.linalg.norm(u,axis=-1); q=(x*u).sum(-1)/np.maximum(h,1e-9); ok=h>5e-4; q=q[:,ok]; h=h[ok]
    fr=np.array([f0+np.argmax(q[f0:,i]<.1*h[i]) for i in range(len(h))]); a=q[fr-1,np.arange(len(h))]; e=q[fr,np.arange(len(h))]; t=(fr-1-f0+(a-.1*h)/np.maximum(a-e,1e-9))/30
    print('%-20s %8.1f %10.2f %12.2f %10.1f %12.0f'%('%d %s'%(z,ZP.NOMBRE[z]),np.median(h)*1e3,np.median(t),np.median(np.sqrt(2*.9*h/9.81)),np.median(-q[f0:].min(0))*1e3,np.median(np.abs(np.diff(q[f0:],axis=0)).max(0))*3e4))
