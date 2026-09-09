"""Train the MLP fault classifier and export it for the browser demo.

Examples
  python train.py                                   # run-level split
  python train.py --holdout torque_circulation_20Nm_2000rpm speed_circulation_40Nm_2000rpm
"""
import argparse
import json
import os
import time

import numpy as np
import torch
import torch.nn as nn

from motor_sim.config import FAULTS, FAULT_NAMES, CONDITION_NAMES, MotorParams
from motor_sim.dataset import load_split
from motor_sim.features import FEATURE_NAMES, WINDOW, HOP
from motor_sim.model import MLP


def confusion(y_true, y_pred, n):
    cm = np.zeros((n, n), dtype=int)
    np.add.at(cm, (y_true, y_pred), 1)
    return cm


def report(cm, names):
    acc = np.trace(cm) / cm.sum()
    lines = [f"Overall accuracy: {acc * 100:.2f}%  ({np.trace(cm)}/{cm.sum()} windows)", "",
             "| Class | Precision | Recall | F1 | Support |", "|---|---|---|---|---|"]
    for i, nm in enumerate(names):
        tp = cm[i, i]; fp = cm[:, i].sum() - tp; fn = cm[i].sum() - tp
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        lines.append(f"| {nm} | {p:.3f} | {r:.3f} | {f1:.3f} | {cm[i].sum()} |")
    lines += ["", "Most frequent confusions (true -> predicted, count):"]
    off = [(cm[i, j], i, j) for i in range(len(names)) for j in range(len(names)) if i != j and cm[i, j] > 0]
    for c, i, j in sorted(off, reverse=True)[:10]:
        lines.append(f"- {names[i]} -> {names[j]}: {c}")
    return acc, "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="data/features.npz")
    ap.add_argument("--out", default="models")
    ap.add_argument("--hidden", type=int, nargs="+", default=[128, 64])
    ap.add_argument("--dropout", type=float, default=0.2)
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--holdout", nargs="*", default=None,
                    help="condition keys to hold out as the test set (unknown-condition evaluation)")
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    os.makedirs(a.out, exist_ok=True)

    d = load_split(a.data, a.holdout)
    mean, std = d["X_train"].mean(0), d["X_train"].std(0) + 1e-6
    norm = lambda X: torch.tensor((X - mean) / std, dtype=torch.float32)
    Xtr, ytr = norm(d["X_train"]), torch.tensor(d["y_train"])
    Xva, yva = norm(d["X_val"]), torch.tensor(d["y_val"])
    Xte, yte = norm(d["X_test"]), torch.tensor(d["y_test"])
    print(f"train {len(ytr)}  val {len(yva)}  test {len(yte)}  features {Xtr.shape[1]}  classes {len(FAULTS)}")

    model = MLP(Xtr.shape[1], len(FAULTS), tuple(a.hidden), a.dropout)
    opt = torch.optim.Adam(model.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.02)
    best, best_state, history = 0.0, None, []
    t0 = time.time()
    for ep in range(a.epochs):
        model.train()
        perm = torch.randperm(len(ytr))
        tot = 0.0
        for i in range(0, len(perm), a.batch):
            idx = perm[i:i + a.batch]
            opt.zero_grad()
            loss = loss_fn(model(Xtr[idx]), ytr[idx])
            loss.backward(); opt.step()
            tot += loss.item() * len(idx)
        sched.step()
        model.eval()
        with torch.no_grad():
            va_acc = (model(Xva).argmax(1) == yva).float().mean().item()
        history.append((tot / len(ytr), va_acc))
        if va_acc >= best:
            best, best_state = va_acc, {k: v.clone() for k, v in model.state_dict().items()}
        if ep % 10 == 0 or ep == a.epochs - 1:
            print(f"epoch {ep:3d}  loss {tot / len(ytr):.4f}  val acc {va_acc * 100:.2f}%")
    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pred = model(Xte).argmax(1).numpy()
    split_desc = (f"unknown-condition split, held-out: {', '.join(a.holdout)}" if a.holdout
                  else "run-level split (runs 0..R-3 train, R-2 val, R-1 test)")
    cm = confusion(yte.numpy(), pred, len(FAULTS))
    acc, txt = report(cm, FAULT_NAMES)
    print(f"\nbest val acc {best * 100:.2f}%   TEST acc {acc * 100:.2f}%   ({time.time() - t0:.0f} s)")

    # per-condition accuracy on the test set
    conds = d["meta_test"][:, 1].astype(int)
    per_cond = ["", "| Condition | Test accuracy | Windows |", "|---|---|---|"]
    for ci in np.unique(conds):
        m = conds == ci
        per_cond.append(f"| {CONDITION_NAMES[ci]} | {(pred[m] == yte.numpy()[m]).mean() * 100:.1f}% | {m.sum()} |")
    with open(os.path.join(a.out, "report.md"), "w") as fh:
        fh.write(f"# MLP evaluation\n\nSplit: {split_desc}\n\n"
                 f"Architecture: {Xtr.shape[1]} -> {' -> '.join(map(str, a.hidden))} -> {len(FAULTS)}, "
                 f"ReLU, dropout {a.dropout}\n\n{txt}\n" + "\n".join(per_cond) + "\n")
    np.savetxt(os.path.join(a.out, "confusion_matrix.csv"), cm, fmt="%d", delimiter=",",
               header=",".join(FAULT_NAMES), comments="")
    torch.save({"state_dict": model.state_dict(), "mean": mean, "std": std, "hidden": a.hidden,
                "feature_names": FEATURE_NAMES, "class_names": FAULT_NAMES},
               os.path.join(a.out, "mlp.pt"))
    mp = MotorParams()
    model.export_json(os.path.join(a.out, "mlp.json"), mean, std, FEATURE_NAMES, FAULT_NAMES,
                      [f.label for f in FAULTS],
                      extra={"window": WINDOW, "hop": HOP, "fs": 12800,
                             "test_accuracy": float(acc), "val_accuracy": float(best),
                             "history": history,
                             "train_config": {"optimizer": "Adam", "lr": a.lr, "weight_decay": 1e-4,
                                              "schedule": "cosine annealing", "epochs": a.epochs, "batch": a.batch,
                                              "dropout": a.dropout, "label_smoothing": 0.02, "loss": "cross-entropy",
                                              "init": "PyTorch default (Kaiming uniform)",
                                              "standardization": "z-score with training-set mean/std",
                                              "split": split_desc, "checkpoint": "best validation accuracy",
                                              "n_train": int(len(ytr)), "n_val": int(len(yva)), "n_test": int(len(yte)),
                                              "seed": a.seed},
                             "class_groups": [f.group for f in FAULTS],
                             "class_descriptions": [f.description for f in FAULTS],
                             "class_mech": [f.mech for f in FAULTS],
                             "confusion": cm.tolist(),
                             "motor": {"pole_pairs": mp.pole_pairs, "bpfo": mp.bpfo, "bpfi": mp.bpfi,
                                       "bsf": mp.bsf, "ftf": mp.ftf}})
    print(f"saved {a.out}/mlp.pt, mlp.json, report.md, confusion_matrix.csv")


if __name__ == "__main__":
    main()
