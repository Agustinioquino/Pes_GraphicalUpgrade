// HLSL minimo en C++ (solo lo que usa pes_hair41.hlsli) para correr el MISMO archivo del juego fuera del juego y compararlo con la vista previa
#pragma once
#include <cmath>
#include <algorithm>
struct float3 { float x, y, z; float3(float a = 0) : x(a), y(a), z(a) {} float3(double a) : x((float)a), y((float)a), z((float)a) {} float3(int a) : x((float)a), y((float)a), z((float)a) {}
  float3(double a, double b, double c) : x((float)a), y((float)b), z((float)c) {} float3& operator*=(const float3& o) { x *= o.x; y *= o.y; z *= o.z; return *this; } };
#define OP(o) inline float3 operator o(const float3& a, const float3& b) { return float3(a.x o b.x, a.y o b.y, a.z o b.z); }
OP(+) OP(-) OP(*) OP(/)
inline float3 operator-(const float3& a) { return float3(-a.x, -a.y, -a.z); }
#define FN(f) inline float3 f(const float3& a) { return float3(std::f(a.x), std::f(a.y), std::f(a.z)); }
FN(exp) FN(sqrt)
using std::exp; using std::sqrt; using std::log; using std::abs; using std::asin; using std::cos;
using std::pow;
inline float3 pow(const float3& a, const float3& b) { return float3(std::pow(a.x, b.x), std::pow(a.y, b.y), std::pow(a.z, b.z)); }
template <class A, class B> inline float max(A a, B b) { return std::max((float)a, (float)b); } template <class A, class B> inline float min(A a, B b) { return std::min((float)a, (float)b); }
inline float3 max(const float3& a, const float3& b) { return float3(max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)); } inline float3 max(const float3& a, double b) { return max(a, float3(b)); }
inline float clamp(double v, double a, double b) { return (float)std::min(std::max(v, a), b); } inline float saturate(double v) { return clamp(v, 0, 1); }
inline float3 saturate(const float3& v) { return float3(saturate(v.x), saturate(v.y), saturate(v.z)); }
inline float frac(double v) { return (float)(v - std::floor(v)); }
inline float dot(const float3& a, const float3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
#undef OP
#undef FN
