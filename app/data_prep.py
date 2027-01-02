"""CSV validation, cleaning and CATE scoring for uploaded customer data."""
import io
import re

import numpy as np
import pandas as pd

MAX_UPLOAD_MB = 5
MAX_ROWS = 50_000
MAX_COLUMNS = 100
MIN_RECOGNISED_FEATURES = 3
SCORE_CHUNK = 2_500

REQUIRED_FEATURES = [
    "tenure_months",
    "monthly_spend",
    "usage_drop_pct",
    "support_tickets",
    "days_since_login",
    "is_annual_plan",
]

COLUMN_ALIASES = {
    "customer_id": ["customer_id", "user_id", "client_id", "account_id", "id"],
    "tenure_months": ["tenure_months", "tenure", "months_active", "account_age_months", "tenure_m"],
    "monthly_spend": ["monthly_spend", "spend", "mrr", "monthly_revenue", "arpu", "charge", "monthly_charge"],
    "usage_drop_pct": ["usage_drop_pct", "usage_drop", "drop_pct", "activity_drop", "usage_decline_pct"],
    "support_tickets": ["support_tickets", "tickets", "ticket_count", "open_tickets", "complaints"],
    "days_since_login": ["days_since_login", "days_inactive", "inactive_days", "last_login_days", "days_since_last_login"],
    "is_annual_plan": ["is_annual_plan", "annual_plan", "is_annual", "contract_type", "plan_type", "billing_cycle"],
}


class UploadError(ValueError):
    """A problem with the user's file. The message is safe to show."""


def _normalise(name) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def read_upload(content: bytes) -> pd.DataFrame:
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise UploadError(f"File is larger than {MAX_UPLOAD_MB} MB.")
    if b"\x00" in content[:4096]:
        raise UploadError("This does not look like a text CSV file.")
    try:
        df = pd.read_csv(io.BytesIO(content), nrows=MAX_ROWS + 1)
    except (ValueError, UnicodeDecodeError) as exc:  # includes pandas parser errors
        raise UploadError("Could not read that file. Save it as a UTF-8, comma-separated CSV.") from exc
    if df.empty:
        raise UploadError("The file has no data rows.")
    if len(df) > MAX_ROWS:
        raise UploadError(f"The file has more than {MAX_ROWS:,} rows.")
    if len(df.columns) > MAX_COLUMNS:
        raise UploadError(f"The file has more than {MAX_COLUMNS} columns.")
    names = [_normalise(c) for c in df.columns]
    if len(set(names)) != len(names):
        raise UploadError("Two columns have the same name once spaces, case and symbols are ignored.")
    recognised = [f for f in REQUIRED_FEATURES if set(COLUMN_ALIASES[f]) & set(names)]
    if len(recognised) < MIN_RECOGNISED_FEATURES:
        raise UploadError(
            f"Only {len(recognised)} of the 6 model columns were recognised; at least "
            f"{MIN_RECOGNISED_FEATURES} are needed: {', '.join(REQUIRED_FEATURES)}."
        )
    return df


def _clean_numeric_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        numeric = pd.to_numeric(series, errors="coerce")
    else:
        cleaned = (
            series.astype(str)
            .str.replace(r"[$€£₹,\s%]", "", regex=True)
            .replace({"": np.nan, "nan": np.nan, "None": np.nan, "null": np.nan, "N/A": np.nan, "na": np.nan})
        )
        numeric = pd.to_numeric(cleaned, errors="coerce")
    return numeric.replace([np.inf, -np.inf], np.nan)


def _clean_plan_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return (pd.to_numeric(series, errors="coerce").fillna(0) >= 0.5).astype(int)
    mapped = (
        series.astype(str)
        .str.strip()
        .str.lower()
        .map(
            {
                "1": 1, "1.0": 1, "true": 1, "yes": 1, "annual": 1, "yearly": 1, "year": 1,
                "0": 0, "0.0": 0, "false": 0, "no": 0, "monthly": 0, "month": 0,
            }
        )
    )
    num_fallback = _clean_numeric_series(series)
    combined = mapped.fillna(num_fallback).fillna(0)
    return (combined >= 0.5).astype(int)


def prepare_dataset_safely(raw_df: pd.DataFrame, model_artifact, progress=None) -> tuple[pd.DataFrame, dict]:
    df_clean = raw_df.copy()
    df_clean.columns = [_normalise(c) for c in df_clean.columns]

    mapped_aliases = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in df_clean.columns:
            continue
        for alias in aliases:
            if alias in df_clean.columns:
                df_clean[canonical] = df_clean[alias]
                mapped_aliases[canonical] = alias
                break

    if "customer_id" not in df_clean.columns:
        df_clean["customer_id"] = [f"CUST_{i+1:05d}" for i in range(len(df_clean))]
    else:
        df_clean["customer_id"] = (
            df_clean["customer_id"]
            .astype(str)
            .str.slice(0, 64)
            .replace({"": np.nan, "nan": np.nan})
            .fillna(pd.Series([f"CUST_{i+1:05d}" for i in range(len(df_clean))]))
        )

    defaults = {
        "tenure_months": 12.0,
        "monthly_spend": 100.0,
        "usage_drop_pct": 20.0,
        "support_tickets": 1.0,
        "days_since_login": 10.0,
    }
    imputed_cols = []
    for col in ["tenure_months", "monthly_spend", "usage_drop_pct", "support_tickets", "days_since_login"]:
        if col not in df_clean.columns:
            df_clean[col] = defaults[col]
            imputed_cols.append(col)
        else:
            s = _clean_numeric_series(df_clean[col])
            if s.isna().mean() > 0.5:
                raise UploadError(f"Column '{col}' is mostly empty or not numeric.")
            if s.isna().any():
                med = float(s.median()) if not s.dropna().empty else defaults[col]
                if np.isnan(med):
                    med = defaults[col]
                s = s.fillna(med)
                imputed_cols.append(col)
            df_clean[col] = s

    if "is_annual_plan" not in df_clean.columns:
        df_clean["is_annual_plan"] = 0
        imputed_cols.append("is_annual_plan")
    else:
        df_clean["is_annual_plan"] = _clean_plan_series(df_clean["is_annual_plan"])

    before_len = len(df_clean)
    df_clean = df_clean.drop_duplicates().reset_index(drop=True)
    dups_removed = before_len - len(df_clean)

    df_clean["tenure_months"] = df_clean["tenure_months"].clip(1, 240).round(0).astype(int)
    df_clean["monthly_spend"] = df_clean["monthly_spend"].clip(1.0, 100000.0).round(2)
    df_clean["usage_drop_pct"] = df_clean["usage_drop_pct"].clip(0.0, 100.0).round(2)
    df_clean["support_tickets"] = df_clean["support_tickets"].clip(0, 100).round(0).astype(int)
    df_clean["days_since_login"] = df_clean["days_since_login"].clip(0, 365).round(0).astype(int)
    df_clean["is_annual_plan"] = df_clean["is_annual_plan"].astype(int)

    if model_artifact is not None:
        X_in = df_clean[model_artifact["feature_cols"]]
        parts = []
        for start in range(0, len(X_in), SCORE_CHUNK):  # each row is scored on its own, so chunking is safe
            parts.append(model_artifact["model"].effect(X_in.iloc[start:start + SCORE_CHUNK]).ravel())
            if progress:
                progress(min(1.0, (start + SCORE_CHUNK) / len(X_in)))
        preds = np.concatenate(parts)
        df_clean["pred_cate_cf"] = np.round(preds, 4)
    elif "pred_cate_cf" not in df_clean.columns:
        df_clean["pred_cate_cf"] = 0.05
    else:
        df_clean["pred_cate_cf"] = _clean_numeric_series(df_clean["pred_cate_cf"]).fillna(0.0).clip(-1.0, 1.0)

    has_true_cate = "true_cate" in df_clean.columns
    has_churn_score = "baseline_y_prob" in df_clean.columns
    if not has_true_cate:
        df_clean["true_cate"] = df_clean["pred_cate_cf"]
    else:
        df_clean["true_cate"] = (
            _clean_numeric_series(df_clean["true_cate"]).fillna(df_clean["pred_cate_cf"]).clip(-1.0, 1.0)
        )

    if "baseline_y_prob" not in df_clean.columns:
        df_clean["baseline_y_prob"] = 0.5
    else:
        df_clean["baseline_y_prob"] = _clean_numeric_series(df_clean["baseline_y_prob"]).fillna(0.5).clip(0.0, 1.0)

    return df_clean, {
        "rows_final": len(df_clean),
        "has_true_cate": has_true_cate,
        "has_churn_score": has_churn_score,
        "dups_removed": dups_removed,
        "mapped_aliases": mapped_aliases,
        "imputed_cols": sorted(list(set(imputed_cols))),
    }
