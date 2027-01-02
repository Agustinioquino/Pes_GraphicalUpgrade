# (21/12 noche, q6o44g) V39 = piel v38c (ojos humedos, sombra con color de piel, brillo por zona) + pelo, barba y cejas v36 final (mg7osx): peinado 2026 parado y fisica propia de barba y cejas. La fisica se calcula de nuevo.
# TODO JUNTO (vista previa, NO es el juego): piel v36 (poros y aspereza por zona) + pelo v35 (fisica por zonas, 110 mil pelos, sombra y luz
# que siguen al movimiento) + cabeza, camara y cara moviendose con el gani. Vive en codigo39\.
#   correr_final39.py con MOV=rodillas | caida | correr -> salida\final\<MOV>39b_final_render_mio.mp4 (deslizada de rodillas, caida, carrera)
#   correr_final39.py          -> SEG (4) segundos del festejo -> salida\final\movimiento39b_final_render_mio.mp4 (y _lento)
# Variables: SEG, PW (pixeles por vista, 700), TRABAJOS (procesos, 1), VIENTO=1 (9 s: viento por etapas con la cabeza quieta, el sol gira y la piel transpira), NOMBRE.
# Se puede cortar y volver a correr: sigue donde quedo. Si cambia SEG se simula de nuevo en otra carpeta.
import sys, os, subprocess, time
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos'); PY=sys.executable; T=os.path.join(DAT,'v39')
d=lambda p: os.path.join(DAT,*p.split('/')); SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'final'); os.makedirs(SAL,exist_ok=True)
E=dict(os.environ,PESR=DAT,PYTHONUNBUFFERED='1')
for k in ('FT','ZETA','ZETA_L','KC','KREP','FRIC','VARF','VARW','FASEP','TRR','RAIZK','SUELTOS','YDEG','TREC','STR','FILL'): E.pop(k,None)      # la fisica v35 trae sus valores
subprocess.run([PY,os.path.join(AQUI,'correr39.py'),'preparar'],env=E,check=True)                                                              # texturas, cejas y poros de datos\v39 (si faltan)
s36=d('tmp/mr/strands_v36c.npz'); assert os.path.exists(s36)      # peinado 2026: lo arma 'preparar'
for k,v in dict(STR=s36,FILL=d('tmp/mr/fill_v36e.npz'),FACETEX=os.path.join(T,'face_bsm_v39.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),POROTEX=os.path.join(T,'poros_pendiente.npy'),
    IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='0.9',KCE='2.0',PHEO_BAR='0.40',GRIS_BAR='0.07',EARSAT='0.88',GPU='1',TURBF='0.5',BRISA='0.8',RAFAGA='1.5',MEZCLA='0.45').items(): E.setdefault(k,v)
#        segundos, gesto de la cara y cuanto, clips del juego (xN = repetir el ciclo)
MOVS=dict(rodillas=('4.3','smil_soft','0.9','run_4_4x2 dm_goal_Knee_slide01 dm_goal_Knee_slide01_loop'),
          caida=('4.8','zfx_ceno','0.85','run_3_3x1 fall_upbody_3_0_000_fallforward'),
          correr=('3.9','zfx_ceno','0.35','run_3_3x2 run_4_4x2 run_5_5x5'))
mov=os.environ.get('MOV',''); assert not mov or mov in MOVS, 'MOV puede ser: '+' '.join(MOVS)
vi=os.environ.get('VIENTO')=='1'; seg=os.environ.get('SEG','9' if vi else '4'); pw=E.setdefault('PW','700'); n=int(os.environ.get('TRABAJOS','1')); nom=os.environ.get('NOMBRE') or ('viento' if vi else 'movimiento')
if vi: E.update(WIND_TEST='1',PRUEBA37='1'); E.setdefault('VISTAS','tres cuartos,de cerca')          # viento por etapas (viento37.py), sol que gira y sudor
elif mov:                                                                                       # (22/12, Agustin 22:17 local) MOV=rodillas | caida | correr: clips del cuerpo del juego unidos por pista39.py
    seg,ge,pe,clips=MOVS[mov]; seg=os.environ.get('SEG',seg); nom=os.environ.get('NOMBRE') or mov; pista=os.path.join(SAL,'pista_%s39.npz'%mov); G_=d('tmp/gani')
    lista=os.path.join(AQUI,'pista_%s39.npz'%mov)                                       # recorrido ya armado (viene en el paquete); si no esta, se arma con los clips de datos\tmp\gani
    if os.path.exists(lista): pista=lista
    else: subprocess.run([PY,os.path.join(AQUI,'pista39.py'),pista,G_]+clips.split(),env=E,check=True)
    E.update(HEAD_GANI=pista,GESTO=d('face_gani/'+ge+'.gani'),GESTO_PESO=pe,GESTO_T0='0.5'); E.setdefault('CAMSUAVE','0.07')      # movimientos bruscos: la camara sigue mas pegada
    CAR='tres cuartos:fpx=1250,cy=1.725;perfil:fpx=1200,cy=1.72'                                 # toma un poco mas abierta: que entren la boca y la barba
    if mov=='caida': CAR='tres cuartos:yaw=-8,fpx=1080,cy=1.685;perfil:yaw=40,fpx=1060,cy=1.69,sunAz=-20;de cerca:yaw=20'; os.environ.get('CAMSUAVE') or E.update(CAMSUAVE='0.045')      # de costado se veia el cuello por adentro (la cabeza no tiene cuerpo)
    E.setdefault('VISTA_KW',CAR)
    if not os.path.exists(E['GESTO']): import shutil; shutil.copy(os.path.join(AQUI,ge+'.gani'),E['GESTO'])
else: E.setdefault('HEAD_GANI',d('tmp/gani/dml_end_timeup01_win_hug01_sub01.gani'))
nom+='39b'; SIM=os.path.join(SAL,'sim_%s_%ss'%(nom,seg)); os.makedirs(SIM,exist_ok=True)
t=time.time()
if not os.path.exists(os.path.join(SIM,'listo.txt')):
    subprocess.run([PY,os.path.join(AQUI,'fisica35.py'),SIM,seg],env=E,check=True); open(os.path.join(SIM,'listo.txt'),'w').write('ok'); print('FISICA en %.0f s'%(time.time()-t),flush=True)
if os.environ.get('SOLO_FISICA')=='1': print('solo fisica: lista en',SIM,flush=True); sys.exit(0)      # deja la fisica hecha; otra corrida sin SOLO_FISICA dibuja
t=time.time(); out=os.path.join(SAL,nom.replace('39b','40')+'_final_render_mio.mp4'); V=[PY,os.path.join(AQUI,'fisica35_video.py'),SIM,out]; mp=os.path.join(SIM,'fr'); mk=os.path.join(SIM,'pw.txt')
if os.path.exists(mp) and (open(mk).read() if os.path.exists(mk) else '')!=pw+'_v40': os.rename(mp,mp+'_%d'%int(time.time()))          # cuadros de otro tamano: se guardan aparte
open(mk,'w').write(pw+'_v40')
try: import imageio_ffmpeg; E.setdefault('FFMPEG',imageio_ffmpeg.get_ffmpeg_exe())
except Exception: pass
subprocess.run(V,env=dict(E,SOLO_CARAS='1'),check=True); print('REBOTE listo en %.0f s'%(time.time()-t),flush=True)
if n>1: E.setdefault('HILOS',str(max((os.cpu_count() or 4)//n,1)))
ps=[subprocess.Popen(V,env=dict(E,CUADROS='%d/%d'%(i,n))) for i in range(n)]
if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba (los cuadros hechos quedan, volver a correr sigue desde ahi)')
if n>1: subprocess.run(V,env=E,check=True)                                    # arma el video
print('CUADROS en %.0f s'%(time.time()-t)); print('VIDEO:',out)
