# corre fisica35.py tal cual y guarda sus constantes, el movimiento de la cabeza en cada paso y sus cuadros (para comparar el calculo en vivo)
import sys,os,numpy as np
H=os.environ.get('CODIGO',os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../hebras_modelo')); out=sys.argv[1]; dur=sys.argv[2]; s=open(H+'/fisica35.py').read(); k="if os.environ.get('U_EQ','1')=='1':"; assert s.count(k)==1
a,b=s.split(k); sys.argv=['x',out,dur]; g={'__name__':'f','__file__':H+'/fisica35.py'}; exec(compile(a,'fisica35.py','exec'),g)
G=lambda n: g[n]; Ns,M,J=G('Ns'),G('M'),G('J'); f=np.float32; bc=lambda x,*sh: np.broadcast_to(np.asarray(x),sh).astype(f)
N=int(g['NF']*g['SUB'])+3; mats=[]
for i in range(-2,N+2): R,p=g['head'](i*g['DT']); mats.append(np.r_[np.asarray(R).ravel(),p])
np.savez(out+'/const.npz',X0=G('X0').astype(f),L0=G('L0').astype(f),E0=G('E0').astype(f),nn=G('nn'),CID=G('CID'),mN=G('mN').astype(f),WJ=G('WJ').astype(f),IJ=G('IJ').astype(np.float64),ZW=bc(G('ZJ')*G('W1'),Ns,J),
 KCJ=bc(G('KCJ'),Ns,J),AX=bc(G('AX'),Ns,J,3),EXPO=G('EXPO').astype(f),s=G('s_').astype(f),KWS=bc(G('KWS'),Ns,1,1)[:,0,0],WA2=G('WA2').astype(f),NEAR=G('NEAR'),NT=G('NT').astype(f),n0=G('_n0').astype(f),pa=G('_pa').astype(f),
 Lt=G('Lt').astype(f),RNDR=bc(G('RNDR'),Ns,1)[:,0],TREC=bc(G('TRECZ'),Ns,1)[:,0],YDEG=bc(G('YDEGZ'),Ns,1,1)[:,0,0],PHC=G('PHC').astype(f),PH=G('_ph')[G('CID')].astype(f),FLF=bc(G('FLF'),Ns,1)[:,0],
 mats=np.array(mats),g0=G('g0'),M0=G('M0').astype(np.float64),gn=G('_gn'),go=G('_go'),
 par=np.array([g[k] for k in ('GK','KW','KQ','TANG','KIN','APLASTA','KPIEL','KNL','DNL','ANI','ZMIN','PR','TRR','KREP','FRIC','VSLIP','ESTMAX','GH')],float))
print('grilla',G('_gn'),int(np.prod(G('_gn'))),{k:g[k] for k in ('GK','KW','KQ','TANG','KIN','APLASTA','KPIEL','KNL','DNL','ANI','ZMIN','PR','TRR','KREP','FRIC','VSLIP','ESTMAX','ESTIRA')},flush=True)
if dur!='0': exec(compile(k+b,'fisica35.py','exec'),g)
