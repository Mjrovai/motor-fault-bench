#pragma once
/* features: MLP_N_IN raw features (already log10-compressed where the extractor does so);
   probs: MLP_N_OUT softmax outputs. Returns the argmax class index. */
int mlp_infer(const float *features, float *probs);
