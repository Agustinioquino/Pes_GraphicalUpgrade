# (21/12 noche, q6o44g) V37 = v36 + bordes a 4x4, barba sin puntos dorados, tono de piel por zona, labios, sombra del parpado y de los pliegues de la boca.
# TODO JUNTO (vista previa, NO es el juego): piel v36 (poros y aspereza por zona) + pelo v35 (fisica por zonas, 110 mil pelos, sombra y luz
# que siguen al movimiento) + cabeza, camara y cara moviendose con el gani. Vive en codigo38\.
#   correr_final38.py          -> SEG (4) segundos del festejo -> salida\final\movimiento38_final_render_mio.mp4 (y _lento)
# Variables: SEG, PW (pixeles por vista, 700), TRABAJOS (procesos, 1), VIENTO=1 (9 s: viento por etapas con la cabeza quieta, el sol gira y la piel transpira), NOMBRE.
# Se puede cortar y volver a correr: sigue donde quedo. Si cambia SEG se simula de nuevo en otra carpeta.
import sys, os, subprocess, time
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos'); PY=sys.executable; T=os.path.join(DAT,'v38')
d=lambda p: os.path.join(DAT,*p.split('/')); SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'final'); os.makedirs(SAL,exist_ok=True)
E=dict(os.environ,PESR=DAT,PYTHONUNBUFFERED='1')
for k in ('FT','ZETA','ZETA_L','KC','KREP','FRIC','VARF','VARW','FASEP','TRR','RAIZK','SUELTOS','YDEG','TREC','STR','FILL'): E.pop(k,None)      # la fisica v35 trae sus valores
subprocess.run([PY,os.path.join(AQUI,'correr38.py'),'preparar'],env=E,check=True)                                                              # texturas, cejas y poros de datos\v38 (si faltan)
s34=d('tmp/mr/strands_v34.npz')
if not os.path.exists(s34): subprocess.run([PY,os.path.join(AQUI,'groom34.py'),d('tmp/mr/strands_v24.npz'),s34],env=E,check=True)
for k,v in dict(STR=s34,FILL=os.path.join(T,'fill_v36.npz'),FACETEX=os.path.join(T,'face_bsm_v35.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),POROTEX=os.path.join(T,'poros_pendiente.npy'),
    IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='0.9',KCE='2.0',PHEO_BAR='0.40',GRIS_BAR='0.07',EARSAT='0.88',GPU='1',TURBF='0.5',BRISA='0.8',RAFAGA='1.5',MEZCLA='0.45').items(): E.setdefault(k,v)
vi=os.environ.get('VIENTO')=='1'; seg=os.environ.get('SEG','9' if vi else '4'); pw=E.setdefault('PW','700'); n=int(os.environ.get('TRABAJOS','1')); nom=os.environ.get('NOMBRE') or ('viento' if vi else 'movimiento')
if vi: E.update(WIND_TEST='1',PRUEBA37='1'); E.setdefault('VISTAS','tres cuartos,de cerca')          # viento por etapas (viento37.py), sol que gira y sudor
else: E.setdefault('HEAD_GANI',d('tmp/gani/dml_end_timeup01_win_hug01_sub01.gani'))
nom+='38'; SIM=os.path.join(SAL,'sim_%s_%ss'%(nom,seg)); vieja=os.path.join(SAL,'sim_%s_%ss'%(nom[:-2],seg)); os.makedirs(SIM,exist_ok=True)
if os.path.exists(os.path.join(vieja,'listo.txt')) and not os.path.exists(os.path.join(SIM,'listo.txt')):          # la fisica no cambio: se reusa la que ya esta hecha
    import shutil
    for f in sorted(os.listdir(vieja),key=lambda f:f=='listo.txt'):
        if os.path.isfile(os.path.join(vieja,f)) and f!='pw.txt': shutil.copy2(os.path.join(vieja,f),SIM)
t=time.time(); t=time.time()
if not os.path.exists(os.path.join(SIM,'listo.txt')):
    subprocess.run([PY,os.path.join(AQUI,'fisica35.py'),SIM,seg],env=E,check=True); open(os.path.join(SIM,'listo.txt'),'w').write('ok'); print('FISICA en %.0f s'%(time.time()-t),flush=True)
t=time.time(); out=os.path.join(SAL,nom+'_final_render_mio.mp4'); V=[PY,os.path.join(AQUI,'fisica35_video.py'),SIM,out]; mp=os.path.join(SIM,'fr'); mk=os.path.join(SIM,'pw.txt')
if os.path.exists(mp) and (open(mk).read() if os.path.exists(mk) else '')!=pw: os.rename(mp,mp+'_%d'%int(time.time()))          # cuadros de otro tamano: se guardan aparte
open(mk,'w').write(pw)
try: import imageio_ffmpeg; E.setdefault('FFMPEG',imageio_ffmpeg.get_ffmpeg_exe())
except Exception: pass
subprocess.run(V,env=dict(E,SOLO_CARAS='1'),check=True); print('REBOTE listo en %.0f s'%(time.time()-t),flush=True)
if n>1: E.setdefault('HILOS',str(max((os.cpu_count() or 4)//n,1)))
ps=[subprocess.Popen(V,env=dict(E,CUADROS='%d/%d'%(i,n))) for i in range(n)]
if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba (los cuadros hechos quedan, volver a correr sigue desde ahi)')
if n>1: subprocess.run(V,env=E,check=True)                                    # arma el video
print('CUADROS en %.0f s'%(time.time()-t)); print('VIDEO:',out)
