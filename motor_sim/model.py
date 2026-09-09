"""Multi-layer perceptron classifier (PyTorch) and JSON export for the browser."""
import json
import numpy as np
import torch
import torch.nn as nn


class MLP(nn.Module):
    def __init__(self, n_in, n_out, hidden=(128, 64), dropout=0.2):
        super().__init__()
        layers, d = [], n_in
        for h in hidden:
            layers += [nn.Linear(d, h), nn.ReLU(), nn.Dropout(dropout)]
            d = h
        layers.append(nn.Linear(d, n_out))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x)

    def export_json(self, path, mean, std, feature_names, class_names, class_labels, extra=None):
        """Weights + standardization in a plain JSON file for demo/index.html."""
        layers = []
        for m in self.net:
            if isinstance(m, nn.Linear):
                layers.append({"W": m.weight.detach().cpu().numpy().astype(np.float32).tolist(),
                               "b": m.bias.detach().cpu().numpy().astype(np.float32).tolist()})
        payload = {
            "feature_names": list(feature_names),
            "class_names": list(class_names),
            "class_labels": list(class_labels),
            "mean": np.asarray(mean, dtype=np.float32).tolist(),
            "std": np.asarray(std, dtype=np.float32).tolist(),
            "layers": layers,
            "activation": "relu",
        }
        if extra:
            payload.update(extra)
        with open(path, "w") as fh:
            json.dump(payload, fh)
        return payload
