// gira e segun el vector de giro p (Rodrigues)
#ifndef PES_HAIRSIM_ROD_HLSLI
#define PES_HAIRSIM_ROD_HLSLI
float3 HsRod(float3 p, float3 e) { float a = length(p); if (a < 1e-7) return e; float3 k = p * (1.0 / a); float c = cos(a), s = sin(a); return e * c + cross(k, e) * s + k * (dot(k, e) * (1.0 - c)); }
#endif
