# PES21 FX (04/12/2026) - TEXTURA DE TORSO PROPIA para UN jugador (pedido de Agustin 03/12 23:49: "con la opcion de cargar una
# textura de torso propia para cada jugador").
# Arma, a partir del modelo unico (cuerpo_u_N.fmdl), una copia para ese jugador:
#   - el material del torso pasa a llamarse torso_propio (CuerpoPropio 0.4 solo le cambia la textura a un material que se llame
#     torso_mat: asi esta copia CONSERVA la suya; los brazos siguen recibiendo la piel de la cara y el tono de Apariencia);
#   - su Base_Tex_SRGB apunta a /Assets/pes16/model/character/cuerpo/sourceimages/torso_<id>_bsm.tga (el juego lee el .ftex);
#   - la imagen (png / jpg / tga / dds / ftex, del mismo tamano que torso_N_bsm o se escala) se guarda como torso_<id>_bsm.ftex
#     con el formato y los mips de la plantilla (torso_N_bsm.ftex del juego).
# Despues: los dos archivos van a livecpk\TorsoBody\Asset\model\character\cuerpo\#Win\cuerpo_propio_<id>.fmdl y
# ...\cuerpo\sourceimages\#windx11\torso_<id>_bsm.ftex, y en modules\cuerpo_propio.txt una linea
#   <id> = /Assets/pes16/model/character/cuerpo/cuerpo_propio_<id>.fmdl
# Uso: python3 torso_propio.py <cuerpo_u_N.fmdl> <id> <imagen> <plantilla torso_N_bsm.ftex> <carpeta de salida>
import sys, os, io
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), os.path.join(HERE, "..", "..", ".."), os.path.join(HERE, "..", "..", "..", "torsobody")]
from fmdl_edit import FmdlEdit
from ftex import Ftex
from make_texture_pack import decode, encode_chain

CARPETA = "/Assets/pes16/model/character/cuerpo/sourceimages/"

def leer_imagen(ruta, W, H):
    if ruta.lower().endswith(".ftex"):
        rgba = decode(Ftex(open(ruta, "rb").read()))
    else:
        from PIL import Image
        im = Image.open(ruta); im.load(); rgba = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
    if rgba.shape[:2] != (H, W):
        from PIL import Image
        im = Image.fromarray(np.clip(np.round(rgba * 255), 0, 255).astype(np.uint8), "RGBA").resize((W, H), Image.LANCZOS)
        rgba = np.asarray(im, dtype=np.float32) / 255.0
    return rgba

def armar(modelo, ident, imagen, plantilla, salida, log=print):
    ident = int(ident); os.makedirs(salida, exist_ok=True)
    e = FmdlEdit(modelo); inst = e.instancias()
    assert "torso_mat" in inst and "arm_mat" in inst, "no es el modelo unico (falta torso_mat o arm_mat)"
    i = inst.index("torso_mat")
    nombre = "torso_%d_bsm" % ident
    e.poner_textura("torso_mat", "Base_Tex_SRGB", nombre + ".tga", CARPETA)
    import struct
    nom, pad, mat, ntex, npar, ftex, fpar = struct.unpack_from("<HHHBBHH", e.b0[4], 16 * i)
    struct.pack_into("<HHHBBHH", e.b0[4], 16 * i, e.cadena("torso_propio"), pad, mat, ntex, npar, ftex, fpar)
    destino = os.path.join(salida, "cuerpo_propio_%d.fmdl" % ident); e.save(destino)
    f = FmdlEdit(destino); assert f.instancias()[i] == "torso_propio" and dict(f.texturas(i))["Base_Tex_SRGB"] == CARPETA + nombre + ".tga"
    assert [t for t in f.texturas(i) if t[0] != "Base_Tex_SRGB"] == [t for t in FmdlEdit(modelo).texturas(i) if t[0] != "Base_Tex_SRGB"]
    F = Ftex(open(plantilla, "rb").read())
    F.mips = encode_chain(F, leer_imagen(imagen, F.w, F.h))
    open(os.path.join(salida, nombre + ".ftex"), "wb").write(F.to_bytes(chunk=65536, small_first=True))
    log("listo: %s (material del torso = torso_propio, textura %s%s.tga) y %s.ftex (%dx%d, formato %d, %d mips)" %
        (destino, CARPETA, nombre, nombre, F.w, F.h, F.fmt, len(F.mips)))
    log("linea para modules\\cuerpo_propio.txt:  %d = /Assets/pes16/model/character/cuerpo/cuerpo_propio_%d.fmdl" % (ident, ident))

if __name__ == "__main__":
    armar(*sys.argv[1:6])
