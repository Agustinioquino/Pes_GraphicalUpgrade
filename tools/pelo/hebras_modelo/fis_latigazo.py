# (21/12 mg7osx) prueba de latigazo con la cabeza sintetica de fisica3x (corre, frena 1.55-1.95 s, gira 2.05-2.33 s, vuelve 2.9-3.25 s):
# retraso del pico de la punta respecto del pico de aceleracion de la cabeza, rebotes y tiempo de asentado despues de cada golpe
import numpy as np, sys
SIM,STR=sys.argv[1],sys.argv[2]
S=np.load(STR); V=S['V']; sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]; nn=(en-st)//2
cen=(V[0::2]+V[1::2])/2; b=st//2; L=np.array([np.linalg.norm(np.diff(cen[a:a+n],axis=0),axis=1).sum() for a,n in zip(b,nn)])
FR=np.load(SIM+'/frames.npy',mmap_mode='r'); HD=np.load(SIM+'/head.npy'); Ns=len(nn)
lg=np.flatnonzero(L>=0.025); TP=np.asarray(FR[:,lg,nn[lg]-1],np.float64); D=TP-cen[b[lg]+nn[lg]-1]
acc=HD[:,3:]; am=np.linalg.norm(acc,axis=1)
for nm,a,bnd,ev in (('frenada',int(1.50*30),int(2.0*30),int(2.6*30)),('giro de vuelta',int(2.85*30),int(3.3*30),int(4.1*30))):
    fa=a+np.argmax(am[a:bnd]); u=-acc[fa]/max(am[fa],1e-9)                 # la inercia empuja la punta hacia -aceleracion
    x=(D@u)[:, :]; xm=x.mean(1)                                            # desplazamiento promedio de las puntas largas en esa direccion
    seg=xm[a:ev]; fp=a+np.argmax(np.abs(seg-xm[a]))
    fin=xm[ev-5:ev].mean(); pk=abs(xm[fp]-fin); after=np.abs(xm[fp:ev]-fin)
    sett=np.argmax(after<0.1*pk) if (after<0.1*pk).any() else len(after)
    z=np.diff(np.sign(xm[fp:ev]-fin)); reb=int((z!=0).sum())
    print('3 %s: pico de la cabeza %.2f s (%.1f g); pico de la punta %+d cuadros despues; pico %.1f mm; asentado al 10 %% en %.2f s; cruces %d'%(nm,fa/30,am[fa]/9.81,fp-fa,pk*1000,sett/30,reb))
