# (21/12 q6o44g) Lanzador del paquete render_pelo (vista previa del pelo de Messi, render mio, NO es el juego).
#   correr.py foto     -> salida/foto_comparar.png (foto de Messi 2026 | render con la misma luz)
#   correr.py gani     -> simula la fisica con el gani de la cabeza (9 s) y arma salida/fisica_gani_v28_render_mio.mp4 (+ _lento)
#   correr.py viento   -> prueba de viento larga (12 s, el viento cambia de lugar) y salida/fisica_viento_v28_render_mio.mp4
# TRABAJOS = cuantos procesos dibujan cuadros a la vez (por defecto: nucleos / 2, maximo segun la RAM). PW = ancho de cada vista.
import sys, os, subprocess, time, multiprocessing
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos')
SAL=os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'); os.makedirs(SAL,exist_ok=True)
PY=sys.executable; modo=sys.argv[1] if len(sys.argv)>1 else 'foto'
E=dict(os.environ); E['PESR']=DAT; E['PYTHONUNBUFFERED']='1'
try:
    import imageio_ffmpeg; E.setdefault('FFMPEG',imageio_ffmpeg.get_ffmpeg_exe())
except Exception: pass
d=lambda p: os.path.join(DAT,p)
E.setdefault('STR',d('tmp/mr/strands_v24.npz')); E.setdefault('FILL',d('tmp/mr/fill_v25c.npz'))
E.setdefault('FACETEX',d('tmp/ds/dl/face_bsm_alp_vista.png')); E.setdefault('SSSJ','1'); E.setdefault('PORES','1')
# fisica v29 (resorte frenado por la friccion entre pelos, sin temblor; cabeza del gani suavizada). FISICA=26 vuelve a la v28.
FV=os.environ.get('FISICA','31'); V29=FV in ('29','31')   # v31 = fisica31 (cada hebra gira desde la raiz, gravedad completa, se estira un poco)
FIS=(dict(SUELTOS='0.03',TURBF='0.5') if FV=='31' else dict(FT='3.6',FPOW='2',ZETA='1.3',ZETA_L='0.75',KW='2.0',SUELTOS='0.03',TURBF='0.5')) if V29 else dict(PLAST='1',KS='1.15',YIELD='40',KLO='0.75',DRAG='4',KJIT='0.08',KC='0.6',PR='0.6',TREC='3.5',GFREE='0.2',SUELTOS='0.03',TURBF='0.5')
SIMPY={'31':'fisica31.py','29':'fisica29.py'}.get(FV,'fisica26.py'); VER={'31':'v31','29':'v30'}.get(FV,'v28')
def ram_gb():
    try:
        import ctypes
        class M(ctypes.Structure): _fields_=[('l',ctypes.c_ulong),('m',ctypes.c_ulong),('t',ctypes.c_ulonglong),('a',ctypes.c_ulonglong)]+[('x%d'%i,ctypes.c_ulonglong) for i in range(5)]
        m=M(); m.l=ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.a/2**30
    except Exception:
        try: return os.sysconf('SC_AVPHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')/2**30
        except Exception: return 8.0
def run(args,env):
    t=time.time(); print('>',' '.join(os.path.basename(a) for a in args),flush=True)
    r=subprocess.run([PY]+args,env=env); print('  listo en %.0f s'%(time.time()-t),flush=True)
    if r.returncode: sys.exit('ERROR (codigo %d): mandale a Claude lo que salio arriba'%r.returncode)
def video(sim,nombre,fases):
    ev=dict(E); ev['FASES']=fases; ev.setdefault('PW','560'); out=os.path.join(SAL,nombre)
    run([os.path.join(AQUI,'fisica26_video.py'),sim,out],dict(ev,SOLO_CARAS='1'))
    n=int(os.environ.get('TRABAJOS') or max(1,min(multiprocessing.cpu_count()//2,int(ram_gb()//3.0))))
    print('dibujando cuadros con %d procesos (RAM libre %.0f GB)'%(n,ram_gb()),flush=True); t=time.time()
    ps=[subprocess.Popen([PY,os.path.join(AQUI,'fisica26_video.py'),sim,out],env=dict(ev,CUADROS='%d/%d'%(i,n))) for i in range(n)]
    bad=[p.wait() for p in ps]
    if any(bad): sys.exit('ERROR al dibujar cuadros: mandale a Claude lo que salio arriba')
    print('  cuadros listos en %.0f s'%(time.time()-t),flush=True)
    run([os.path.join(AQUI,'fisica26_video.py'),sim,out],ev)          # todos los cuadros estan: arma el mp4 y el lento
    print('VIDEO:',out)
if modo=='foto':
    ev=dict(E,TAG='')
    for k_,v_ in dict(KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.35',EARSAT='0.88',PEN='2.0,1.1,0.65').items(): ev.setdefault(k_,v_)
    ev['FACETEX']=os.environ.get('FACETEX',d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'))
    pw=os.environ.get('PW','560')
    run([os.path.join(AQUI,'foto.py'),SAL,pw,'foto_render:yaw=60,pitch=-6,sunAz=10,sunEl=50,fpx=1500,cy=1.70,cz=0.06'],ev)
    from PIL import Image
    a=Image.open(d('tmp/ds/ref046.jpg')).convert('RGB'); b=Image.open(os.path.join(SAL,'foto_render.png')).convert('RGB'); h=b.height
    a=a.resize((int(a.width*h/a.height),h)); c=Image.new('RGB',(a.width+b.width,h)); c.paste(a,(0,0)); c.paste(b,(a.width,0))
    c.save(os.path.join(SAL,'foto_comparar.png')); print('FOTO:',os.path.join(SAL,'foto_comparar.png'))
elif modo=='gani':
    sim=os.path.join(SAL,'sim_gani_'+VER); ev=dict(E,**FIS); ev['HEAD_GANI']=d('tmp/gani/dml_end_timeup01_win_hug01_sub01.gani'); ev.setdefault('BRISA','0.8'); ev.setdefault('RAFAGA','1.5')
    if not os.path.exists(os.path.join(sim,'frames.npy')): run([os.path.join(AQUI,SIMPY),sim,os.environ.get('SEGUNDOS','9')],ev)
    video(sim,'fisica_gani_%s_render_mio.mp4'%VER,'0:gani de la cabeza (festejo, corre y abraza), fisica '+VER)
elif modo=='viento':
    sim=os.path.join(SAL,'sim_viento_'+VER); ev=dict(E,**FIS); ev['WIND_TEST']='1'; ev.setdefault('BRISA','2.0'); ev.setdefault('RAFAGA','4.0')
    if not os.path.exists(os.path.join(sim,'frames.npy')): run([os.path.join(AQUI,SIMPY),sim,os.environ.get('SEGUNDOS','12')],ev)
    video(sim,'fisica_viento_%s_render_mio.mp4'%VER,'0:prueba de viento: cambia de lugar, fisica '+VER)
elif modo=='timelapse':                                            # 60 s: el sol da la vuelta y sube / baja dos veces, cara de frente y de perfil
    ev=dict(E)
    for k_,v_ in dict(KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.35',EARSAT='0.88',PEN='2.0,1.1,0.65').items(): ev.setdefault(k_,v_)
    ev['FACETEX']=os.environ.get('FACETEX',d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'))
    N=int(os.environ.get('CUADROS_TL','240')); pw=os.environ.get('PW','480'); tl=os.path.join(SAL,'timelapse')
    n=int(os.environ.get('TRABAJOS') or max(1,min(multiprocessing.cpu_count()//2,int(ram_gb()//2.5))))
    print('timelapse: %d cuadros clave, %d procesos (RAM libre %.0f GB)'%(N,n,ram_gb()),flush=True); t=time.time()
    ps=[subprocess.Popen([PY,os.path.join(AQUI,'timelapse29.py'),tl,pw,str(N),str(i),str(n)],env=ev) for i in range(n)]
    if any(p.wait() for p in ps): sys.exit('ERROR al dibujar el timelapse: mandale a Claude lo que salio arriba')
    print('  cuadros listos en %.0f s'%(time.time()-t),flush=True)
    out=os.path.join(SAL,'timelapse_luz_v29_frente_perfil_render_mio.mp4')
    subprocess.run([E.get('FFMPEG','ffmpeg'),'-y','-loglevel','error','-framerate',str(N/60.0),'-i',os.path.join(tl,'tl_%04d.jpg'),'-vf','minterpolate=fps=30:mi_mode=blend,format=yuv420p','-c:v','libx264','-crf','18',out],check=True)
    print('VIDEO:',out)
else: sys.exit('modo: foto, gani, viento o timelapse')
