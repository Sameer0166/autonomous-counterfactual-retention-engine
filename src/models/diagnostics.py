import os
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn.utils.validation as _val
from sklearn.linear_model import LogisticRegression

# Compatibility shim for econml on scikit-learn >= 1.8
_orig_check_array = _val.check_array


def _patched_check_array(*args, **kwargs):
    if "force_all_finite" in kwargs:
        val = kwargs.pop("force_all_finite")
        if "ensure_all_finite" not in kwargs:
            kwargs["ensure_all_finite"] = val
    return _orig_check_array(*args, **kwargs)


_val.check_array = _patched_check_array

PROCESSED_DIR = "data/processed"
MODELS_DIR = "models"
REPORTS_DIR = "reports"


def compute_smd(X: pd.DataFrame, T: np.ndarray, weights: np.ndarray | None = None) -> pd.Series:
    """Compute Standardized Mean Difference (SMD) between treated (T=1) and control (T=0)."""
    if weights is None:
        weights = np.ones(len(X), dtype=float)

    t1 = T == 1
    t0 = T == 0
    w1 = weights[t1]
    w0 = weights[t0]

    smds = {}
    for col in X.columns:
        x1 = X.loc[t1, col].to_numpy(dtype=float)
        x0 = X.loc[t0, col].to_numpy(dtype=float)

        m1 = np.average(x1, weights=w1)
        m0 = np.average(x0, weights=w0)

        v1 = np.average((x1 - m1) ** 2, weights=w1)
        v0 = np.average((x0 - m0) ** 2, weights=w0)
        pooled_sd = np.sqrt(0.5 * (v1 + v0)) + 1e-12
        smds[col] = abs(m1 - m0) / pooled_sd

    return pd.Series(smds).sort_values(ascending=False)


def run_diagnostics() -> None:
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "synthetic_crm.csv"))
    artifact = joblib.load(os.path.join(MODELS_DIR, "causal_forest_crm.joblib"))
    cf_model = artifact["model"]
    feature_cols = artifact["feature_cols"]

    X = df[feature_cols].copy()
    T = df["treatment"].astype(int).values

    # Unweighted SMD
    smd_raw = compute_smd(X, T)

    # Propensity-weighted (IPTW) SMD
    ps_model = LogisticRegression(max_iter=1000)
    ps_model.fit(X, T)
    ps = np.clip(ps_model.predict_proba(X)[:, 1], 0.05, 0.95)
    iptw = np.where(T == 1, 1.0 / ps, 1.0 / (1.0 - ps))
    smd_iptw = compute_smd(X, T, weights=iptw)

    balance_df = pd.DataFrame({
        "smd_raw": smd_raw.round(4),
        "smd_iptw": smd_iptw.round(4),
        "balanced_lt_0_1": smd_iptw < 0.10,
    })
    print("=== Covariate Balance Check (SMD < 0.10 Target) ===")
    print(balance_df.to_string())

    # CATE heterogeneity importance plot
    imp = pd.Series(cf_model.feature_importances_, index=feature_cols).sort_values(ascending=True)
    plt.figure(figsize=(8, 4.5))
    imp.plot(kind="barh")
    plt.title("CausalForestDML Feature Importance (Treatment Effect Drivers)")
    plt.xlabel("Normalized Importance")
    plt.tight_layout()
    out_img = os.path.join(REPORTS_DIR, "cate_feature_importance.png")
    plt.savefig(out_img, dpi=150)
    plt.close()
    print(f"\nSaved CATE feature importance plot -> {out_img}")


if __name__ == "__main__":
    os.makedirs(REPORTS_DIR, exist_ok=True)
    run_diagnostics()
