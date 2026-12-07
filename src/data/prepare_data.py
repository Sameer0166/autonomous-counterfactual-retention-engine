import os
import numpy as np
import pandas as pd
import sklearn.utils.validation as _val
from sklift.datasets import fetch_hillstrom

# Compatibility shim for econml on scikit-learn >= 1.8 where force_all_finite was replaced by ensure_all_finite
_orig_check_array = _val.check_array


def _patched_check_array(*args, **kwargs):
    if "force_all_finite" in kwargs:
        val = kwargs.pop("force_all_finite")
        if "ensure_all_finite" not in kwargs:
            kwargs["ensure_all_finite"] = val
    return _orig_check_array(*args, **kwargs)


_val.check_array = _patched_check_array

RAW_DIR = "data/raw"
PROCESSED_DIR = "data/processed"


def build_hillstrom_dataset() -> pd.DataFrame:
    """Download, clean, and save the 64,000-row Hillstrom MineThatData benchmark."""
    print("1. Fetching Kevin Hillstrom MineThatData dataset...")
    bunch = fetch_hillstrom(target_col="visit", return_X_y_t=False)

    df = bunch.data.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    target_name = bunch.target.name.strip().lower() if getattr(bunch.target, "name", None) else "visit"
    treatment_name = bunch.treatment.name.strip().lower() if getattr(bunch.treatment, "name", None) else "segment"

    df[target_name] = bunch.target.values
    df[treatment_name] = bunch.treatment.values

    if "zip_code" in df.columns:
        df["zip_code"] = df["zip_code"].replace({"Surburban": "Suburban"})

    # Binary treatment: 1 if Mens or Womens E-Mail, 0 if No E-Mail
    seg_col = "segment" if "segment" in df.columns else treatment_name
    df["treatment"] = (df[seg_col].astype(str) != "No E-Mail").astype(int)

    cat_cols = [c for c in ["history_segment", "zip_code", "channel", "segment"] if c in df.columns and c != "treatment"]
    df_encoded = pd.get_dummies(df, columns=cat_cols, drop_first=True, dtype=int)

    df.to_csv(os.path.join(RAW_DIR, "hillstrom_raw.csv"), index=False)
    out_path = os.path.join(PROCESSED_DIR, "hillstrom_clean.csv")
    df_encoded.to_csv(out_path, index=False)

    outcome_col = "visit" if "visit" in df_encoded.columns else target_name
    print(f"   Saved cleaned Hillstrom dataset: {df_encoded.shape} -> {out_path}")
    print(f"   Treatment split: {df_encoded['treatment'].value_counts(normalize=True).round(3).to_dict()}")
    print(
        f"   {outcome_col.capitalize()} rate (Control vs Treated): "
        f"{df_encoded[df_encoded['treatment']==0][outcome_col].mean():.4f} vs "
        f"{df_encoded[df_encoded['treatment']==1][outcome_col].mean():.4f}"
    )
    return df_encoded


def build_synthetic_crm_dataset(n_samples: int = 10000, seed: int = 42) -> pd.DataFrame:
    """
    Generate a privacy-safe synthetic SaaS/CRM dataset with known ground-truth CATE
    and explicit uplift cohorts (Persuadable, Sure Thing, Lost Cause, Sleeping Dog).
    """
    print("\n2. Generating privacy-safe Synthetic CRM dataset...")
    rng = np.random.default_rng(seed)

    tenure_months = rng.integers(1, 48, size=n_samples)
    monthly_spend = np.round(rng.lognormal(mean=4.0, sigma=0.5, size=n_samples), 2)
    usage_drop_pct = np.round(np.clip(rng.beta(a=2.0, b=4.0, size=n_samples) * 100, 0, 100), 1)
    support_tickets = rng.poisson(lam=1.4, size=n_samples)
    days_since_login = rng.integers(0, 45, size=n_samples)
    is_annual_plan = rng.binomial(1, 0.35, size=n_samples)

    logit_p = -0.2 + 0.015 * usage_drop_pct - 0.3 * is_annual_plan
    propensity = np.clip(1 / (1 + np.exp(-logit_p)), 0.15, 0.85)
    treatment = rng.binomial(1, propensity)

    logit_y0 = (
        1.2
        + 0.04 * tenure_months
        - 0.035 * usage_drop_pct
        - 0.25 * support_tickets
        - 0.03 * days_since_login
        + 0.8 * is_annual_plan
    )
    prob_y0 = 1 / (1 + np.exp(-logit_y0))

    true_cate = (
        0.22 * ((usage_drop_pct >= 20) & (usage_drop_pct <= 65)).astype(float)
        + 0.10 * (tenure_months >= 6).astype(float)
        - 0.28 * (support_tickets >= 3).astype(float)
        - 0.12 * (is_annual_plan == 1).astype(float)
        + rng.normal(0, 0.02, size=n_samples)
    )
    true_cate = np.clip(true_cate, -0.45, 0.55)

    prob_y1 = np.clip(prob_y0 + true_cate, 0.01, 0.99)
    observed_prob = np.where(treatment == 1, prob_y1, prob_y0)
    retained = rng.binomial(1, observed_prob)

    conditions = [
        true_cate < -0.05,
        (true_cate >= 0.10),
        (prob_y0 >= 0.65) & (true_cate < 0.10),
    ]
    choices = ["Sleeping Dog", "Persuadable", "Sure Thing"]
    cohort = np.select(conditions, choices, default="Lost Cause")

    df_crm = pd.DataFrame({
        "customer_id": [f"CUST_{i:05d}" for i in range(1, n_samples + 1)],
        "tenure_months": tenure_months,
        "monthly_spend": monthly_spend,
        "usage_drop_pct": usage_drop_pct,
        "support_tickets": support_tickets,
        "days_since_login": days_since_login,
        "is_annual_plan": is_annual_plan,
        "propensity_score": np.round(propensity, 4),
        "treatment": treatment,
        "retained": retained,
        "true_cate": np.round(true_cate, 4),
        "true_cohort": cohort,
    })

    out_path = os.path.join(PROCESSED_DIR, "synthetic_crm.csv")
    df_crm.to_csv(out_path, index=False)

    print(f"   Saved Synthetic CRM dataset: {df_crm.shape} -> {out_path}")
    print(f"   Ground-truth cohort distribution:\n{df_crm['true_cohort'].value_counts().to_string()}")
    return df_crm


if __name__ == "__main__":
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    build_hillstrom_dataset()
    build_synthetic_crm_dataset()
    print("\nStep 1 Data Pipeline Complete!")
