# arma /tmp/pc/render_pelo: codigo con rutas relativas + datos partidos en trozos de 24 MB
import os, re, shutil, hashlib, glob
D='/tmp/pc/render_pelo'; shutil.rmtree(D,ignore_errors=True); os.makedirs(D+'/codigo'); os.makedirs(D+'/datos')
H='/home/user/Pes_GraphicalUpgrade/tools/pelo/hebras_modelo'; T='/home/user/Pes_GraphicalUpgrade/tools'
code={'prev2.py':'/tmp/mr/scr/prev2.py','prev3.py':H+'/prev3.py','prev4.py':H+'/prev4.py','piel_detalle.py':H+'/piel_detalle.py',
      'fisica26.py':H+'/fisica26.py','fisica29.py':H+'/fisica29.py','timelapse29.py':H+'/timelapse29.py','fisica26_video.py':H+'/fisica26_video.py','foto.py':'/tmp/ds/still.py',
      'fmdl.py':T+'/fox/fmdl.py','subdividir_publico.py':T+'/crowd/subdividir_publico.py','make_fpk_sin_short.py':T+'/sincamiseta/make_fpk_sin_short.py',
      'gani_cuerpo.py':T+'/gani_cuerpo.py','gani_cara.py':T+'/gani_cara.py','foxhash.py':T+'/foxhash.py','gani_escribir.py':T+'/gani_escribir.py'}
HDR="import os as _os_pr; _PR=(_os_pr.environ.get('PESR') or _os_pr.path.join(_os_pr.path.dirname(_os_pr.path.dirname(_os_pr.path.abspath(__file__))),'datos')).replace('\\\\','/')   # (paquete render_pelo) raiz de los datos\n"
for n,src in code.items():
    s=open(src,encoding='utf-8').read()
    s=re.sub(r"(['\"])/tmp/",r"_PR+\1/tmp/",s)
    s=re.sub(r"(['\"])/home/user/Pes_GraphicalUpgrade",r"_PR+\1/repo",s)
    lines=s.split('\n'); i=0
    while i<len(lines) and (lines[i].startswith('#') or lines[i].startswith('from __future__') or lines[i].strip()=='' or lines[i].startswith('"""') ): 
        if lines[i].startswith('"""'): break
        i+=1
    lines.insert(i,HDR.rstrip('\n')); open(D+'/codigo/'+n,'w',encoding='utf-8',newline='\n').write('\n'.join(lines))
data=['/tmp/mr/strands_v24.npz','/tmp/mr/fill_v25c.npz','/tmp/ds/dl/face_bsm_alp_vista.png','/tmp/ds/dl/face_bsm_alp_vista_tono.png','/tmp/ds/dl/face_bsm_alp_vista_tono12.png','/tmp/ds/doble7.npz','/tmp/ds/ref046.jpg',
      '/tmp/gani/dml_end_timeup01_win_hug01_sub01.gani','/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png','/tmp/mr/out/tex/face_bsm_alp.png']+sorted(glob.glob('/tmp/mr/orig/face_high.fmdl')+['/tmp/mr/orig/'+x for x in ('face_nrm.png','face_srm.png','hair_high.fmdl','hair_parts_bsm.png','hair_parts_bsm_alp.png')])
data+=['/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/'+x for x in ('pes_face_pores.dds','pes_face_pores2.dds','pes_face_zones.dds','pes_skin_crepe.dds','pes_skin_forehead.dds','pes_skin_lips.dds','pes_skin_neck.dds','pes_skin_pores_large.dds','pes_skin_pores_round.dds')]
data+=['/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/pes_wrinkle_depth_a.dds','/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/pes_wrinkle_depth_b.dds']
man=[]; CH=24_000_000
def pixmd(f):
    if not f.lower().endswith(('.png','.jpg')): return '-'
    from PIL import Image; import numpy as _n; return hashlib.md5(_n.asarray(Image.open(f)).tobytes()).hexdigest()
for f in data:
    rel=f.replace('/home/user/Pes_GraphicalUpgrade','/repo').lstrip('/'); b=open(f,'rb').read(); md=hashlib.md5(b).hexdigest()
    if len(b)<=CH:
        os.makedirs(os.path.dirname(D+'/datos/'+rel),exist_ok=True); open(D+'/datos/'+rel,'wb').write(b); man.append('%s %s 1 %s'%(md,rel,pixmd(f)))
    else:
        n=(len(b)+CH-1)//CH; os.makedirs(D+'/datos/partes',exist_ok=True)
        for k in range(n): open(D+'/datos/partes/%s.parte%02d'%(rel.replace('/','__'),k),'wb').write(b[k*CH:(k+1)*CH])
        man.append('%s %s %d'%(md,rel,n))
import shutil as _sh
for _f in os.listdir('/tmp/pc/extra'): _sh.copy('/tmp/pc/extra/'+_f,D+'/codigo/'+_f)
open(D+'/datos/lista.txt','w',newline='\n').write('\n'.join(man)+'\n')
print('\n'.join(man))

# bats
for _f in ('instalar.bat','foto.bat','gani.bat','viento.bat','LEEME.txt'): shutil.copy('/tmp/pc/'+_f,D+'/'+_f)   # bats
