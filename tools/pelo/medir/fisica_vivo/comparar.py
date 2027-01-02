import os,sys,ctypes as C,numpy as np,time
d=sys.argv[1]; K=float(sys.argv[2]) if len(sys.argv)>2 else 1; q=np.load(d+'/const.npz'); L=C.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'nucleo.so')); L.crear.restype=C.c_void_p
N=['X0','L0','E0','mN','WJ','IJ','ZW','KCJ','AX','EXPO','s','KWS','WA2','NT','n0','pa','Lt','RNDR','TREC','YDEG','PHC','PH','FLF','M0','NEAR']; A={k:np.ascontiguousarray(q[k],np.float32) for k in N}; nn=q['nn'].astype(np.int32); cid=q['CID'].astype(np.int32); par=q['par'].astype(np.float32)
class D(C.Structure): _fields_=[('Ns',C.c_int),('NC',C.c_int)]+[(k,C.c_void_p) for k in N]+[('nn',C.c_void_p),('CID',C.c_void_p),('par',C.c_void_p)]
D_=D(len(nn),int(cid.max())+1,*[A[k].ctypes.data for k in N],nn.ctypes.data,cid.ctypes.data,par.ctypes.data); h=C.c_void_p(L.crear(D_.Ns,D_.NC)); L.iniciar(h,C.byref(D_))
Ref=np.load(d+'/frames.npy',mmap_mode='r'); mt=q['mats'].astype(np.float32); g0=q['g0'].astype(np.float32); DT=1/120; f=C.c_float; X=np.zeros((D_.Ns,14,3),np.float32); tip=np.maximum(nn-1,0); I=np.arange(D_.Ns)
def paso(i,zk,mem):                                             # i = paso de 120 Hz (t = i/120); mats empieza en -2
    m=np.ascontiguousarray(mt[i+1:i+4]); t=i*DT; a=np.radians(-60+25*np.sin(2*np.pi*t/7)); w=np.array([2.0,4.0,TURB,np.sin(a),0.06,np.cos(a)],np.float32)
    L.paso(h,C.byref(D_),m.ctypes.data_as(C.c_void_p),f(t),f(t),f(DT),w.ctypes.data_as(C.c_void_p),g0.ctypes.data_as(C.c_void_p),f(zk),mem,f(0))
import os; TURB=float(os.environ.get('TURBF','1.0'))
for _ in range(90): paso(2,3.0,0); L.iniciar(h,C.byref(D_))
t0=time.time(); X0=q['X0']
for k in range(len(Ref)):
    for s in range(4): paso(k*4+s+1,1.0,1)
    if k%10==9 or k<3:
        L.puntas(h,C.byref(D_),X.ctypes.data_as(C.c_void_p)); e=np.linalg.norm(X[I,tip]-Ref[k][I,tip],axis=-1)*1000; mv=np.linalg.norm(Ref[k][I,tip]-X0[I,tip],axis=-1)*1000; mx=np.linalg.norm(X[I,tip]-X0[I,tip],axis=-1)*1000
        print('cuadro %3d | movimiento de la punta p50/p95: referencia %.2f %.2f, en vivo %.2f %.2f mm | diferencia p50 %.2f p95 %.2f max %.1f mm'%(k,*np.percentile(mv,[50,95]),*np.percentile(mx,[50,95]),*np.percentile(e,[50,95]),e.max()))
print('%.1f ms por paso'%((time.time()-t0)/len(Ref)/4*1000))
