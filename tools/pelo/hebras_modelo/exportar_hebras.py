# (22/12 q6o44g, Agustin 04:58 local: "ok ahora tratemos pasar todo al juego") LOS PELOS TAL CUAL SE DIBUJAN en la vista previa aprobada
# (fisica35_video.py: pelos hijos de pelo_hijos.py + clase Relleno = barba, nuca, cejas, pestanas y pelusa), en reposo, guardados en un npz
# para armar el modelo del juego (juego41.py). No se vuelve a calcular nada aparte: se ejecuta el mismo codigo hasta que las hebras estan listas.
#   exportar_hebras.py carpeta_del_codigo salida.npz        (mismas variables de entorno que clima39.py: STR, FILL, FACETEX...)
# Cada grupo: X [n,M,3] nodos, HW [n,M] medio ancho (m), nn nodos validos, SA [n,3] absorcion media (melanina), incl, brillo, y de que hebra
# original salen sus pesos de hueso (W).
import os, sys, numpy as np
A=os.path.abspath(sys.argv[1]); OUT=os.path.abspath(sys.argv[2]); sys.path.insert(0,A); os.chdir(A)
s=open(A+'/clima39.py').read(); a='exec(compile(s,'; assert s.count(a)==1
s=s.replace(a,"s=s[:s.index('views=[]\\n')]+'EXPORTA_(globals())\\n'\n"+a).replace("'ROTULO_':ROTULO_","'ROTULO_':ROTULO_,'EXPORTA_':EXPORTA_")
def EXPORTA_(g):
    PH=g['PH']; HJ=g['HJ']; XR=g['XR']; S=g['S']; st=g['st']; nn=g['nn']; o={}
    Y=HJ(PH.suavizar(XR.astype(np.float32),HJ.nn,PH.SUAVE)); med=lambda SA,V: (SA*V[...,None]).sum(1)/V.sum(1)[:,None]
    Y=np.asarray(Y); o.update(p_X=Y,p_HW=HJ.HW.astype(np.float32),p_nn=nn[HJ.P].astype(np.int16),p_SA=med(g['SAC'],HJ.VAL),p_incl=HJ.incl[:,0],p_br=HJ.brillo,p_jit=HJ.JIT[:,0],p_P=HJ.P.astype(np.int32),p_N=g['NOR'][HJ.P][:,0],p_A=HJ.A.astype(np.int32),p_B=HJ.B.astype(np.int32),p_w=HJ.w,p_ll=HJ.ll)       # A, B, w, ll: de que hebras se mezcla cada pelo (movimiento en vivo)
    # pesos de hueso de la hebra madre, por nodo
    W=S['W']; Ns,M=HJ.VAL.shape[0]//HJ.nh,HJ.VAL.shape[1]; Wn=np.zeros((Ns,M,W.shape[1]),np.float32); Wn[g['nodeS'],g['nodeJ']]=W[0::2]; Wn=np.where(np.arange(M)[None,:,None]<nn[:,None,None],Wn,Wn[np.arange(Ns),nn-1][:,None]); o['p_Wh']=Wn
    F=g['_FD']; stf=g['_st']
    for nm,R in (('r',g['RF']),('v',g['RP'])):
        o.update({nm+'_X':np.asarray(R.X(),np.float32),nm+'_HW':np.asarray(R.HW,np.float32),nm+'_nn':R.nn.astype(np.int16),nm+'_SA':med(R.SA,R.VAL),nm+'_incl':R.incl[:,0],nm+'_br':R.brillo,nm+'_jit':R.JIT[:,0],nm+'_N':R.nor[:,0].astype(np.float32),nm+'_k':R.k.astype(np.int8),nm+'_puente':R.puente})
        o[nm+'_h']=((R.ix[:,0]-g['_o0'])).astype(np.int32)              # primer vertice de su hebra en el relleno (para los pesos)
    o['f_W']=F['W'].astype(np.float32); o['f_V']=F['V']; o['f_kind']=F['kind']
    for k in ('AMBH','AMBNEU'): o[k]=getattr(g['PL'],k)
    np.savez(OUT,**o); print({k:getattr(v,'shape',v) for k,v in o.items()}); sys.exit()
sys.argv=['clima39.py','luces','/tmp/j1/s','640','8','0','8']; exec(compile(s,A+'/clima39.py','exec'),{'__name__':'c','__file__':A+'/clima39.py','EXPORTA_':EXPORTA_})
