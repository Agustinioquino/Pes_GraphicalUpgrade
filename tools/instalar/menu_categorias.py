"""Reparte las tarjetas del menu Insert en categorias mas chicas (Agustin 24/12: "faltan categorias para muchas opciones nuevas").
Uso: python menu_categorias.py <carpeta con PES21FX.ini, PES21FX_menu_en.ini y PES21FX_menu_pt.ini>
Solo cambia (o agrega) el renglon "section =" de las tarjetas de la lista: ningun valor, titulo ni opcion. Se puede correr dos veces.
Los nombres empiezan con la categoria de siempre ("Cara: ojos") porque la DLL elige icono, orden, camaras de prueba y ayuda por ese comienzo."""
import os
import re
import sys

CAT = [   # (es, en, pt, tarjetas)
    ("Iluminación: sol", "Lighting: sun", "Iluminação: sol",
     "SunReal SunQuality SunFree SunTurf DayCurve SunDisc SunShafts"),
    ("Iluminación: cielo y bruma", "Lighting: sky and haze", "Iluminação: céu e névoa",
     "Atmosphere SkyLight SkyRefl Fog Volumetric SkySH Aerial Atmo"),
    ("Iluminación: rebote y oclusión", "Lighting: bounce and AO", "Iluminação: rebote e oclusão",
     "AO StCache GITemporal GrassBounce SkyVis GTAO OclNueva OclMotor GTAONear"),
    ("Iluminación: modo Editar", "Lighting: Edit mode", "Iluminação: modo Editar", "EditorLightQuick EditorLight"),
    ("Sombras: rayos RTX", "Shadows: RTX rays", "Sombras: raios RTX", "Rayos RayosLuz"),
    ("Cara: ojos", "Face: eyes", "Rosto: olhos", "Eyes EyesReal EyesV2"),
    ("Cara: gestos y arrugas", "Face: expressions", "Rosto: expressões",
     "Wrinkles Expression ExprAmp ExprShow ExprBoca ExprCejas ExprVida ExprPerfil ExprArrugas ExprPrueba ExprGani Blush"),
    ("Cara: boca y labios", "Face: mouth and lips", "Rosto: boca e lábios", "Lips Mouth BocaFormaAO"),
    ("Piel: luz y SSS", "Skin: light and SSS", "Pele: luz e SSS", "SkinAmbient SSSS SkinTrans FinoPielSss"),
    ("Pelo: hebras", "Hair: strands", "Cabelo: fios", "HairFiber HairGeo HairStrands ScalpStrands"),
    ("Pelo", "Hair", "Cabelo", "HairTypes"),   # estaba en Cara
    ("Pelo: cejas y barba", "Hair: brows and beard", "Cabelo: sobrancelha e barba", "Brows Lashes VelloCerca CaraGTA"),
    ("Cuerpo: músculos", "Body: muscles", "Corpo: músculos",
     "Muscle MuscleHighlight MusclePlayers MuscleAlive MuscleTexture MuscleVariants MuscleArms MuscleTorso MuscleCore MuscleLegs"),
    ("Cuerpo: manos", "Body: hands", "Corpo: mãos", "Manos ManosRelajadas UnasJugadores"),
    ("Cuerpo: torso y cuello", "Body: torso and neck", "Corpo: torso e pescoço",
     "TorsoArms CamisetaInterior BrazoManga Collar TorsoOriginal SinShort"),
    ("Kits: botines y pelota", "Kits: boots and ball", "Uniformes: chuteiras e bola", "Equip"),
]


def cambiar(b, idioma):
    quiero = {"menu" + c.lower(): fila[idioma] for fila in CAT for c in fila[3].split()}
    nl = "\r\n" if b"\r\n" in b else "\n"
    out, sec, falta, hechas = [], None, None, set()
    for l in b.decode("latin1").splitlines(True):
        m = re.match(r"\[([^\]]+)\]", l)
        if m:
            sec = m.group(1).lower()
            out.append(l)
            if sec in quiero and sec not in hechas:
                falta = len(out)   # si no tiene renglon section, va aca
                hechas.add(sec)
                out.append("section = " + quiero[sec] + nl)
            else:
                falta = None
            continue
        if falta is not None and re.match(r"\s*section\s*=", l, re.I):   # el viejo se cambia en su lugar
            fin = l[len(l.rstrip("\r\n")):]
            out[falta] = ""
            out.append("section = " + quiero[sec] + fin)
            falta = None
            continue
        out.append(l)
    return "".join(out).encode("latin1"), hechas, set(quiero)


def main(d):
    for f, i in (("PES21FX.ini", 0), ("PES21FX_menu_en.ini", 1), ("PES21FX_menu_pt.ini", 2)):
        p = os.path.join(d, f)
        b = open(p, "rb").read()
        n, hechas, quiero = cambiar(b, i)
        assert cambiar(n, i)[0] == n
        a, c = b.decode("latin1").splitlines(), n.decode("latin1").splitlines()
        resto = lambda x: [l for l in x if not re.match(r"\s*section\s*=", l, re.I)]
        assert resto(a) == resto(c), "cambio algo mas que section"
        open(p, "wb").write(n)
        print(f, "| tarjetas", len(hechas), "de", len(quiero), "| no estan:", " ".join(sorted(quiero - hechas)) or "ninguna")


if __name__ == "__main__":
    main(sys.argv[1])
