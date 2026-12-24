// Prueba del esfuerzo por pierna (src/piernadin.h) contra el visor: lee los clips que dejo ref.js (huesos sk_thigh / sk_leg por cuadro,
// 30 por segundo), los reproduce como el juego (60 pasos por segundo, entre cuadros en linea recta) y escribe lo que calcula la DLL.
// uso: prueba <clips.txt> <salida.csv> [pasos por segundo = 60]
#include "../../../src/piernadin.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
using namespace fx::pdin;
int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "uso: prueba clips.txt salida.csv [hz]\n"); return 2; }
    const float hz = argc > 3 ? (float)atof(argv[3]) : 60.0f;
    FILE* f = fopen(argv[1], "r"); FILE* o = fopen(argv[2], "w"); if (!f || !o) { fprintf(stderr, "no se pudo abrir\n"); return 2; }
    char name[128]; int nf, cic, fps, cuadros; int clips = 0;
    fprintf(o, "clip,t,lado,ef,reposo,ap,cad,rod,tob");
    for (int k = 0; k < NM; k++) fprintf(o, ",a%d", k); for (int k = 0; k < NM; k++) fprintf(o, ",l%d", k); for (int k = 0; k < NM; k++) fprintf(o, ",j%d", k); for (int k = 0; k < NM; k++) fprintf(o, ",g%d", k); fprintf(o, "\n");
    while (fscanf(f, " clip %127s %d %d %d %d", name, &nf, &cic, &fps, &cuadros) == 5) {
        std::vector<float> M((size_t)nf * 48);
        for (size_t i = 0; i < M.size(); i++) if (fscanf(f, "%f", &M[i]) != 1) { fprintf(stderr, "clip %s cortado\n", name); return 2; }
        // ciclico: 3 vueltas de arranque + 1 medida; con principio y fin: 0.5 s quieto en el primer cuadro + el clip
        const float dur = (float)cuadros / (float)fps, h = 1.0f / hz;
        const float pre = cic ? 3.0f * dur : 0.5f; const int n = (int)floorf((pre + dur) * hz + 0.5f);
        St s; Reset(s);
        for (int i = 0; i < n; i++) {
            const float t = (float)i * h - pre; float u = t * (float)fps; int i0, i1; float k;
            if (cic) { u = fmodf(fmodf(u, (float)cuadros) + (float)cuadros, (float)cuadros); i0 = (int)floorf(u); k = u - (float)i0; i1 = (i0 + 1) % cuadros; i0 %= cuadros; }
            else { u = std::clamp(u, 0.0f, (float)(nf - 1)); i0 = (std::min)((int)floorf(u), nf - 1); k = u - (float)i0; i1 = (std::min)(i0 + 1, nf - 1); }
            In in{}; in.ok[0] = in.ok[1] = true;
            for (int b = 0; b < 4; b++) { M34& m = b == 0 ? in.th[0] : b == 1 ? in.sh[0] : b == 2 ? in.th[1] : in.sh[1];
                for (int e = 0; e < 12; e++) m.m[e] = M[(size_t)i0 * 48 + b * 12 + e] * (1.0f - k) + M[(size_t)i1 * 48 + b * 12 + e] * k; }
            Out q; Step(s, in, h, false, q);
            if (t < -1e-6f) continue;
            for (int sd = 0; sd < 2; sd++) {
                fprintf(o, "%s,%.5f,%d,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f", name, t, sd, q.ef[sd], q.reposo[sd], q.ap[sd], q.cad[sd], q.rod[sd], q.tob[sd]);
                for (int m = 0; m < NM; m++) fprintf(o, ",%.4f", q.act[sd][m]); for (int m = 0; m < NM; m++) fprintf(o, ",%.4f", q.lar[sd][m]);
                for (int m = 0; m < NM; m++) fprintf(o, ",%.5f", Len(q.jig[sd][m])); for (int m = 0; m < NM; m++) fprintf(o, ",%.5f", Len(q.jgo[sd][m]));
                fprintf(o, "\n"); }
        }
        clips++;
    }
    fclose(f); fclose(o); printf("%d clips\n", clips); return 0;
}
