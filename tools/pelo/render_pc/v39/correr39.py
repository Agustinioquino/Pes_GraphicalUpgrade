# (21/12 noche, q6o44g) Vista previa v38 (NO es el juego). Va en codigo39\ (copia de codigo36\ con estos archivos encima).
#   correr39.py luces    -> cara y perfil con 8 luces: salida\v39\luces_v39_render_mio.png (y _celular.jpg)
#   correr39.py timelapse -> CUADROS_TL (160), PW (900), TRABAJOS (2) -> salida\v39\timelapse_clima_v39_frente_perfil_render_mio.mp4
#   correr39.py preparar  -> solo arma datos\v39 (texturas, cejas y poros). No toca codigo36\, datos\v36 ni las texturas originales.
import sys, os, subprocess, time
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos')
SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'v39'); os.makedirs(SAL,exist_ok=True); PY=sys.executable; modo=sys.argv[1] if len(sys.argv)>1 else 'luces'
d=lambda p: os.path.join(DAT,*p.split('/')); T=os.path.join(DAT,'v39'); os.makedirs(T,exist_ok=True)
E=dict(os.environ); E['PESR']=DAT; E['PYTHONUNBUFFERED']='1'
import hashlib; h_=hashlib.md5(open(os.path.join(AQUI,'piel36.py'),'rb').read()).hexdigest(); m_=os.path.join(T,'piel36.md5')      # si cambia piel36.py se rehacen las texturas
if not os.path.exists(os.path.join(T,'face_srm_v35.png')) or not os.path.exists(m_) or open(m_).read()!=h_:
    subprocess.run([PY,os.path.join(AQUI,'piel36.py'),d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'),d('tmp/mr/orig/face_nrm.png'),d('tmp/mr/orig/face_srm.png'),T],check=True); open(m_,'w').write(h_)
if not os.path.exists(d('tmp/mr/strands_v34.npz')): subprocess.run([PY,os.path.join(AQUI,'groom34.py'),d('tmp/mr/strands_v24.npz'),d('tmp/mr/strands_v34.npz')],env=E,check=True)
if not os.path.exists(d('tmp/mr/strands_v36c.npz')): subprocess.run([PY,os.path.join(AQUI,'groom36.py'),d('tmp/mr/strands_v34.npz'),d('tmp/mr/strands_v36c.npz')],env=E,check=True)      # peinado 2026, parado (hilo mg7osx)
hc=hashlib.md5(b''.join(open(os.path.join(AQUI,f),'rb').read() for f in ('cejas36.py','ceja_forma36.py','barba_forma36.py'))).hexdigest(); mc=os.path.join(T,'cejas.md5')      # (v36d) cejas con la forma de la textura original
if not os.path.exists(d('tmp/mr/fill_v36e.npz')) or not os.path.exists(mc) or open(mc).read()!=hc:
    subprocess.run([PY,os.path.join(AQUI,'cejas36.py'),d('tmp/mr/fill_v25c.npz'),d('tmp/mr/fill_v36_base.npz')],env=E,check=True)
    subprocess.run([PY,os.path.join(AQUI,'ceja_forma36.py'),d('tmp/mr/fill_v36_base.npz'),d('tmp/mr/out/tex/face_bsm_alp.png'),d('tmp/mr/fill_v36d.npz')],env=E,check=True)
    subprocess.run([PY,os.path.join(AQUI,'barba_forma36.py'),d('tmp/mr/fill_v36d.npz'),d('tmp/mr/fill_v36e.npz')],env=dict(E,FACETEX=d('tmp/mr/out/tex/face_bsm_alp.png')),check=True); open(mc,'w').write(hc)
if not os.path.exists(os.path.join(T,'iris_messi_oscuro_1024.png')):
    import shutil; shutil.copy(os.path.join(DAT,'v36','iris_messi_oscuro_1024.png'),T)
for k,v in dict(STR=d('tmp/mr/strands_v36c.npz'),FILL=d('tmp/mr/fill_v36e.npz'),FACETEX=os.path.join(T,'face_bsm_v39.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),
    POROTEX=os.path.join(T,'poros_pendiente.npy'),IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='0.9',KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.07',EARSAT='0.88',GPU='1').items(): E.setdefault(k,v)
for v_ in ('v38','v37','v36'):                                  # los poros no cambiaron: se copian de la vuelta anterior
    if not os.path.exists(E['POROTEX']) and os.path.exists(os.path.join(DAT,v_,'poros_pendiente.npy')): import shutil; shutil.copy(os.path.join(DAT,v_,'poros_pendiente.npy'),E['POROTEX'])
if not os.path.exists(E['POROTEX']): subprocess.run([PY,os.path.join(AQUI,'poros_zonas.py'),T],env=E,check=True)      # poros uno por uno, distintos en cada parte
fn=os.path.join(T,'nuca.md5'); hn=h_+hc+hashlib.md5(open(os.path.join(AQUI,'nuca_tex36.py'),'rb').read()+open(os.path.join(AQUI,'tono40.py'),'rb').read()).hexdigest()   # nuca sin la punta en V y patilla que se pierde: textura + mascara
if not os.path.exists(os.path.join(T,'face_bsm_v39_mascara.png')) or not os.path.exists(fn) or open(fn).read()!=hn:
    subprocess.run([PY,os.path.join(AQUI,'tono40.py'),os.path.join(T,'face_bsm_v35.png'),os.path.join(T,'face_bsm_v40.png')],env=E,check=True)      # (22/12) color de la piel medido contra fotos al sol
    subprocess.run([PY,os.path.join(AQUI,'nuca_tex36.py'),os.path.join(T,'face_bsm_v40.png'),os.path.join(T,'face_bsm_v39.png')],env=dict(E,FILL=d('tmp/mr/fill_v36e.npz')),check=True); open(fn,'w').write(hn)
assert os.path.exists(E['IRISTEX']), 'falta '+E['IRISTEX']
if modo=='luces' or modo=='timelapse':                     # el dibujo es clima39.py: piel v38 + pelo, barba y cejas v36 (fisica35_video.py), cabeza quieta
    pw=os.environ.get('PW','900'); n=int(os.environ.get('TRABAJOS','2')); N=8 if modo=='luces' else int(os.environ.get('CUADROS_TL','160')); o=os.path.join(SAL,'lucesd_'+pw if modo=='luces' else 'climad_%s_%d'%(pw,N)); t=time.time(); CL=os.path.join(AQUI,'clima39.py'); m2='luces' if modo=='luces' else 'tiempo'
    subprocess.run([PY,CL,m2,o,pw,str(N)],env=dict(E,SOLO_CARAS='1'),check=True)                       # una vez: el rebote de luz entre los pelos
    ps=[subprocess.Popen([PY,CL,m2,o,pw,str(N),str(i),str(n)],env=E) for i in range(n)]
    if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba (los cuadros hechos quedan, volver a correr sigue desde ahi)')
    print('cuadros en %.0f s'%(time.time()-t),flush=True)
if modo=='luces':
    from PIL import Image
    im=[Image.open(os.path.join(o,'cl_%04d.jpg'%i)) for i in range(8)]; w,h=im[0].size; m=Image.new('RGB',(2*w,4*h))
    for i,x in enumerate(im): m.paste(x,(i%2*w,i//2*h))
    f=os.path.join(SAL,'luces_v40b_render_mio.png'); m.save(f); c=Image.new('RGB',(w,8*h)); [c.paste(x,(0,i*h)) for i,x in enumerate(im)]; c.resize((1080,8*h*1080//w),Image.LANCZOS).save(f[:-4]+'_celular.jpg',quality=90); print('IMAGEN:',f)
if modo=='timelapse':                                     # 60 s: dia seco, sudor, nube, atardecer con luz volumetrica, lluvia, noche con reflector
    try: import imageio_ffmpeg; E.setdefault('FFMPEG',imageio_ffmpeg.get_ffmpeg_exe())
    except Exception: pass
    subprocess.run([PY,CL,'armar',o,str(N),os.path.join(SAL,'timelapse_clima_v40b_frente_perfil_render_mio.mp4')],env=E,check=True)
