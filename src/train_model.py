"""Module 3: train, compare, evaluate, save.  Run: python src/train_model.py"""
import json, os, sys
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.calibration import calibration_curve
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss, precision_recall_curve, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import cross_val_score, train_test_split

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preprocessing import CAT, NUM, add_features, build_pipeline, clean, fit_pincode_map

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THRESHOLD = 0.3


def main(csv=None):
    csv = csv or os.path.join(ROOT, "data", "sample_orders.csv")
    out = os.path.join(ROOT, "outputs"); os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    df = clean(pd.read_csv(csv)).dropna(subset=["is_rto"])
    df["is_rto"] = df["is_rto"].astype(int)
    tr, te = train_test_split(df, test_size=0.2, stratify=df["is_rto"], random_state=42)
    pin_map, g = fit_pincode_map(tr)
    Xtr, Xte = add_features(tr, pin_map, g), add_features(te, pin_map, g)
    cols = NUM + CAT
    print(f"Train: {len(tr)} | Test: {len(te)} | RTO rate: {df.is_rto.mean():.1%}\n")

    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000),
        "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                                                random_state=42, n_jobs=-1),
        "Gradient Boosting": GradientBoostingClassifier(random_state=42),
    }
    rows, fitted = [], {}
    for name, m in models.items():
        pipe = build_pipeline(m)
        cv = cross_val_score(pipe, Xtr[cols], tr["is_rto"], cv=5, scoring="roc_auc").mean()
        pipe.fit(Xtr[cols], tr["is_rto"])
        p = pipe.predict_proba(Xte[cols])[:, 1]
        pred = (p >= THRESHOLD).astype(int)
        rows.append({"model": name, "cv_auc": cv, "test_auc": roc_auc_score(te["is_rto"], p),
                     "f1": f1_score(te["is_rto"], pred), "recall": recall_score(te["is_rto"], pred),
                     "precision": precision_score(te["is_rto"], pred)})
        fitted[name] = (pipe, p)
        print(f"{name:20s} CV AUC {cv:.3f} | test AUC {rows[-1]['test_auc']:.3f} | "
              f"F1 {rows[-1]['f1']:.3f} | recall {rows[-1]['recall']:.3f}")
    comp = pd.DataFrame(rows).round(4)
    comp.to_csv(os.path.join(out, "model_comparison.csv"), index=False)
    best = comp.sort_values("cv_auc", ascending=False).iloc[0]["model"]
    pipe, p = fitted[best]
    y = te["is_rto"].values
    pred = (p >= THRESHOLD).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred).ravel()
    metrics = {"best_model": best, "threshold": THRESHOLD, "train_size": len(tr), "test_size": len(te),
               "accuracy": accuracy_score(y, pred), "precision": precision_score(y, pred),
               "recall": recall_score(y, pred), "f1": f1_score(y, pred), "roc_auc": roc_auc_score(y, p),
               "avg_precision": average_precision_score(y, p), "brier": brier_score_loss(y, p),
               "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}
    json.dump(metrics, open(os.path.join(out, "metrics.json"), "w"), indent=2)
    print(f"\nBest model (by CV ROC-AUC): {best}\n")
    for k in ["accuracy", "precision", "recall", "f1", "roc_auc"]:
        print(f"  {k:10s}: {metrics[k]:.3f}")
    print(f"  confusion : TN={tn} FP={fp} FN={fn} TP={tp}")

    # feature importance
    names = [n.split("__", 1)[1] for n in pipe.named_steps["pre"].get_feature_names_out()]
    mdl = pipe.named_steps["model"]
    vals = np.abs(mdl.coef_[0]) if hasattr(mdl, "coef_") else mdl.feature_importances_
    fi = pd.DataFrame({"feature": names, "importance": vals}).sort_values("importance", ascending=False)
    fi.to_csv(os.path.join(out, "feature_importance.csv"), index=False)
    print("\nTop 8 features:\n", fi.head(8).to_string(index=False))

    # charts
    cm = np.array([[tn, fp], [fn, tp]])
    fig, ax = plt.subplots(figsize=(4.5, 4)); ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1], ["Delivered", "RTO"]); ax.set_yticks([0, 1], ["Delivered", "RTO"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.set_title("Confusion Matrix (test set)")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=13,
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    fig.tight_layout(); fig.savefig(os.path.join(out, "confusion_matrix.png"), dpi=120); plt.close(fig)
    fpr, tpr, _ = roc_curve(y, p)
    fig, ax = plt.subplots(figsize=(4.5, 4)); ax.plot(fpr, tpr, label=f"AUC = {metrics['roc_auc']:.3f}")
    ax.plot([0, 1], [0, 1], "--", color="gray"); ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate"); ax.set_title("ROC Curve"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out, "roc_curve.png"), dpi=120); plt.close(fig)

    pr, rc, _ = precision_recall_curve(y, p)
    fig, ax = plt.subplots(figsize=(4.5, 4)); ax.plot(rc, pr, label=f"AP = {metrics['avg_precision']:.3f}")
    ax.axhline(y.mean(), ls="--", color="gray", label="Base rate"); ax.set_xlabel("Recall")
    ax.set_ylabel("Precision"); ax.set_title("Precision-Recall Curve"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out, "pr_curve.png"), dpi=120); plt.close(fig)
    fy, fx = calibration_curve(y, p, n_bins=8, strategy="quantile")
    fig, ax = plt.subplots(figsize=(4.5, 4)); ax.plot(fx, fy, "o-", label=f"Model (Brier {metrics['brier']:.3f})")
    ax.plot([0, 1], [0, 1], "--", color="gray", label="Perfect"); ax.set_xlabel("Predicted risk")
    ax.set_ylabel("Actual RTO rate"); ax.set_title("Calibration Curve"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out, "calibration.png"), dpi=120); plt.close(fig)

    path = os.path.join(ROOT, "models", "rto_model.joblib")
    joblib.dump({"pipeline": pipe, "pin_map": pin_map, "global_rate": g, "features": cols,
                 "best_model": best}, path)
    print(f"\nSaved model -> {path}\nSaved reports -> {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
