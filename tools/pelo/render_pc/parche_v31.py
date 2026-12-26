# parche_v31.py (Claude): correr.py usa la fisica v31 (fisica31.py) por defecto. FISICA=29 vuelve a la v30.
import os, hashlib, sys
C=os.path.dirname(os.path.abspath(__file__))
h=hashlib.md5(open(os.path.join(C,'fisica31.py'),encoding='utf-8').read().encode()).hexdigest()
print('fisica31.py', 'OK' if h=='09c0fbfd9d62fdb0ae932761b67f7654' else 'DISTINTO '+h)
p=os.path.join(C,'correr.py'); L=open(p,encoding='utf-8').read().split('\n')
N=["FV=os.environ.get('FISICA','31'); V29=FV in ('29','31')   # v31 = fisica31 (cada hebra gira desde la raiz, gravedad completa, se estira un poco)",
   "FIS=(dict(SUELTOS='0.03',TURBF='0.5') if FV=='31' else dict(FT='3.6',FPOW='2',ZETA='1.3',ZETA_L='0.75',KW='2.0',SUELTOS='0.03',TURBF='0.5')) if V29 else dict(PLAST='1',KS='1.15',YIELD='40',KLO='0.75',DRAG='4',KJIT='0.08',KC='0.6',PR='0.6',TREC='3.5',GFREE='0.2',SUELTOS='0.03',TURBF='0.5')",
   "SIMPY={'31':'fisica31.py','29':'fisica29.py'}.get(FV,'fisica26.py'); VER={'31':'v31','29':'v30'}.get(FV,'v28')"]
if N[0] not in L:
    i=[k for k,l in enumerate(L) if l.startswith('V29=')]; j=[k for k,l in enumerate(L) if l.startswith('SIMPY=')]
    if len(i)!=1 or len(j)!=1 or j[0]!=i[0]+2: sys.exit('no encuentro las lineas de la fisica en correr.py')
    L[i[0]:j[0]+1]=N; open(p,'w',encoding='utf-8',newline='\n').write('\n'.join(L))
print('correr.py OK' if N[0] in open(p,encoding='utf-8').read() else 'correr.py DISTINTO'); print('listo')
