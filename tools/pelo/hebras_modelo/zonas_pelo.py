# (21/12 mg7osx) ZONAS del pelo de Messi, elegidas por Agustin sobre el mapa (17:31 local): "los 1 2 y 3 con mas movimiento, el 4 con un poco
# menos y el 5 casi quieto". 1 flequillo, 2 arriba adelante, 3 arriba al medio, 4 coronilla, 5 costados y nuca. Un mechon es de una sola zona.
import numpy as np
from scipy.spatial import cKDTree
NOMBRE={1:'flequillo',2:'arriba adelante',3:'arriba al medio',4:'coronilla',5:'costados y nuca'}
def zonas(root,L,cid):
    z=np.full(len(root),5); t=(L>=.018)&(root[:,1]>1.765); z[t]=4; z[t&(root[:,2]>.02)]=3; z[t&(root[:,2]>.06)]=2; z[(root[:,2]>.085)&(L>=.03)]=1
    c=np.unique(cid,return_inverse=True)[1]; return np.stack([np.bincount(c,z==k) for k in range(6)],1).argmax(1)[c]
# (22/12 v36b, Agustin 22:19 local: "podes dividir en zonas denuevo y hacer algo natural") ZONAS PARA EL PEINADO PARADO (strands_v36, groom36.py).
# Se dividen con el largo de ANTES de cortar (con el corte, 1959 hebras del flequillo pasaban a "arriba adelante") y se suma la 6: el BORDE donde
# el pelo de arriba se encuentra con los costados (raiz por debajo de y 1.776, pelo acostado): se mueve poco, para que no haya un escalon entre
# lo que se mueve y lo quieto. 1 frente parada, 2 arriba adelante, 3 arriba al medio, 4 coronilla, 5 costados y nuca, 6 borde de arriba.
NOMBRE36={1:'frente parada',2:'arriba adelante',3:'arriba al medio',4:'coronilla',5:'costados y nuca',6:'borde de arriba'}
def zonas36(root,L,cid,ybor=1.776):
    z=np.full(len(root),5); t=(L>=.018)&(root[:,1]>1.765); z[t]=4; z[t&(root[:,2]>.02)]=3; z[t&(root[:,2]>.06)]=2; z[(root[:,2]>.085)&(L>=.03)]=1; z[t&(root[:,1]<ybor)]=6
    c=np.unique(cid,return_inverse=True)[1]; return np.stack([np.bincount(c,z==k) for k in range(7)],1).argmax(1)[c]
def suave(root,v,r=0.006):                                               # sin escalon entre zonas: promedio de las raices a menos de ~r
    d,i=cKDTree(root).query(root,k=48,workers=-1); w=np.exp(-0.5*(d/(r*.6))**2); return (v[i]*w).sum(1)/w.sum(1)
