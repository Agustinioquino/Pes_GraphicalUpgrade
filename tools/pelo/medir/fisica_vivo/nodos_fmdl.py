"""Lee el numero de nodo de cada vertice de un hair_high.fmdl (movimiento del pelo) y guarda nodo -> posicion, para comparar dos versiones. nodos_fmdl.py hair_high.fmdl salida.npy"""
import sys,numpy as np
import os; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../../..'); sys.path[:0]=[R+'/tools/fox',R+'/tools/crowd']
import fmdl,subdividir_publico as sp
G=fmdl.Fmdl(sys.argv[1]); P=np.full((1<<20,3),np.nan); tot=mov=0; sw=[]
for mi in range(len(fmdl.meshes(G))):
    y=sp.read_mesh(G,mi); A={v['usage']:sp.decode(v,sp.get_attr(y,v)) for v in y['vfs'] if v['usage'] in(0,1,3,7)}
    if 3 not in A or 7 not in A: continue
    w=np.rint(A[1]*(255 if A[1].max()<=1.01 else 1)).astype(int); o=np.rint(A[7]).astype(int); r=np.rint(A[3][:,0]*(255 if A[3].max()<=1.01 else 1)).astype(int); b=np.rint(A[3][:,2]*(255 if A[3].max()<=1.01 else 1))
    n1=o[:,1]|o[:,2]<<8|o[:,3]<<16; n2=o[:,2]|o[:,3]<<8|r<<16; n=np.where((w[:,1]==0)&(w[:,2]==0),n1,np.where(w[:,2]==0,n2,0)); n=np.where(n<1<<20,n,0); tot+=len(n); k=n>0; k&=b>0; mov+=k.sum(); P[n[k]]=A[0][k,:3]
print(sys.argv[1],'vertices',tot,'con nodo',mov,'nodos distintos',np.isfinite(P[:,0]).sum(),'maximo',np.flatnonzero(np.isfinite(P[:,0])).max(initial=0)); np.save(sys.argv[2],P)
