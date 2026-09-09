#include <math.h>
#include "mlp_weights.h"
#include "mlp_infer.h"

/* Two scratch buffers sized for the widest layer; ~1 KB of RAM in total. */
#define MLP_MAX_WIDTH 128
static float buf_a[MLP_MAX_WIDTH], buf_b[MLP_MAX_WIDTH];

int mlp_infer(const float *features, float *probs) {
    float *x = buf_a, *y = buf_b;
    for (int i = 0; i < MLP_N_IN; i++) x[i] = (features[i] - MLP_MEAN[i]) / MLP_STD[i];
    for (int l = 0; l < MLP_N_LAYERS; l++) {
        int n_in = MLP_WIDTHS[l], n_out = MLP_WIDTHS[l + 1];
        const float *W = MLP_W[l], *b = MLP_B[l];
        for (int o = 0; o < n_out; o++) {
            float s = b[o];
            const float *row = W + o * n_in;
            for (int i = 0; i < n_in; i++) s += row[i] * x[i];
            y[o] = (l < MLP_N_LAYERS - 1 && s < 0.f) ? 0.f : s;   /* ReLU on hidden layers */
        }
        float *t = x; x = y; y = t;
    }
    float mx = x[0]; int best = 0;
    for (int i = 1; i < MLP_N_OUT; i++) if (x[i] > mx) { mx = x[i]; best = i; }
    float sum = 0.f;
    for (int i = 0; i < MLP_N_OUT; i++) { probs[i] = expf(x[i] - mx); sum += probs[i]; }
    for (int i = 0; i < MLP_N_OUT; i++) probs[i] /= sum;
    return best;
}
