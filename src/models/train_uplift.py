import os
import joblib
import numpy as np
import pandas as pd
import sklearn.utils.validation as _val
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, mean_absolute_error, root_mean_squared_error
from econml.metalearners import XLearner
from econml.dml import CausalForestDML
from sklift.metrics import qini_auc_score, uplift_at_k

# Compatibility shim for econml on scikit-learn >= 1.8
_orig_check_array = _val.check_array


def _patched_check_array(*args, **kwargs):
    if "force_all_finite" in kwargs:
        val = kwargs.pop("force_all_finite")
        if "ensure_all_finite" not in kwargs:
            kwargs["ensure_all_finite"] = val
    return _orig_check_array(*args, **kwargs)


_val.check_array = _patched_check_array

MODELS_DIR = "models"
PROCESSED_DIR = "data/processed"


def evaluate_synthetic_crm() -> CausalForestDML:
    """Train baseline and causal uplift models on the synthetic CRM dataset."""
    print("=== 1. Training on Synthetic CRM Dataset (10,000 rows) ===")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "synthetic_crm.csv"))

    feature_cols = [
        "tenure_months",
        "monthly_spend",
        "usage_drop_pct",
        "support_tickets",
        "days_since_login",
        "is_annual_plan",
    ]
    X = df[feature_cols].copy()
    T = df["treatment"].astype(int).values
    Y = df["retained"].astype(int).values
    true_cate = df["true_cate"].values

    X_train, X_test, T_train, T_test, Y_train, Y_test, cate_train, cate_test = train_test_split(
        X, T, Y, true_cate, test_size=0.3, random_state=42, stratify=T
    )

    clf_baseline = LGBMClassifier(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1)
    clf_baseline.fit(X_train, Y_train)
    baseline_auc = roc_auc_score(Y_test, clf_baseline.predict_proba(X_test)[:, 1])
    print(f"   Baseline LightGBM (predicting Y) Test ROC-AUC: {baseline_auc:.4f}")

    x_learner = XLearner(
        models=LGBMClassifier(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1),
        cate_models=LGBMRegressor(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1),
    )
    x_learner.fit(Y_train, T_train, X=X_train)
    x_pred = x_learner.effect(X_test).ravel()
    print(
        f"   X-Learner vs true_cate -> MAE: {mean_absolute_error(cate_test, x_pred):.4f} | "
        f"RMSE: {root_mean_squared_error(cate_test, x_pred):.4f} | "
        f"Corr: {np.corrcoef(cate_test, x_pred)[0, 1]:.4f}"
    )

    cf_dml = CausalForestDML(
        model_y=LGBMRegressor(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1),
        model_t=LGBMRegressor(n_estimators=150, learning_rate=0.05, random_state=42, verbose=-1),
        n_estimators=200,
        min_samples_leaf=20,
        random_state=42,
        verbose=0,
    )
    cf_dml.fit(Y_train, T_train, X=X_train)
    cf_pred = cf_dml.effect(X_test).ravel()
    print(
        f"   CausalForestDML vs true_cate -> MAE: {mean_absolute_error(cate_test, cf_pred):.4f} | "
        f"RMSE: {root_mean_squared_error(cate_test, cf_pred):.4f} | "
        f"Corr: {np.corrcoef(cate_test, cf_pred)[0, 1]:.4f}"
    )

    feat_imp = pd.Series(cf_dml.feature_importances_, index=feature_cols).sort_values(ascending=False)
    print("   CausalForestDML Feature Importances (treatment heterogeneity drivers):")
    for k, v in feat_imp.items():
        print(f"     - {k}: {v:.4f}")

    scored_df = X_test.copy()
    scored_df["treatment"] = T_test
    scored_df["retained"] = Y_test
    scored_df["true_cate"] = cate_test
    scored_df["pred_cate_cf"] = np.round(cf_pred, 4)
    scored_df["pred_cate_xlearner"] = np.round(x_pred, 4)
    scored_df["baseline_y_prob"] = np.round(clf_baseline.predict_proba(X_test)[:, 1], 4)

    scored_df.to_csv(os.path.join(PROCESSED_DIR, "scored_crm_test.csv"), index=False)
    joblib.dump(
        {"model": cf_dml, "feature_cols": feature_cols},
        os.path.join(MODELS_DIR, "causal_forest_crm.joblib"),
    )
    print(f"   Saved model -> {os.path.join(MODELS_DIR, 'causal_forest_crm.joblib')}")
    return cf_dml


def evaluate_hillstrom() -> None:
    """Evaluate X-Learner uplift ranking on the 64,000-row Hillstrom dataset."""
    print("\n=== 2. Evaluating Uplift on Hillstrom Benchmark (64,000 rows) ===")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "hillstrom_clean.csv"))

    target_col = "visit"
    drop_cols = {target_col, "treatment", "conversion", "spend"}
    feature_cols = [c for c in df.columns if c not in drop_cols and pd.api.types.is_numeric_dtype(df[c])]

    X = df[feature_cols].copy()
    T = df["treatment"].astype(int).values
    Y = df[target_col].astype(int).values

    X_train, X_test, T_train, T_test, Y_train, Y_test = train_test_split(
        X, T, Y, test_size=0.3, random_state=42, stratify=T
    )

    x_learner = XLearner(
        models=LGBMClassifier(n_estimators=120, learning_rate=0.05, random_state=42, verbose=-1),
        cate_models=LGBMRegressor(n_estimators=120, learning_rate=0.05, random_state=42, verbose=-1),
    )
    x_learner.fit(Y_train, T_train, X=X_train)
    uplift_scores = x_learner.effect(X_test).ravel()

    qini = qini_auc_score(Y_test, uplift_scores, T_test)
    top30 = uplift_at_k(Y_test, uplift_scores, T_test, strategy="by_group", k=0.3)
    print(f"   Hillstrom (visit) Qini AUC Score: {qini:.4f}")
    print(f"   Hillstrom (visit) Uplift@30%:     {top30:.4f}")


if __name__ == "__main__":
    os.makedirs(MODELS_DIR, exist_ok=True)
    evaluate_synthetic_crm()
    evaluate_hillstrom()
    print("\nStep 2 Causal Modeling & Evaluation Complete!")

