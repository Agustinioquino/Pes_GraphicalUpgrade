import json
H='. En la página está el HDR gratis: ahí se mide la relación real entre sol y sombra'
PH=[
# id, dist, luz, titulo, mide
('noon_grass','media','sol alto','Césped al mediodía','Color base del pasto con sol alto y cielo limpio; sombras cortas'),
('symmetrical_garden','media','sol alto','Jardín con césped y sol alto','Pasto cortado con sol casi vertical: brillo, saturación, sombra de arbustos'),
('quadrangle_sunny','media','sol alto','Patio con césped y sol','Pasto de jardín con sol directo y sombra de setos: contraste sol / sombra'),
('limpopo_golf_course','media','sol alto','Campo de golf (Limpopo)','Césped cuidado con sol y nubes: color y brillo a pocos metros'),
('greenwich_park','lejos','sol alto','Greenwich Park','Pasto en loma con sol de costado: cómo cambia el tono con la pendiente'),
('orlando_stadium','lejos','sol alto','Estadio de Orlando (Sudáfrica) desde el campo','Cancha de estadio con sol velado: color del pasto y línea de cal'),
('eilenriede_park','lejos','sol alto','Parque Eilenriede','Pradera grande con sol suave de otoño: tono del pasto lejos'),
('je_gray_park','media','contraluz','Parque J. E. Gray','Pasto con el sol de frente: puntas claras y lado en sombra de cada mata'),
('meadow_2','media','contraluz','Pradera con sol de frente','Pasto alto a contraluz: puntas claras, sombra entre hojas'),
('ballawley_park','media','contraluz','Parque Ballawley','Sombras largas de árboles sobre el césped, sol de frente'),
('hochsal_field','lejos','contraluz','Campo de Hochsal','Sol bajo de frente: halo y brillo rasante sobre el pasto'),
('spruit_sunrise','media','sol bajo','Amanecer sobre pasto','Sol rasante dorado: color cálido, sombras muy largas, puntas encendidas'),
('stadium_01','lejos','sol bajo','Estadio con franjas de corte, atardecer','Franjas claras y oscuras según la dirección del corte, con sol bajo'),
('golf_course_sunrise','lejos','sol bajo','Campo de golf al amanecer','Pasto seco con sol bajo: tono cálido, sombras largas'),
('sunset_fairway','lejos','sol bajo','Fairway en el crepúsculo','Pasto casi sin luz directa, cielo violeta: color en penumbra'),
('suburban_football_field','lejos','nublado','Cancha de barrio nublada (Polonia)','Cancha sin sol: color difuso, contraste bajo (EV 12, 5400 K)'),
('suburban_soccer_park','lejos','nublado','Parque con canchas, nublado','Pasto bajo nubes de tormenta: color difuso'),
('lythwood_field','lejos','nublado','Campo de Lythwood','Franjas de corte visibles aun sin sol: cuánto se notan con luz difusa'),
('residential_garden','media','nublado','Jardín nublado','Césped con cielo cubierto: color sin sombras duras'),
('steinbach_field','lejos','nublado','Campo de Steinbach','Pasto lejos con cielo cubierto: pérdida de contraste con la distancia'),
('moonlit_golf','lejos','noche','Golf con luz de luna','Pasto de noche: franjas de corte con luz muy baja'),
]
TX=[
('leafy_grass','textures','cerca','nublado','Textura escaneada: pasto con hojas','Vista desde arriba: variación de color hoja a hoja, sin sombra. Mapas PBR en la página'),
('sparse_grass','textures','cerca','nublado','Textura escaneada: pasto ralo','Pasto ralo con tierra desde arriba: albedo sin sombra. Mapas PBR en la página'),
('grass_medium_01','models','cerca','estudio','Modelo escaneado: mata de pasto mediana','Forma, ancho y curvatura de las hojas (render de modelo, no foto)'),
('grass_medium_02','models','cerca','estudio','Modelo escaneado: mata de pasto mediana 2','Forma y densidad de una mata (render de modelo, no foto)'),
('grass_bermuda_01','models','cerca','estudio','Modelo escaneado: pasto bermuda','Hoja de bermuda (pasto de cancha): forma y color (render de modelo, no foto)'),
]
out=[]
for k,d,l,t,m in PH:
    out.append(dict(id=k,fuente='Poly Haven',titulo=t,autor='Poly Haven',fecha='',licencia='CC0',pagina='https://polyhaven.com/a/'+k,url='https://cdn.polyhaven.com/asset_img/primary/%s.png?height=1000'%k,archivo=k+'.png',distancia=d,luz=l,mide=m+H))
for k,_,d,l,t,m in TX:
    out.append(dict(id=k,fuente='Poly Haven',titulo=t,autor='Poly Haven',fecha='',licencia='CC0',pagina='https://polyhaven.com/a/'+k,url='https://cdn.polyhaven.com/asset_img/primary/%s.png?height=1000'%k,archivo=k+'.png',distancia=d,luz=l,mide=m))
open('out/fotos.js','w').write('window.FOTOS='+json.dumps(out,ensure_ascii=False,indent=0)+';\n')
print(len(out))
