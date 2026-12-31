"""medir_foto.py: mide un render nuestro contra una foto real con MediaPipe Face Landmarker (Google, Apache 2.0), version 11 del render de Messi.

Agustin 25/12: "la foto real esta un poco desde arriba y la cara mirando para abajo", "la forma de los ojos, las cejas, y las arrugas, de la nariz tambien". Medir la foto a ojo, como si
fuera de frente, dio una sonrisa equivocada. Aca una red lee 478 puntos de la cara y 52 gestos en la foto y en el render, y con el mapa de posiciones del render (escena.py mapa=1) cada punto
se pasa a la malla. De ahi salen: la camara de la foto (toma risa_foto de escena.py), cuanto le falta a cada zona para caer donde cae en la foto, y el color zona por zona.

Hace falta (no va al repositorio):  pip install mediapipe  (y libegl1 en Linux)  y el modelo face_landmarker.task (3.7 MB) de
https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task

Uso:
  python medir_foto.py leer <face_landmarker.task> <salida_dir> foto1 [foto2 ...]      -> <salida_dir>/<nombre>.npz con puntos, gestos y pose
  python medir_foto.py camara <foto.npz> <render.npz> <render_mapa.npy> [distancia_m]    -> camara de la foto y lo que falta por zona, en mm
  python medir_foto.py color <foto.png> <foto.npz> <render.png> <render.npz>             -> color lineal de las mismas zonas en los dos
Los pesos de la sonrisa (sonrisa_ict.SONRISA) se resolvieron con lo que falta por zona y el movimiento que da cada gesto escaneado en esos puntos (minimos cuadrados con tope 0 a 1).
"""
import os
import sys

import numpy as np


def leer(modelo, sal, rutas):
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    from PIL import Image, ImageOps

    det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=python.BaseOptions(model_asset_path=modelo), output_face_blendshapes=True, output_facial_transformation_matrixes=True, num_faces=1, min_face_detection_confidence=0.3))
    for ruta in rutas:
        im = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")
        im2 = im.resize((im.width * 2, im.height * 2), Image.LANCZOS) if max(im.size) < 900 else im          # las fotos chicas se leen mejor al doble
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(np.asarray(im2, dtype=np.uint8))))
        nom = os.path.splitext(os.path.basename(ruta))[0]
        if not r.face_landmarks:
            print(nom, im.size, "SIN CARA")
            continue
        L = np.array([[p.x * im.width, p.y * im.height, p.z * im.width] for p in r.face_landmarks[0]])      # en pixeles de la foto original
        B = {c.category_name: c.score for c in r.face_blendshapes[0]}
        M = np.array(r.facial_transformation_matrixes[0])
        R = M[:3, :3] / np.cbrt(np.linalg.det(M[:3, :3]))
        # OJO: estos angulos suponen una camara cercana; en un render con teleobjetivo salen achicados. Sirven para comparar entre fotos, la camara buena la da "camara"
        cab, gui, rol = np.degrees(np.arcsin(-R[1, 2])), np.degrees(np.arctan2(R[0, 2], R[2, 2])), np.degrees(np.arctan2(R[1, 0], R[1, 1]))
        np.savez(os.path.join(sal, nom + ".npz"), L=L, M=M, nombres=np.array(list(B)), valores=np.array(list(B.values())), tam=np.array(im.size))
        print("%s %dx%d  cabeceo %.1f (+ = mira hacia abajo)  giro %.1f  rol %.1f" % (nom, im.width, im.height, cab, gui, rol))
        print("   " + "  ".join("%s %.2f" % (n, v) for n, v in sorted(B.items()) if v > 0.08 and n != "_neutral"))


def camara(p_foto, p_render, p_mapa, DIST=1.5):
    from scipy.optimize import least_squares

    A, B, MAPA = np.load(p_foto), np.load(p_render), np.load(p_mapa)
    La, Lb = A["L"][:, :2], B["L"][:, :2]
    H, W = MAPA.shape[:2]
    k_ = W / B["tam"][0]
    X = np.full((len(Lb), 3), np.nan)
    for i, (u, v) in enumerate(Lb * k_):
        a, b = int(round(v - 0.5)), int(round(u - 0.5))
        if 1 <= a < H - 1 and 1 <= b < W - 1:
            p = MAPA[a - 1:a + 2, b - 1:b + 2].reshape(-1, 3)
            if np.isfinite(p).all() and np.ptp(p[:, 2]) < 0.012:           # sin saltos de profundidad (borde de la cara, nariz contra mejilla)
                X[i] = p.mean(0)
    ok = np.isfinite(X[:, 0])
    # puntos que no dependen del gesto: ojos (puntas), puente y lomo de la nariz, frente, entrecejo, sienes; la boca y las mejillas quedan afuera
    firmes = [33, 133, 362, 263, 168, 6, 197, 195, 5, 4, 1, 151, 9, 8, 10, 109, 338, 67, 297, 54, 284, 21, 251, 130, 359, 243, 463, 114, 343, 188, 412, 174, 399, 236, 456, 198, 420, 131, 360, 49, 279, 48, 278, 2, 98, 327, 468, 473]
    I = np.array([i for i in firmes if ok[i]])
    print("puntos con posicion: %d de %d; firmes usados: %d" % (ok.sum(), len(ok), len(I)))
    c0 = X[I].mean(0)

    def proy(p, P3):
        g, a, r, s, tx, ty, inv_d = p
        g, a, r = np.radians([g, a, r])
        d = np.array([np.sin(g) * np.cos(a), np.sin(a), np.cos(g) * np.cos(a)])           # de la cara hacia la camara (igual que direccion() de escena.py)
        der = np.cross([0, 1.0, 0], d); der /= np.linalg.norm(der)
        arr = np.cross(d, der)
        der, arr = np.cos(r) * der + np.sin(r) * arr, -np.sin(r) * der + np.cos(r) * arr      # rol de la camara
        q = P3 - c0
        z = q @ d                                                                           # + = mas cerca de la camara
        k = 1.0 / (1.0 - z * inv_d)                                                         # perspectiva: lo cercano se agranda
        return np.stack([tx + s * k * (q @ der), ty - s * k * (q @ arr)], 1)

    def res(p, fijo_d=None):
        if fijo_d is not None:
            p = np.r_[p, fijo_d]
        return (proy(p, X[I]) - La[I]).ravel()

    s0 = np.linalg.norm(La[473] - La[468]) / 0.0578
    mejor = None
    for inv_d in (0.0, 1 / 3.0, 1 / 1.5, 1 / 1.0, 1 / 0.7, 1 / 0.5, 1 / 0.4):
        r = least_squares(res, [0, 5, 0, s0, La[I, 0].mean(), La[I, 1].mean()], args=(inv_d,))
        e = np.sqrt((r.fun ** 2).reshape(-1, 2).sum(1)) / s0 * 1000
        print("distancia %5s m: giro %6.2f alto %6.2f rol %6.2f  escala %.1f px/m  error medio %.2f mm, peor %.2f" % ("inf" if inv_d == 0 else "%.2f" % (1 / inv_d), r.x[0], r.x[1], r.x[2], r.x[3], e.mean(), e.max()))
        if mejor is None or e.mean() < mejor[0]:
            mejor = (e.mean(), inv_d, r.x)
    r = least_squares(res, np.r_[mejor[2], mejor[1]])
    e = np.sqrt((r.fun ** 2).reshape(-1, 2).sum(1)) / s0 * 1000
    print("libre: giro %.2f alto %.2f rol %.2f escala %.1f distancia %s  error medio %.2f mm" % (r.x[0], r.x[1], r.x[2], r.x[3], "inf" if abs(r.x[6]) < 1e-3 else "%.2f m" % (1 / r.x[6]), e.mean()))
    r = least_squares(res, mejor[2], args=(1 / DIST,))
    p = np.r_[r.x, 1 / DIST]
    g, a_, ro, s_, tx, ty, _ = p
    gr, ar_, rr = np.radians([g, a_, ro])
    d = np.array([np.sin(gr) * np.cos(ar_), np.sin(ar_), np.cos(gr) * np.cos(ar_)])
    der = np.cross([0, 1.0, 0], d); der /= np.linalg.norm(der); arr = np.cross(d, der)
    der, arr = np.cos(rr) * der + np.sin(rr) * arr, -np.sin(rr) * der + np.cos(rr) * arr
    Wf, Hf = A["tam"]
    mira = c0 + der * (Wf / 2 - tx) / s_ + arr * (ty - Hf / 2) / s_
    print("CAMARA a %.2f m: giro=%.2f, alto=%.2f, rol=%.2f, mira=(%.4f, %.4f, %.4f), ancho=%.4f, forma=%d / %d" % (DIST, g, a_, ro, mira[0], mira[1], mira[2], Wf / s_, Hf, Wf))
    Q = proy(p, np.nan_to_num(X))
    D = (La - Q) / s_ * 1000                                    # lo que le falta a cada punto nuestro para caer donde cae en la foto, en mm sobre la imagen (x + = derecha de la imagen, y + = abajo)
    D[~ok] = np.nan
    grupos = {
        "ceja der (izq imagen) adentro": [107, 55, 66, 65], "ceja der medio": [105, 52, 63, 53], "ceja der afuera": [70, 46],
        "ceja izq adentro": [336, 285, 296, 295], "ceja izq medio": [334, 282, 293, 283], "ceja izq afuera": [300, 276],
        "ojo der parpado de arriba": [159, 160, 158, 161, 157], "ojo der parpado de abajo": [145, 144, 153, 163, 154], "ojo der punta de afuera": [33], "ojo der punta de adentro": [133],
        "ojo izq parpado de arriba": [386, 385, 387, 384, 388], "ojo izq parpado de abajo": [374, 380, 373, 381, 390], "ojo izq punta de afuera": [263], "ojo izq punta de adentro": [362],
        "bolsa bajo el ojo der": [230, 231, 229, 228, 119, 118], "bolsa bajo el ojo izq": [450, 451, 449, 448, 348, 347],
        "pata de gallo der": [226, 35, 143, 34, 111], "pata de gallo izq": [446, 265, 372, 264, 340],
        "nariz punta": [1, 4], "nariz base": [2, 94], "nariz ala der": [129, 48, 64, 98], "nariz ala izq": [358, 278, 294, 327], "nariz lomo": [5, 195, 197],
        "surco nariz-boca der": [205, 36, 206, 203], "surco nariz-boca izq": [425, 266, 426, 423], "pomulo der": [50, 101, 117, 123], "pomulo izq": [280, 330, 346, 352],
        "comisura der": [61, 57, 43], "comisura izq": [291, 287, 273], "labio de arriba: borde de piel": [0, 37, 267, 39, 269], "labio de arriba: filo": [13, 82, 312, 81, 311],
        "labio de abajo: filo": [14, 87, 317, 178, 402], "labio de abajo: borde de piel": [17, 84, 314, 181, 405], "menton": [152, 175, 199, 200], "mandibula der": [172, 136, 150, 58], "mandibula izq": [397, 365, 379, 288],
        "frente": [10, 151, 9, 108, 337],
    }
    print("%-36s %7s %7s   (mm sobre la imagen; x + = hacia la derecha de la imagen, y + = hacia abajo)" % ("grupo", "dx", "dy"))
    for n, ii in grupos.items():
        v = D[[i for i in ii if ok[i]]]
        if len(v):
            print("%-36s %7.1f %7.1f" % (n, v[:, 0].mean(), v[:, 1].mean()))
    np.savez(p_mapa[:-4] + "_puntos3d.npz", X=X, ok=ok, c0=c0, D=D, der=der, arr=arr, camara=p)



def color(f_png, f_npz, r_png, r_npz):
    from PIL import Image

    lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    zonas = {"frente": [9, 151, 108, 337], "mejilla der (sol)": [50, 101, 118, 117], "mejilla izq": [280, 330, 347, 346], "nariz lomo": [5, 195, 197], "nariz punta": [1, 4],
             "bajo ojo der": [230, 231, 229], "bajo ojo izq": [450, 451, 449], "labio abajo": [16, 15, 85, 315], "labio arriba": [11, 12, 72, 302], "dientes arriba": [13, 82, 312],
             "menton barba": [199, 200, 175], "bigote": [164, 167, 393], "ceja der": [105, 66, 52, 65], "ceja izq": [334, 296, 282, 295], "iris der": [468], "iris izq": [473], "blanco ojo der": [173, 155], "entre cejas": [168, 8]}
    out = []
    for im_p, npz in ((f_png, f_npz), (r_png, r_npz)):
        im = Image.open(im_p).convert("RGB"); Z = np.load(npz); L = Z["L"][:, :2] * (im.width / Z["tam"][0])
        a = lin(np.asarray(im, dtype=np.float32) / 255); r = max(2, int(im.width * 0.012))
        d = {}
        for n, ii in zonas.items():
            if n.startswith("dientes"):
                c = L[ii].mean(0) + np.array([0, im.width * 0.022])            # 2.5 mm por debajo del filo del labio: sobre los dientes
            else:
                c = L[ii].mean(0)
            x, y = int(c[0]), int(c[1])
            d[n] = a[y - r:y + r + 1, x - r:x + r + 1].reshape(-1, 3).mean(0)
        out.append(d)
    print("%-20s %-28s %-28s %s" % ("zona", "FOTO lineal R G B  (R/G G/B)", "RENDER", "render/foto en luminancia"))
    ref = None
    for n in zonas:
        a, b = out[0][n], out[1][n]
        la, lb = a @ [0.2126, 0.7152, 0.0722], b @ [0.2126, 0.7152, 0.0722]
        print("%-20s %.3f %.3f %.3f (%.2f %.2f)   %.3f %.3f %.3f (%.2f %.2f)   %.2f" % (n, *a, a[0] / a[1], a[1] / a[2], *b, b[0] / b[1], b[1] / b[2], lb / la))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["leer"]:
        leer(a[1], a[2], a[3:])
    elif a[:1] == ["camara"]:
        camara(a[1], a[2], a[3], float(a[4]) if len(a) > 4 else 1.5)
    elif a[:1] == ["color"]:
        color(*a[1:5])
    else:
        print(__doc__)
