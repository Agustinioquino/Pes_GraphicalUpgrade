# (21/12 noche, q6o44g) Lanzador de la vista previa v35: piel con poros y arrugas en el relieve + partes pesadas en la placa (Warp). NO es el juego.
#   correr35.py prueba     -> un cuadro con el procesador y el mismo con la placa: tiempos y diferencia (salida\v35)
#   correr35.py timelapse  -> CUADROS_TL cuadros clave (160), PW por vista (1080), TRABAJOS procesos -> salida\v35\timelapse_luz_v35_frente_perfil_render_mio.mp4
# No toca codigo\ ni las texturas originales: escribe datos\v35 y salida\v35.
import sys, os, subprocess, time, multiprocessing
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos')
SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'v35'); os.makedirs(SAL,exist_ok=True); PY=sys.executable; modo=sys.argv[1] if len(sys.argv)>1 else 'prueba'
d=lambda p: os.path.join(DAT,*p.split('/')); T=os.path.join(DAT,'v35'); os.makedirs(T,exist_ok=True)
E=dict(os.environ); E['PESR']=DAT; E['PYTHONUNBUFFERED']='1'
if not os.path.exists(os.path.join(T,'face_srm_v35.png')):
    subprocess.run([PY,os.path.join(AQUI,'piel35.py'),d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'),d('tmp/mr/orig/face_nrm.png'),d('tmp/mr/orig/face_srm.png'),T],check=True)
for k,v in dict(STR=d('tmp/mr/strands_v24.npz'),FILL=d('tmp/mr/fill_v25c.npz'),FACETEX=os.path.join(T,'face_bsm_v35.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),
    IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='1.5',KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.35',EARSAT='0.88',GPU='1').items(): E.setdefault(k,v)
assert os.path.exists(E['IRISTEX']), 'falta '+E['IRISTEX']
TL=os.path.join(AQUI,'timelapse35.py'); C=lambda out,pw,n,i,t,**k: subprocess.Popen([PY,TL,out,str(pw),str(n),str(i),str(t)],env=dict(E,**k))
if modo=='prueba':
    import numpy as np, shutil; from PIL import Image
    pw=os.environ.get('PW','540'); r={}
    for g in ('0',E['GPU']):                              # cuadros 0 y 6 de 12: el segundo es el tiempo real (el primero carga y compila)
        o=os.path.join(SAL,'prueba_gpu'+g); shutil.rmtree(o,ignore_errors=True); t=time.time(); print('--- GPU='+g,flush=True); assert C(o,pw,12,0,6,GPU=g).wait()==0; r[g]=o; print('total %.0f s'%(time.time()-t),flush=True)
    a,b=[np.asarray(Image.open(os.path.join(r[g],'tl_0006.jpg'))).astype(float) for g in r]; q=abs(a-b); print('diferencia: media %.2f  p99 %.1f  max %.0f (de 255)'%(q.mean(),np.percentile(q,99),q.max()))
elif modo=='timelapse':
    N=int(os.environ.get('CUADROS_TL','160')); pw=os.environ.get('PW','1080'); n=int(os.environ.get('TRABAJOS','4')); o=os.path.join(SAL,'cuadros_%s_%d'%(pw,N)); t=time.time()
    ps=[C(o,pw,N,i,n) for i in range(n)]
    if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba (los cuadros hechos quedan, volver a correr sigue desde ahi)')
    print('cuadros en %.0f s'%(time.time()-t),flush=True)
    try: import imageio_ffmpeg; ff=imageio_ffmpeg.get_ffmpeg_exe()
    except Exception: ff=os.environ.get('FFMPEG','ffmpeg')
    out=os.path.join(SAL,'timelapse_luz_v35_frente_perfil_render_mio.mp4'); seg=float(os.environ.get('SEG','60'))
    subprocess.run([ff,'-y','-loglevel','error','-framerate',str(N/seg),'-i',os.path.join(o,'tl_%04d.jpg'),'-vf','minterpolate=fps=30:mi_mode=blend,format=yuv420p','-c:v','libx264','-crf','16',out],check=True); print('VIDEO:',out)
