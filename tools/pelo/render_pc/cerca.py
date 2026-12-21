# de cerca, para comparar piel y ojos: cerca.py carpeta_codigo salida (variables AZ EL YAW CY FPX PW)
import os,sys,time,numpy as np
sys.path.insert(0,sys.argv[1]); out=sys.argv[2]
import prev4; from PIL import Image
E=os.environ
sc=prev4.Scene([E['STR'],E['FILL']],E['FACETEX']); own=np.asarray(Image.open(E['PESR']+'/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False
if E.get('SINPEL')=='1': kp&=~sc.PEL
sc.F,sc.K,sc.M,sc.Pv,sc.PEL,sc.KND=sc.F[kp],sc.K[kp],sc.M[kp],sc.Pv[kp],sc.PEL[kp],sc.KND[kp]
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.own=np.ascontiguousarray(own); prev4.prep(sc)
sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]; sc.ojos=1; sc.hmod=5
pw=int(E.get('PW','560')); t=time.time()
import cProfile,pstats
pr=cProfile.Profile() if E.get('PROF') else None
if pr: pr.enable()
img=prev4.render(sc,W=pw,H=pw,yaw=float(E.get('YAW','10')),pitch=-5,cy=float(E.get('CY','1.715')),cz=0.08,sunAz=float(E.get('AZ','30')),sunEl=float(E.get('EL','25')),fpx=float(E.get('FPX','4200'))*pw/760,expo=0.45,ss=2)
if pr: pr.disable(); pstats.Stats(pr).sort_stats('cumulative').print_stats(45)
if E.get('RUGO')=='1':      # mapa de aspereza efectiva: negro 0.15 (brilla) a blanco 0.75 (mate)
    q=np.clip((getattr(sc,'dbg_rug',np.zeros((pw,pw)))-0.15)/0.6,0,1); Image.fromarray((q*255).astype(np.uint8)).resize((pw,pw)).save(out+'_aspereza.png')
Image.fromarray(img).save(out+'.png'); print(out,time.time()-t)
