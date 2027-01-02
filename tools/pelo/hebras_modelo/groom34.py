# (21/12 mg7osx) GROOM v34 del pelo de Messi: MECHONES REALES. Agustin 18:29 UTC (sobre v33): "le falta algo de individualismo a los
# pelos para no verse como un bloque".
# MEDIDO en strands_v24.npz: cid = 0 en las 36760 hebras -> la cabeza entera era UN solo mechon. En fisica32/33 eso hacia que
#   (1) la cohesion KC tirara cada hebra hacia el giro PROMEDIO DE TODA LA CABEZA (todo se movia como una pieza) y
#   (2) la fase del viento "por mechon" fuera la misma para todo el pelo.
#   Y en el peinado las puntas quedan repartidas parejo (sin huecos entre mechones): de lejos se ve una masa sin forma.
# QUE HACE (como el "clumping" de XGen / Houdini, que usan los peinados de juegos AAA):
#   1. Mechones: k-means sobre raiz + direccion de crecimiento (las hebras de un mechon nacen juntas y van para el mismo lado).
#      Tamano segun el largo: arriba (3-4 cm) ~90 hebras, costados cortos ~40 (19:36: "mechones un poco mas anchos").
#   2. Guia del mechon = curva promedio de sus hebras (por fraccion de largo s). Cada hebra se acerca a la guia con perfil
#      c(s) = CL * s^CP (raiz casi libre, punta junta): aparecen huecos entre mechones y cada mechon tiene su brillo.
#   3. Cada mechon gira un poco alrededor de su raiz (+-ROTM grados) y los "rebeldes" (SUELTOS) no se juntan.
#   4. Se conserva el largo de cada tramo y no entra en la cabeza (radio desde el centro >= el original - 0.3 mm).
# groom34.py strands_in.npz strands_out.npz
import sys, os, numpy as np
from scipy.cluster.vq import kmeans2
from scipy.spatial import cKDTree
IN,OUT=sys.argv[1],sys.argv[2]
CL=float(os.environ.get('CL','0.75')); CP=float(os.environ.get('CP','0.8')); ROTM=float(os.environ.get('ROTM','3'))
NPM=float(os.environ.get('NPM','70')); SUEL=float(os.environ.get('SUELTOS_G','0.01')); SEED=int(os.environ.get('SEED','34')); MAXM=float(os.environ.get('MAXM','0.2')); KEEPW=float(os.environ.get('KEEPW','0.6'))
rng=np.random.default_rng(SEED); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
S=dict(np.load(IN)); V=S['V']; sid=S['sid']
st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]; nn=(en-st)//2; Ns=len(st); b=st//2
cen=(V[0::2]+V[1::2])/2; half=(V[1::2]-V[0::2])/2
seg=np.linalg.norm(np.diff(cen,axis=0),axis=1)
L=np.array([seg[a:a+n-1].sum() for a,n in zip(b,nn)])
root=cen[b]; tip=cen[b+nn-1]; dirn=nz(tip-root)
# ---- 1. mechones (por grupos de largo, para que un mechon no mezcle pelo corto del costado con el largo de arriba)
cid=np.zeros(Ns,np.int64); nxt=0
for lo,hi,npm in ((0,0.012,0.6*NPM),(0.012,0.025,0.85*NPM),(0.025,1,1.3*NPM)):
    m=np.flatnonzero((L>=lo)&(L<hi)); k=max(1,int(len(m)/npm))
    f=np.c_[root[m],dirn[m]*0.006,np.full((len(m),1),0.0)]
    _,lab=kmeans2(f,k,minit='++',seed=SEED,iter=25); u,lab=np.unique(lab,return_inverse=True)
    cid[m]=lab+nxt; nxt+=len(u)
NC=nxt; cnt=np.bincount(cid,minlength=NC)
print('mechones %d, hebras por mechon p10/50/90 %s'%(NC,np.percentile(cnt,[10,50,90]).round(1)))
# ---- 2. guia de cada mechon: promedio de las hebras a s fijo (11 muestras)
SG=np.linspace(0,1,11)
def resample(i):
    P=cen[b[i]:b[i]+nn[i]]; d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; s=d/max(d[-1],1e-9)
    return np.stack([np.interp(SG,s,P[:,k]) for k in range(3)],-1),s
RS=np.zeros((Ns,11,3)); SS=[]
for i in range(Ns): RS[i],s=resample(i); SS.append(s)
G=np.zeros((NC,11,3)); np.add.at(G,cid,RS); G/=cnt[:,None,None]
# 3. giro del mechon alrededor de su raiz (eje = normal de la cabeza en la raiz): mechones que no apuntan todos igual
HC=np.array([0,1.74,0.05]); ax=nz(G[:,0]-HC); ang=np.radians(rng.normal(0,ROTM,NC))
def rod(v,k,a):
    c,s_=np.cos(a)[:,None],np.sin(a)[:,None]; return v*c+np.cross(k,v)*s_+k*(k*v).sum(-1,keepdims=True)*(1-c)
for j in range(1,11): G[:,j]=G[:,0]+rod(G[:,j]-G[:,0],ax,ang)
loose=(rng.random(Ns)<SUEL)&(L>0.015)
# ---- 4. acercar cada hebra a su guia (la raiz no se mueve), conservar largos y no entrar en la cabeza
newc=cen.copy(); rad0=np.linalg.norm(cen-HC,axis=1)
cl_i=CL*rng.uniform(0.75,1.15,Ns); cl_i[loose]=0.0
for i in range(Ns):
    a=b[i]; n=nn[i]; s=SS[i]; P=cen[a:a+n]
    g=np.stack([np.interp(s,SG,G[cid[i],:,k]) for k in range(3)],-1); 
    c=cl_i[i]*s**CP
    cg=float(np.dot(nz(g[-1]-g[0]),nz(P[-1]-P[0])))                    # hebra que va para otro lado que su mechon: se junta menos
    c=c*np.clip((cg-0.55)/0.3,0,1)
    dm=np.linalg.norm(g[-1]-P[-1])
    if dm*c[-1]>MAXM*L[i]: c=c*(MAXM*L[i]/(dm*c[-1]))                   # tope: la punta no se corre mas que MAXM del largo
    tgt=g+KEEPW*(P[0]-G[cid[i],0])                                       # (Agustin 19:36 "mechones un poco mas anchos", "se ven huecos")
    Q=P+c[:,None]*(tgt-P)                                                # el mechon es una banda (conserva KEEPW del ancho de la raiz), no una punta
    # rearmar con los largos originales
    d0=np.linalg.norm(np.diff(P,axis=0),axis=1); e=nz(np.diff(Q,axis=0)); R=np.empty_like(P); R[0]=P[0]
    for j in range(1,n):
        R[j]=R[j-1]+e[j-1]*d0[j-1]
        r=np.linalg.norm(R[j]-HC); rmin=rad0[a+j]-0.0003
        if r<rmin: R[j]=HC+(R[j]-HC)*(rmin/r)
    newc[a:a+n]=R
# ---- 5. cinta: mismo ancho, perpendicular a la nueva tangente
T=np.zeros_like(cen)
for i in range(Ns):
    a=b[i]; n=nn[i]; P=newc[a:a+n]; t=np.gradient(P,axis=0); T[a:a+n]=nz(t)
hl=np.linalg.norm(half,axis=1,keepdims=True); h2=nz(half-(half*T).sum(1,keepdims=True)*T)*hl
V2=np.empty_like(V); V2[0::2]=newc-h2; V2[1::2]=newc+h2
S['V']=V2; S['cid']=cid; S['loose']=loose
if 'N' in S:
    N=S['N'][0::2]; N=nz(N-(N*T).sum(1,keepdims=True)*T); S['N']=np.repeat(N,2,axis=0)
if 'T' in S:
    Tt=S['T'].copy(); Tt[0::2,:3]=T; Tt[1::2,:3]=T; S['T']=Tt
np.savez_compressed(OUT,**S)
mv=np.linalg.norm(newc-cen,axis=1); tipi=b+nn-1
print('movimiento de la punta p50/p90/max mm %.2f / %.2f / %.2f'%tuple(np.r_[np.percentile(mv[tipi],[50,90]),mv[tipi].max()]*1000))
print('sueltos', int(loose.sum()))
