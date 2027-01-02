# (21/12 noche, q6o44g) Lanzador de la vista previa v36 = v35 + frente menos grumosa, entrecejo sin rojo, reflejo del ojo chico y esclerotica con color,
#   cejas de borde suave, menos pestanas de abajo y sombra del flequillo sin rayitas rojas,
#   microporos por zona en el brillo y aspereza distinta por zona de la cara (piel_detalle: ZPORO, ZMICRO, RZONA),
#   poros uno por uno con tamano, forma y cantidad propios de cada parte (poros_zonas.py -> datos\v36\poros_vista.png para mirarlos). Va en codigo36\ (copia de codigo35\ con prev4 / piel_detalle / piel36 / cejas36 nuevos). NO es el juego.
#   correr36.py comparar   -> imagen de cerca antes (v35) / ahora (v36): salida\v36\comparar_cerca_antes_ahora.png
#   correr36.py prueba     -> un cuadro con el procesador y el mismo con la placa: tiempos y diferencia (salida\v36)
#   correr36.py timelapse  -> CUADROS_TL cuadros clave (160), PW por vista (1080), TRABAJOS procesos -> salida\v36\timelapse_luz_v36_frente_perfil_render_mio.mp4
# No toca codigo\ ni las texturas originales: escribe datos\v36 y salida\v36.
import sys, os, subprocess, time, multiprocessing
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos')
SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'v36'); os.makedirs(SAL,exist_ok=True); PY=sys.executable; modo=sys.argv[1] if len(sys.argv)>1 else 'prueba'
d=lambda p: os.path.join(DAT,*p.split('/')); T=os.path.join(DAT,'v36'); os.makedirs(T,exist_ok=True)
E=dict(os.environ); E['PESR']=DAT; E['PYTHONUNBUFFERED']='1'
if not os.path.exists(os.path.join(T,'face_srm_v35.png')):
    subprocess.run([PY,os.path.join(AQUI,'piel36.py'),d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'),d('tmp/mr/orig/face_nrm.png'),d('tmp/mr/orig/face_srm.png'),T],check=True)
if not os.path.exists(os.path.join(T,'fill_v36.npz')): subprocess.run([PY,os.path.join(AQUI,'cejas36.py'),d('tmp/mr/fill_v25c.npz'),os.path.join(T,'fill_v36.npz')],check=True)
if not os.path.exists(os.path.join(T,'iris_messi_oscuro_1024.png')):
    import shutil; shutil.copy(os.path.join(DAT,'v35','iris_messi_oscuro_1024.png'),T)
for k,v in dict(STR=d('tmp/mr/strands_v24.npz'),FILL=os.path.join(T,'fill_v36.npz'),FACETEX=os.path.join(T,'face_bsm_v35.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),
    POROTEX=os.path.join(T,'poros_pendiente.npy'),IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='0.9',KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.35',EARSAT='0.88',GPU='1').items(): E.setdefault(k,v)
if not os.path.exists(E['POROTEX']): subprocess.run([PY,os.path.join(AQUI,'poros_zonas.py'),T],env=E,check=True)      # poros uno por uno, distintos en cada parte
assert os.path.exists(E['IRISTEX']), 'falta '+E['IRISTEX']
TL=os.path.join(AQUI,'timelapse35.py'); C=lambda out,pw,n,i,t,**k: subprocess.Popen([PY,TL,out,str(pw),str(n),str(i),str(t)],env=dict(E,**k))
if modo=='comparar':                                      # de cerca, antes (codigo35 + datos\v35) y ahora (esta carpeta): luz de costado, luz de frente y ojo solo
    from PIL import Image, ImageDraw
    pw=int(os.environ.get('PW','1000')); V5=os.path.join(DAT,'v35'); C5=os.path.join(RAIZ,'codigo35'); CE=os.path.join(AQUI,'cerca.py'); o=os.path.join(SAL,'cerca'); os.makedirs(o,exist_ok=True)
    import shutil; AN=os.path.join(AQUI,'antes')               # copia de codigo35 (no se toca) con dos retoques para poder dibujarla de cerca y leer su aspereza
    shutil.rmtree(AN,ignore_errors=True); shutil.copytree(C5,AN,ignore=shutil.ignore_patterns('__pycache__')); C5=AN
    for f,x,y in (('piel_detalle.py','nn = len(sel); sel = np','nn = len(sel)\n        if nn == 0: continue\n        sel = np'),('prev4.py',"kG=np.clip(pd['rough'],0.35,2.2)\n","kG=np.clip(pd['rough'],0.35,2.2); sc.dbg_rug=np.where(isskin,0.42*kG,0)[::ss,::ss]\n")):
        q=os.path.join(AN,f); b=open(q,encoding='utf-8').read(); assert y in b or b.count(x)==1 or 'if nn == 0' in b,f; open(q,'w',encoding='utf-8',newline='\n').write(b.replace(x,y))
    A=dict(E,PORESK='1.5',FILL=d('tmp/mr/fill_v25c.npz'),FACETEX=os.path.join(V5,'face_bsm_v35.png'),NRMTEX=os.path.join(V5,'face_nrm_v35.png'),SRMTEX=os.path.join(V5,'face_srm_v35.png'))
    L=[('cara',dict(AZ='40',EL='30',CY='1.675',YAW='15',FPX='2600',RUGO='1')),('mejilla_nariz',dict(AZ='50',EL='32',CY='1.665',YAW='25',FPX='4600')),('costado',dict(AZ='62',EL='34')),('frente',dict(AZ='25',EL='25')),('ojo',dict(AZ='25',EL='25',FPX='9000',CY='1.7045',YAW='-14')),('frente_pelo',dict(AZ='10',EL='30',CY='1.765',YAW='-5',FPX='5500'))]; w=[(n,q,k) for k,_ in L for n,q in (('antes',C5),('ahora',AQUI))]; tr=int(os.environ.get('TRABAJOS','2')); LL=dict(L)
    for i in range(0,len(w),tr):
        ps=[subprocess.Popen([PY,CE,q,os.path.join(o,k+'_'+n)],env=dict(A if n=='antes' else E,PW=str(pw),**LL[k])) for n,q,k in w[i:i+tr]]
        if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba')
    m=Image.new('RGB',(2*pw,(len(L)+1)*pw)); g=ImageDraw.Draw(m)
    for j,(k,_) in enumerate(L):
        for i,n in enumerate(('antes','ahora')): m.paste(Image.open(os.path.join(o,k+'_'+n+'.png')),(i*pw,j*pw)); g.text((i*pw+14,j*pw+10),n.upper()+' (render mio)',fill=(255,255,255),font_size=max(pw//32,10))
    r_=os.path.join(o,'cara_ahora_aspereza.png'); m.paste(Image.open(r_).convert('RGB').resize((pw,pw)),(pw,len(L)*pw)); m.paste(Image.open(os.path.join(o,'cara_antes_aspereza.png')).convert('RGB').resize((pw,pw)),(0,len(L)*pw))
    for i,n in enumerate(('ANTES','AHORA')): g.text((i*pw+14,len(L)*pw+10),n+': mapa de aspereza (oscuro = brilla, claro = mate)',fill=(255,255,255),font_size=max(pw//32,10))
    out=os.path.join(SAL,'comparar_cerca_antes_ahora.png'); m.save(out); print('IMAGEN:',out)
elif modo=='prueba':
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
    out=os.path.join(SAL,'timelapse_luz_v36_frente_perfil_render_mio.mp4'); seg=float(os.environ.get('SEG','60'))
    subprocess.run([ff,'-y','-loglevel','error','-framerate',str(N/seg),'-i',os.path.join(o,'tl_%04d.jpg'),'-vf','minterpolate=fps=30:mi_mode=blend,format=yuv420p','-c:v','libx264','-crf','16',out],check=True); print('VIDEO:',out)
