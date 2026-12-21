# (21/12 noche, q6o44g) Vista previa v37 (NO es el juego). Va en codigo37\ (copia de codigo36\ con estos archivos encima).
#   correr37.py comparar  -> de cerca, antes (v36) y ahora (v37): salida\v37\comparar_cerca_antes_ahora.png
#   correr37.py timelapse -> CUADROS_TL (160), PW (900), TRABAJOS (3) -> salida\v37\timelapse_clima_v37_frente_perfil_render_mio.mp4
#   correr37.py preparar  -> solo arma datos\v37 (texturas, cejas y poros). No toca codigo36\, datos\v36 ni las texturas originales.
import sys, os, subprocess, time
AQUI=os.path.dirname(os.path.abspath(__file__)); RAIZ=os.path.dirname(AQUI); DAT=os.environ.get('PESR') or os.path.join(RAIZ,'datos')
SAL=os.path.join(os.environ.get('SALIDA') or os.path.join(RAIZ,'salida'),'v37'); os.makedirs(SAL,exist_ok=True); PY=sys.executable; modo=sys.argv[1] if len(sys.argv)>1 else 'comparar'
d=lambda p: os.path.join(DAT,*p.split('/')); T=os.path.join(DAT,'v37'); os.makedirs(T,exist_ok=True)
E=dict(os.environ); E['PESR']=DAT; E['PYTHONUNBUFFERED']='1'
import hashlib; h_=hashlib.md5(open(os.path.join(AQUI,'piel36.py'),'rb').read()).hexdigest(); m_=os.path.join(T,'piel36.md5')      # si cambia piel36.py se rehacen las texturas
if not os.path.exists(os.path.join(T,'face_srm_v35.png')) or not os.path.exists(m_) or open(m_).read()!=h_:
    subprocess.run([PY,os.path.join(AQUI,'piel36.py'),d('tmp/ds/dl/face_bsm_alp_vista_tono12.png'),d('tmp/mr/orig/face_nrm.png'),d('tmp/mr/orig/face_srm.png'),T],check=True); open(m_,'w').write(h_)
if not os.path.exists(os.path.join(T,'fill_v36.npz')): subprocess.run([PY,os.path.join(AQUI,'cejas36.py'),d('tmp/mr/fill_v25c.npz'),os.path.join(T,'fill_v36.npz')],check=True)
if not os.path.exists(os.path.join(T,'iris_messi_oscuro_1024.png')):
    import shutil; shutil.copy(os.path.join(DAT,'v36','iris_messi_oscuro_1024.png'),T)
for k,v in dict(STR=d('tmp/mr/strands_v24.npz'),FILL=os.path.join(T,'fill_v36.npz'),FACETEX=os.path.join(T,'face_bsm_v35.png'),NRMTEX=os.path.join(T,'face_nrm_v35.png'),SRMTEX=os.path.join(T,'face_srm_v35.png'),
    POROTEX=os.path.join(T,'poros_pendiente.npy'),IRISTEX=os.path.join(T,'iris_messi_oscuro_1024.png'),SSSJ='1',PORES='1',PORESK='0.9',KCE='2.0',HTRT='0.35',HRK='1.8',HROUGH='0.42',PHEO_BAR='0.40',GRIS_BAR='0.07',EARSAT='0.88',GPU='1').items(): E.setdefault(k,v)
if not os.path.exists(E['POROTEX']): subprocess.run([PY,os.path.join(AQUI,'poros_zonas.py'),T],env=E,check=True)      # poros uno por uno, distintos en cada parte
assert os.path.exists(E['IRISTEX']), 'falta '+E['IRISTEX']
if modo=='comparar':                                      # de cerca, antes (codigo35 + datos\v35) y ahora (esta carpeta): luz de costado, luz de frente y ojo solo
    from PIL import Image, ImageDraw
    pw=int(os.environ.get('PW','1000')); V5=os.path.join(DAT,'v35'); C5=os.path.join(RAIZ,'codigo35'); CE=os.path.join(AQUI,'cerca.py'); o=os.path.join(SAL,'cerca'); os.makedirs(o,exist_ok=True)
    V6=os.path.join(DAT,'v36'); C5=os.path.join(RAIZ,'codigo36')          # antes = la vuelta anterior, sin tocarla
    A=dict(E,GRIS_BAR='0.35',FILL=os.path.join(V6,'fill_v36.npz'),POROTEX=os.path.join(V6,'poros_pendiente.npy'),FACETEX=os.path.join(V6,'face_bsm_v35.png'),NRMTEX=os.path.join(V6,'face_nrm_v35.png'),SRMTEX=os.path.join(V6,'face_srm_v35.png'))
    L=[('cara',dict(AZ='30',EL='30',CY='1.69',YAW='10',FPX='2600')),('boca_derecha',dict(AZ='30',EL='30',CY='1.655',YAW='25',FPX='5200')),('boca_izquierda',dict(AZ='-40',EL='45',CY='1.655',YAW='-20',FPX='5200')),('costado',dict(AZ='62',EL='34')),('ojo',dict(AZ='25',EL='25',FPX='9000',CY='1.7045',YAW='-14')),('barba',dict(AZ='40',EL='35',CY='1.66',YAW='45',FPX='3000'))]; w=[(n,q,k) for k,_ in L for n,q in (('antes',C5),('ahora',AQUI))]; tr=int(os.environ.get('TRABAJOS','2')); LL=dict(L)
    for i in range(0,len(w),tr):
        ps=[subprocess.Popen([PY,CE,q,os.path.join(o,k+'_'+n)],env=dict(A if n=='antes' else E,PW=str(pw),**LL[k])) for n,q,k in w[i:i+tr]]
        if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba')
    m=Image.new('RGB',(2*pw,len(L)*pw)); g=ImageDraw.Draw(m)
    for j,(k,_) in enumerate(L):
        for i,n in enumerate(('antes','ahora')): m.paste(Image.open(os.path.join(o,k+'_'+n+'.png')),(i*pw,j*pw)); g.text((i*pw+14,j*pw+10),n.upper()+' (render mio)',fill=(255,255,255),font_size=max(pw//32,10))
    out=os.path.join(SAL,'comparar_cerca_antes_ahora.png'); m.save(out); print('IMAGEN:',out)
if modo=='timelapse':                                     # 60 s: dia seco, sudor, nube, atardecer con luz volumetrica, lluvia, noche con reflector (clima37.py)
    N=int(os.environ.get('CUADROS_TL','160')); pw=os.environ.get('PW','900'); n=int(os.environ.get('TRABAJOS','3')); o=os.path.join(SAL,'clima_%s_%d'%(pw,N)); t=time.time(); CL=os.path.join(AQUI,'clima37.py')
    ps=[subprocess.Popen([PY,CL,o,pw,str(N),str(i),str(n)],env=E) for i in range(n)]
    if any([p.wait() for p in ps]): sys.exit('ERROR al dibujar: ver arriba (los cuadros hechos quedan, volver a correr sigue desde ahi)')
    print('cuadros en %.0f s'%(time.time()-t),flush=True)
    try: import imageio_ffmpeg; E.setdefault('FFMPEG',imageio_ffmpeg.get_ffmpeg_exe())
    except Exception: pass
    subprocess.run([PY,CL,'armar',o,str(N),os.path.join(SAL,'timelapse_clima_v37_frente_perfil_render_mio.mp4')],env=E,check=True)
