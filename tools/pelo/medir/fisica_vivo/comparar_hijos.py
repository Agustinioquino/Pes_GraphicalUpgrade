# los pelos que se DIBUJAN (no solo las hebras madre): lee messi_7511_pelo.mov como lo hace la placa (pes_hairsim_passes.hlsli etapas 3 y 4, con
# los numeros redondeados igual) y compara cada nodo con la vista previa (pelo_hijos.py _mover) en varios cuadros. comparar_hijos.py x.mov hebras41b.npz carpeta_ref
import sys,os,numpy as np
A=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,A+'/../../hebras_modelo'); import pelo_hijos as PH
b=open(sys.argv[1],'rb').read(); h=np.frombuffer(b,'<u4',8); o=32; _,_,ns,nn,nc,nch,ncn,pl=h; H=np.frombuffer(b,np.dtype([('first','<u4'),('n','<u4'),('r','V104')]),ns,o); o+=ns*112; N=np.frombuffer(b,'<f4',nn*4,o).reshape(-1,4); o+=nn*16
cu=np.frombuffer(b,'<u4',nc,o); o+=nc*4; C=np.frombuffer(b,'<u4',nch*2,o).reshape(-1,2); o+=nch*8; Q=np.frombuffer(b,'<u4',ncn,o)[1:]; assert o+ncn*4==len(b) and cu.sum()==ns
Z=np.load(sys.argv[2]); R=np.load(sys.argv[3]+'/frames.npy',mmap_mode='r'); X0=np.load(sys.argv[3]+'/const.npz')['X0'].astype(np.float32); n=H['n'].astype(int); M=X0.shape[1]
i=(Q&0x1ffff).astype(int); f=(Q>>17)/32767.0; P,A_,B=C[i,0]&65535,C[i,0]>>16,C[i,1]&65535; g=1-0.4*f; wa=(C[i,1]>>16&255)/255*g; wb=(C[i,1]>>24)/255*g
def cor(off,p): u=f*(n[p]-1); j=np.minimum(u.astype(int),n[p]-2); t=(u-j)[:,None]; return off[p,j]*(1-t)+off[p,j+1]*t
# la vista previa, en los mismos pelos: que pelo de los 110280 es cada uno (juego41.py saca los que no dan ancho)
HW=Z['p_HW']; key=lambda P,A,B:P.astype(np.int64)<<34|A.astype(np.int64)<<17|B; todos=key(Z['p_P'],Z['p_A'],Z['p_B']); mios=key(C[:,0]&65535,C[:,0]>>16,C[:,1]&65535); od=np.argsort(todos,kind='stable'); cual=od[np.searchsorted(todos[od],mios)]; assert (todos[cual]==mios).all()
un=np.bincount(np.unique(todos,return_inverse=True)[1])[np.unique(todos,return_inverse=True)[1]][cual]==1; ui=un[i]      # hermanos con las mismas 3 madres: no se sabe cual es cual, no se comparan
frac=np.clip(np.arange(M)[None]/np.maximum(n[:,None]-1,1),0,1).astype(np.float32); z3=np.zeros((nch,3),np.float32); z1=np.zeros(nch,np.float32); ll=Z['p_ll'][cual]; w=Z['p_w'][cual]
for k in (10,25,40,55):
    off=R[k]-X0; d=(1-wa-wb)[:,None]*cor(off,P)+wa[:,None]*cor(off,A_)+wb[:,None]*cor(off,B); d=np.rint(d*4e5)/4e5
    # lo que se mueve cada pelo en la vista previa, en los nodos originales, llevado al lugar f del nodo dibujado
    V=PH._mover(off.astype(np.float32),Z['p_P'][cual].astype(np.int64),Z['p_A'][cual].astype(np.int64),Z['p_B'][cual].astype(np.int64),w,frac,n.astype(np.int64),z3,z3,z3,z1,ll,0.4,z3); u=np.clip(f/ll[i],0,1)*(n[P]-1); j=np.minimum(u.astype(int),n[P]-2); t=(u-j)[:,None]; v=V[i,j]*(1-t)+V[i,j+1]*t
    e=np.linalg.norm(d-v,axis=1)[ui]*1000; m=np.linalg.norm(v,axis=1)*1000; print('cuadro %d: %d nodos dibujados, movimiento p50 / p95 / max %.1f / %.1f / %.1f mm; diferencia p50 %.3f, p95 %.3f, max %.2f mm'%(k,len(f),*np.percentile(m,[50,95,100]),*np.percentile(e,[50,95,100])))
