// pes_collar_ao.hlsli (02/01/2027 vcc50i, Agustin: "la segunda capa es el collar ao de konami", "la diferencia del collar y la shirt sigue
// estando"). Lo incluyen los VS de la cabeza (faab87ee y 455eb97b).
//
// QUE ES: cada face_high.fmdl trae el cuello dos veces: la piel (malla 0) y una capa encima con el material "collar_ao" (pes3DDC_Adjust),
// la sombra de contacto del collar. Medido en los modelos: la capa esta pegada a la piel (0.0 mm) y tiene 184 vertices en todas las caras.
// QUE FALLABA: la piel se tesela (pes_face_tess.hlsli) y sube hasta ~0.45 mm por el redondeo, mas el relieve; la capa no se tesela (expr.cpp
// pide 200 vertices) y queda plana, tapada por la piel salvo donde la piel se hunde: se veian pedazos oscuros en triangulo.
// ARREGLO: solo la PROFUNDIDAD de la capa se acerca a la camara lo mismo que puede subir la piel, con la misma rampa desde el anillo del
// cuello (z360). Su lugar en pantalla, la luz y las UV no cambian. En la union con el torso casi no se corre (la piel ahi tampoco sube).
// FILA 770: x = 1 prendido (0 = como antes); y = mm que se acerca (0 = 1.2); z = 1 vista de prueba: la capa pasa entera por delante (8 mm)
// Con las expresiones apagadas (x340 = 0) la DLL no identifica la malla y la capa queda como antes.
#ifndef PES_COLLAR_AO_HLSLI
#define PES_COLLAR_AO_HLSLI
// clip = posicion de recorte (x, y, z, w), pv = posicion en la vista, nv = normal en la vista, rest = posicion de reposo -> z de recorte
float PesCollarAoZ(float4 clip, float3 pv, float3 nv, float3 rest, float4x4 proj)
{
  // malla chica de la cabeza, toda en el cuello (las otras mallas chicas, los lagrimales humedos, estan en y 1.70)
  if (g_pesExprMesh.w != 0 || g_pesExprMesh.x > 31 || g_pesExprShape.y == 0 || g_pesExprShape.y >= 200 || rest.y > 1.63) return clip.z;
  float4 A = IniParams.Load(int2(770, 0));
  if (A.x < 0.5) return clip.z;
  float ramp = max(clamp(IniParams.Load(int2(360, 0)).z, 0.0, 15.0) * 0.01, 0.01);
  float mm = 0.1 + (A.y > 0.0 ? min(A.y, 10.0) : 1.2) * smoothstep(0.0, ramp, PesNeckRingH(rest));
  if (A.z > 0.5) mm = 8.0;
  float L = max(length(pv), 1e-3);
  float c = max(abs(dot(pv, nv)) / (L * max(length(nv), 1e-4)), 0.3);   // de costado la misma altura ocupa mas profundidad
  float4 q = float4(pv * (1.0 - min(mm * 0.001 / c, 0.2 * L) / L), 1.0);   // el mismo rayo de la camara, un poco mas cerca
  float z = dot(q, proj._m02_m12_m22_m32), w = dot(q, proj._m03_m13_m23_m33);
  return z / w * clip.w;
}
#endif
