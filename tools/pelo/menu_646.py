# (15/12 q6o44g) fila 646: caminos y zonas mojadas del sudor (pes_sweat2.hlsli). Dos lineas despues de "Gotas" (z457) en la tarjeta del
# sudor y, en el ini principal, la fila en [Constants] despues de w645. Uso: python3 menu_646.py <ini> <es|en|pt>. Latin-1; no repite.
import sys
T={"es":["choice = x646 | Caminos y zonas mojadas | Prendido;Apagado | Con bastante sudor, cada gota que resbaló deja un camino mojado que baja por la frente, la sien y el costado de la nariz, y aparecen manchas mojadas: ahí la piel queda mucho más lisa y brillosa que al lado. Apagado = solo la película y las gotitas.",
         "slider = y646 | Cantidad de caminos mojados | 0.1 | 2 | 1 = natural. Cuántos caminos y manchas mojadas aparecen. | %.2f"],
   "en":["choice = x646 | Wet paths and wet patches | On;Off | With enough sweat, each drop that slid leaves a wet path running down the forehead, temple and side of the nose, and wet patches appear: there the skin is much smoother and shinier than next to it. Off = only the film and the beads.",
         "slider = y646 | Amount of wet paths | 0.1 | 2 | 1 = natural. How many wet paths and patches show up. | %.2f"],
   "pt":["choice = x646 | Caminhos e zonas molhadas | Ligado;Desligado | Com bastante suor, cada gota que escorreu deixa um caminho molhado que desce pela testa, a têmpora e o lado do nariz, e aparecem manchas molhadas: ali a pele fica muito mais lisa e brilhante que ao lado. Desligado = só a película e as gotinhas.",
         "slider = y646 | Quantidade de caminhos molhados | 0.1 | 2 | 1 = natural. Quantos caminhos e manchas molhadas aparecem. | %.2f"]}
p,lang=sys.argv[1],sys.argv[2]; raw=open(p,"rb").read(); nl=b"\r\n" if raw.count(b"\r\n")>raw.count(b"\n")/2 else b"\n"; L=raw.split(nl)
if not any(l.startswith(b"choice = x646") for l in L):
    i=[n for n,l in enumerate(L) if l.startswith(b"slider = z457")]
    if not i: print("no encuentro la linea de Gotas (z457)"); sys.exit(1)
    for n,t in enumerate(T[lang]): L.insert(i[0]+1+n,t.encode("latin-1"))
    print("menu 646 agregado")
if lang=="es" and not any(l.startswith(b"x646 =") for l in L):
    k=[n for n,l in enumerate(L) if l.startswith(b"w645 =")]
    if k:
        for n,t in enumerate([b"; (15/12 q6o44g) CAMINOS Y ZONAS MOJADAS DEL SUDOR (fila 646; pes_sweat2.hlsli PesSwPaths): x = 1 apaga, y cantidad (0 = 1)", b"x646 = 0", b"y646 = 1", b"z646 = 0", b"w646 = 0"]): L.insert(k[0]+1+n,t)
        print("fila 646 agregada")
open(p,"wb").write(nl.join(L))
