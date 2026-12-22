# Pelo de Messi v36: lo nuevo y lo aprendido (21/12/2026)

Todo esto es **vista previa**: nada está en el juego todavía. Código en la rama `claude/project-thread-mg7osx` (PR 129), carpeta `tools/pelo/hebras_modelo`. El detalle técnico de cada valor está en `LEEME_v36.md`.

**Regla del hilo (Agustin, 20:05):** buscar fotorrealismo. Cada cambio se compara contra una foto real, con el mismo ángulo y la misma luz, antes de mostrarlo.

## 1. Lo nuevo

| Qué se veía mal | Por qué pasaba | Qué se hizo |
|---|---|---|
| Pelo en bloque, como cinta | 83 % de las hebras tenían esquinas de más de 30 grados y todos los pelos brillaban igual | Cada pelo tiene su curva, largo, tono, inclinación y brillo |
| Barba, cejas, pestañas y pelusa como puntitos que titilan | Se dibujaban como triángulos; un pelo mide menos que una muestra | Se dibujan igual que el pelo de la cabeza |
| Borde de la frente dentado | Pocas muestras en el borde | 16 muestras y dos capas |
| A contraluz el pelo salía rubio | La luz cruzaba el pelo casi sin teñirse | La luz que cruza se tiñe con el color del pelo (castaño) |
| Brillo azulado arriba | Reflejo del cielo sin neutralizar | Brillo cálido, como en la foto |
| Pelo al sol apagado | Demasiada melanina para la luz que entra al pelo | Más brillo y más cálido |
| Franjas horizontales en la nuca | Las raíces vienen en hileras (son las tarjetas del juego) | Cada pelo corto se corre unos 3 mm sobre el cuero |
| Nuca en punta en V | Estaba en tres lados: pelos, textura de la cara y sombra horneada | Se corrige en los tres |
| Patilla maciza hasta la barba | Lo mismo, en los tres lados | Se pierde de a poco delante de la oreja, con barba corta que la une a la barba |
| Barba color paja y pareja | Poca melanina, muchas canas, todos los pelos iguales | Más oscura, mentón más tupido, largos mezclados |
| Cejas como una mancha | La textura trae la ceja pintada casi negra debajo de los pelos | Textura aclarada a la mitad, menos pelos y más finos |
| Noche plana | Cuatro reflectores iguales | Reflectores con distinta fuerza y fondo de tribuna |
| Peinado chato y al costado | El pelo de arriba iba acostado (punta a 1 a 4 mm del cuero) | Peinado 2026: parado y con volumen (punta a 6 a 17 mm) |
| El pelo parado se aplastaba al moverse | La física estaba ajustada para pelo acostado | El pelo parado es 2,4 veces más firme |
| Barba y cejas sin física | Solo seguían a la piel | Física propia a su escala, sin exagerar |

## 2. Lo que se midió

| Medida | Antes | Ahora | Foto |
|---|---|---|---|
| Contraste del costado (claro / oscuro) | 8,6 | 4,3 | 2,2 a 2,4 |
| Titileo de las cejas (niveles de 255) | 3,4 | 1,8 | |
| Titileo de la barba | 9,0 | 2,8 | |
| Brillo de arriba, rojo / azul | 0,65 | 1,28 | 1,18 |
| Pelo al sol, parte más clara | 0,025 | 0,037 | 0,034 |
| Barba respecto de la piel | paja | 0,25 | 0,25 |
| Alto del pelo parado en el festejo (reposo 12,5 mm) | 7 a 19 mm | 9 a 16 mm | |
| Punta de la barba en el festejo | 0 | 0,02 mm (máximo 0,14) | |
| Punta de las cejas en el festejo | 0 | 0,08 mm (máximo 0,17) | |

## 3. Lo aprendido

1. **Medir contra la foto, no a ojo.** El color de la foto y el del render no coinciden (otra cámara, otra luz). Sirve comparar el pelo contra la piel de la misma imagen, y el rojo contra el azul.
2. **Mirar con dos luces distintas.** Si la falla no se mueve cuando cambia la luz, es de la forma, no de la luz. Así aparecieron las franjas de la nuca.
3. **Una falla puede estar en varios lados.** La V de la nuca seguía ahí después de sacar los pelos: también estaba pintada en la textura y en la sombra horneada.
4. **Cada arreglo puede romper otra cosa.** Sacar el azul apagó el brillo, y aclarar el pelo aclaraba también la barba. Hay que volver a medir después de cada cambio.
5. **Las tarjetas del juego dejan huella.** Las raíces en hileras y los mechones de 3 mm vienen del modelo original.
6. **Peinado nuevo, física nueva.** Un pelo parado necesita ser más firme que uno acostado, o se aplasta.
7. **Pelo corto casi no se mueve.** Un pelo de 4 mm es unas 25 veces más duro que uno de 20 mm. La barba se mueve centésimas de milímetro; lo que se ve es que acompañe los gestos.
8. **La nube aguanta dos dibujos a la vez.** Con cuatro se queda sin memoria.

## 4. Cómo se corre

1. Peinado: `python groom36.py strands_v34.npz strands_v36.npz`
2. Textura: `python nuca_tex36.py <textura de la cara> <salida.png>` y usar `FACETEX=<salida.png>`. Sin este paso vuelven la V de la nuca y la patilla maciza.
3. Física: `fisica35.py` con `STR=strands_v36.npz` (hay que simular de nuevo; lo simulado con v34 no sirve).
4. Dibujo: `fisica35_video.py` con la misma `STR`.

Tiempos en la nube: física 2,6 s por cuadro; dibujo 50 a 60 s por cuadro de 640 con dos vistas.

## 5. Para llevarlo al juego sin cargar la PC

- Simular solo una guía por mechón (596 en vez de 36.760) y que el resto de los pelos copie a su guía en la placa.
- Solo en las cabezas cercanas (repeticiones, festejos, primeros planos).
- Barba y cejas con la cuenta sin memoria: no cuesta nada.
- Costo estimado, no medido: menos de 0,3 ms por cabeza en el procesador.
- Lo que más pesa es dibujar los pelos: los 110 mil solo en primer plano.

## 6. Lo que falta y posibles errores

- Falta tu opinión sobre el peinado nuevo y el brillo.
- No está probado en tu placa ni en un video entero; solo en imágenes quietas y dos cuadros del festejo.
- La física del peinado nuevo se probó 1,5 segundos de festejo, sin viento.
- Las cejas siguen algo macizas de lejos.
- El peinado nuevo sale de girar el viejo: la forma se acerca a la foto pero no la calca.
- No hay foto tuya bien a contraluz para ajustar ese tono.
