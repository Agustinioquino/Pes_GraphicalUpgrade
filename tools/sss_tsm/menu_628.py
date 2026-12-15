# (13/12 tc7k1c e) fila 628: opcion "Camara real para la luz" en la tarjeta [MenuLightCal] (despues de su ultima opcion).
# Uso: python3 menu_628.py <ini> <es|en|pt>. Conserva latin-1 y fines de linea; no repite.
import sys
T={"es":"choice = x628 | Cámara real para la luz | Cámara real;Como antes | Cámara real = la luz de cielo, los reflejos y los dibujos anclados al mundo usan la orientación real de la cámara (medida contra el sol del cielo: 0 grados de error) y ya no giran al mover la cámara. Como antes = la cuenta anterior (3 a 22 grados de error según la toma).",
   "en":"choice = x628 | Real camera for lighting | Real camera;As before | Real camera = sky light, reflections and world-anchored patterns use the real camera orientation (measured against the sky sun: 0 degrees of error) and no longer turn when the camera moves. As before = the previous math (3 to 22 degrees of error depending on the shot).",
   "pt":"choice = x628 | Câmera real para a luz | Câmera real;Como antes | Câmera real = a luz do céu, os reflexos e os desenhos presos ao mundo usam a orientação real da câmera (medida contra o sol do céu: 0 graus de erro) e não giram mais ao mover a câmera. Como antes = a conta anterior (3 a 22 graus de erro conforme a tomada)."}
fn,lang=sys.argv[1],sys.argv[2]
b=open(fn,'rb').read(); nl=b"\r\n" if b"\r\n" in b else b"\n"; L=b.split(nl)
i0=[i for i,l in enumerate(L) if l.strip()==b"[MenuLightCal]"]; assert len(i0)==1, "sin la tarjeta"
j=i0[0]+1; last=None; ya=False
while j<len(L) and not L[j].startswith(b"["):
    if L[j].startswith(b"choice = x628"): ya=True
    if L[j].startswith(b"slider =") or L[j].startswith(b"choice =") or L[j].startswith(b"toggle ="): last=j
    j+=1
assert last is not None
if not ya: L.insert(last+1,T[lang].encode("latin1")); print("agregada en la linea", last+2)
else: print("ya estaba")
open(fn,'wb').write(nl.join(L))
