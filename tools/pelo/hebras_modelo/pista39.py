# (22/12, Agustin 22:17 local: "podrias agregarle al renderizado un festejo mas distinto, una animacion de caida, y una de correr") Arma el recorrido de la
# cabeza uniendo clips del juego (.gani del cuerpo) uno detras del otro. Cada clip empieza donde termina el anterior: mismo lugar, mismo rumbo y la misma
# velocidad; MEZ cuadros de cruce entre los dos. Un clip en ciclo (correr) se repite "xN" veces sin costura.
#   pista39.py salida.npz carpeta_ganis clip[:desde-hasta][xN] clip ...        -> HP (posicion, m) y HQ (giro) de la cabeza a 30 cuadros por segundo
import sys, os, re, numpy as np
AQUI=os.path.dirname(os.path.abspath(__file__)); _PR=(os.environ.get('PESR') or os.path.join(os.path.dirname(AQUI),'datos')).replace('\\','/')
sys.path.insert(0,AQUI)
for _d in (_PR+'/repo/tools','/home/user/Pes_GraphicalUpgrade/tools'):
    if os.path.isdir(_d): sys.path.insert(0,_d); break
import gani_cuerpo as GB
def leer(p):
    b=GB.Base(open(p,'rb').read()); o=[GB.fk(b.rot[f],b.root[f],b.hips[f]) for f in range(b.n+1)]
    return np.array([x['head'][0] for x in o]),np.array([x['head'][1] for x in o]),np.array([b.root[f] for f in range(b.n+1)])
def qy(a): return np.array([0,np.sin(a/2),0,np.cos(a/2)])
def qm(a,b): return np.array(GB.qm(tuple(a),tuple(b)))
def Ry(a): c,s=np.cos(a),np.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def frente(q): v=np.array(GB.qrot(tuple(q),(0,0,1))); return np.arctan2(v[0],v[2])
def unir(partes,MEZ=int(os.environ.get('MEZ','8'))):
    P,Q=partes[0]
    for p,q in partes[1:]:
        m=min(MEZ,len(p)-2,len(P)-2); i0=len(P)-1-m; va=P[-1]-P[-1-m]; vb=p[m]-p[0]
        a=(np.arctan2(va[0],va[2])-np.arctan2(vb[0],vb[2])) if min(np.hypot(va[0],va[2]),np.hypot(vb[0],vb[2]))>0.04*m else frente(Q[-1])-frente(q[0])       # rumbo del recorrido; parado, hacia donde mira
        R=Ry(a); p2=(p-p[0])@R.T; p2[:,[0,2]]+=P[i0][[0,2]]; p2[:,1]+=p[0,1]; q2=np.array([qm(qy(a),x) for x in q])
        t=np.arange(m+1)/m; t=t*t*(3-2*t); c=P[i0:]*(1-t[:,None])+p2[:m+1]*t[:,None]; cq=np.array([GB.qslerp(tuple(Q[i0+k]),tuple(q2[k]),t[k]) for k in range(m+1)])
        P=np.r_[P[:i0],c,p2[m+1:]]; Q=np.r_[Q[:i0],cq,q2[m+1:]]
    return P,Q
def armar(carpeta,lista):
    partes=[]
    for e in lista:
        n,d,h,r=re.match(r'^(.+?)(?::(\d+)-(\d+))?(?:x(\d+))?$',e).groups(); p,q,_=leer(os.path.join(carpeta,n+'.gani'))
        if d: p,q=p[int(d):int(h)+1],q[int(d):int(h)+1]
        if r and int(r)>1:                                                       # ciclo: el ultimo cuadro es igual al primero, corrido lo que avanza
            av=p[-1]-p[0]; av[1]=0; P=[p[:-1]+k*av for k in range(int(r))]+[(p[:1]+int(r)*av)]; p=np.concatenate(P); q=np.concatenate([q[:-1]]*int(r)+[q[:1]])
        partes.append((p,q))
    return unir(partes)
if __name__=='__main__':
    P,Q=armar(sys.argv[2],sys.argv[3:]); v=P[min(20,len(P)-1)]-P[0]; a=-np.arctan2(v[0],v[2]); P=(P-P[0])@Ry(a).T+[0,P[0,1],0]; Q=np.array([qm(qy(a),x) for x in Q])       # arranca avanzando hacia +z
    np.savez(sys.argv[1],HP=P,HQ=Q); v=np.linalg.norm(np.diff(P,axis=0),axis=1)*30
    print('pista: %d cuadros (%.1f s), velocidad p50 / max %.1f / %.1f m/s, altura de la cabeza min / max %.2f / %.2f m'%(len(P),len(P)/30,np.median(v),v.max(),P[:,1].min(),P[:,1].max()))
