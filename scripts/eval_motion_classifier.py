"""Cross-validated test of a learned motion-feature check against a persistence-rule baseline.

Reads the cached detections from scripts/eval_presets.py (data/feature_cache/old_80.pkl and
new_epoch42.pkl), builds window features with model/temporal/motion_features.py, and scores a
logistic regression and a gradient-boosting classifier with 5-fold cross-validation grouped by
video, so no video is in both train and test. Needs scikit-learn (listed in requirements.txt).

Run: python3 scripts/eval_motion_classifier.py

Result on 16 December 2026: no measurable gain over the persistence rule (see docs/TODO.md).
"""
import sys, csv, pickle, dataclasses
sys.path.insert(0, ".")
import numpy as np
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score
from model.temporal.motion_features import build_dataset, FEATURE_NAMES

on = {r["file"].split("/")[-1]: float(r["onset_sec"]) for r in csv.DictReader(open("data/labels/mivia_onsets.csv"))}
def load(path):
    out = []
    for v, f, d in pickle.load(open(path, "rb")):
        k = v.file.split("/")[-1]
        if v.label != "normal" and k in on:
            v = dataclasses.replace(v, onset_sec=on[k])
        out.append((v, f, d))
    return out

keep = [i for i, n in enumerate(FEATURE_NAMES) if n != "fire_share"]   # avoid the fire=false shortcut
names = [FEATURE_NAMES[i] for i in keep]

for tag, path in [("OLD detector", "data/feature_cache/old_80.pkl"), ("NEW detector (epoch 42)", "data/feature_cache/new_epoch42.pkl")]:
    items = load(path)
    X, y, g, files = build_dataset(items)
    X = X[:, keep]
    dur = {i: items[i][2] for i in range(len(items))}
    print(f"\n===== {tag}: windows {len(y)}  pos {int(y.sum())}  neg {int((1-y).sum())}  neg clips {len(set(g[y==0]))}")
    if (1 - y).sum() < 20: print("too few negatives"); continue
    # baseline rule standing in for the existing gate: present in >=3 of 5 frames (0.6) and confident
    rule = (X[:, names.index("persistence")] >= 0.6) & (X[:, names.index("mean_conf")] >= 0.5)
    models = {"logreg": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")),
              "gboost": GradientBoostingClassifier(random_state=0)}
    oof = {k: np.zeros(len(y)) for k in models}
    for tr, te in GroupKFold(n_splits=5).split(X, y, g):
        for k, m in models.items():
            m.fit(X[tr], y[tr]); oof[k][te] = m.predict_proba(X[te])[:, 1]
    print("window-level AUC:", {k: round(roc_auc_score(y, p), 3) for k, p in oof.items()})
    def clip_report(alert_w, label):
        # a clip alerts if any of its windows alerts
        pos_clips = sorted(set(g[y == 1])); neg_clips = sorted(set(g[y == 0]))
        all_neg = [i for i, (v, _, _) in enumerate(items) if v.label == "normal"]
        all_pos = [i for i, (v, _, _) in enumerate(items) if v.label != "normal"]
        det = sum(1 for c in all_pos if alert_w[(g == c)].any() if (g == c).any())
        fa = sum(1 for c in all_neg if (g == c).any() and alert_w[(g == c)].any())
        hrs = sum(dur[c] for c in all_neg) / 3600
        print(f"  {label:<26} real events found {det}/{len(all_pos)}   normal clips with alert {fa}/{len(all_neg)}   (~{fa/hrs:.1f}/h)")
    clip_report(rule, "rule only (gate stand-in)")
    for k, p in oof.items():
        for t in (0.5, 0.7, 0.9):
            clip_report(rule & (p >= t), f"rule + {k} >= {t}")
