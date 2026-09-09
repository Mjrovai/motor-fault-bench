// Forward pass of the exported PyTorch MLP (models/mlp.json).
var MotorMLP = (function () {
  // forward pass; returns {probs, activations: [standardized input, hidden..., logits]}
  function forward(model, feats) {
    var x = new Float64Array(feats.length), i, j, acts = [];
    for (i = 0; i < x.length; i++) x[i] = (feats[i] - model.mean[i]) / model.std[i];
    acts.push(x);
    for (var l = 0; l < model.layers.length; l++) {
      var W = model.layers[l].W, b = model.layers[l].b, y = new Float64Array(W.length);
      for (i = 0; i < W.length; i++) { var s = b[i], row = W[i]; for (j = 0; j < row.length; j++) s += row[j] * x[j];
        y[i] = l < model.layers.length - 1 ? Math.max(0, s) : s; }
      x = y; acts.push(x);
    }
    var mx = -Infinity, sum = 0, p = new Float64Array(x.length);
    for (i = 0; i < x.length; i++) if (x[i] > mx) mx = x[i];
    for (i = 0; i < x.length; i++) { p[i] = Math.exp(x[i] - mx); sum += p[i]; }
    for (i = 0; i < x.length; i++) p[i] /= sum;
    return { probs: p, activations: acts };
  }
  function predict(model, feats) { return forward(model, feats).probs; }
  return { predict: predict, forward: forward };
})();
if (typeof module !== "undefined") module.exports = MotorMLP;
