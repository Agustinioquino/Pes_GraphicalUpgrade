# (12/12 tc7k1c b) fila 624: opcion "Sombra de dia en la piel" en la tarjeta [MenuSkinAmbient] (despues de su ultimo slider).
# Uso: python3 menu_624.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T={"es":"choice = x624 | Sombra de día en la piel | Medida con el sol;Como antes | Medida con el sol = el medidor de luz compara la piel que mira al sol con la que le da la espalda y baja el ambiente SOLO de la piel hasta la relación de un día despejado (cielo, rebote del pasto y lo que tapa el estadio): la cara deja de verse plana. Respeta Contraste objetivo e Intensidad del medidor. Como antes = el ambiente de la piel igual al del pasto.",
   "en":"choice = x624 | Daylight shadow on skin | Measured against the sun;As before | Measured against the sun = the light meter compares the skin facing the sun with the skin facing away and lowers the ambient light of the SKIN only to the ratio of a clear day (sky, grass bounce and what the stadium blocks): the face stops looking flat. Follows the meter's target contrast and strength. As before = skin ambient same as the grass.",
   "pt":"choice = x624 | Sombra de dia na pele | Medida com o sol;Como antes | Medida com o sol = o medidor de luz compara a pele que olha para o sol com a que fica de costas e baixa o ambiente SÓ da pele até a relação de um dia limpo (céu, reflexo do gramado e o que o estádio cobre): o rosto deixa de parecer chapado. Segue o contraste alvo e a força do medidor. Como antes = o ambiente da pele igual ao do gramado."}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b"\r\n" in b else b"\n"; L=b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuSkinAmbient]"]; assert len(i0)==1, "sin MenuSkinAmbient"
j=i0[0]+1; last=None; ya=False
while j<len(L) and not L[j].startswith(b"["):
    if L[j].startswith(b"choice = x624"): ya=True
    if L[j].startswith(b"slider =") or L[j].startswith(b"choice =") or L[j].startswith(b"toggle ="): last=j
    j+=1
assert last is not None
if not ya: L.insert(last+1,T[lang].encode("latin1")); print("agregada en la linea", last+2)
else: print("ya estaba")
open(fn,'wb').write(nl.join(L))
