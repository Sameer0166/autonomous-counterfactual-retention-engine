import os
import joblib
import pandas as pd
import sklearn.utils.validation as _val
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

# Compatibility shim for econml on scikit-learn >= 1.8
_orig_check_array = _val.check_array


def _patched_check_array(*args, **kwargs):
    if "force_all_finite" in kwargs:
        val = kwargs.pop("force_all_finite")
        if "ensure_all_finite" not in kwargs:
            kwargs["ensure_all_finite"] = val
    return _orig_check_array(*args, **kwargs)


_val.check_array = _patched_check_array

MODEL_PATH = os.getenv("MODEL_PATH", "models/causal_forest_crm.joblib")

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Autonomous Counterfactual Customer Retention API",
    version="1.0.0",
    description="Real-time CATE uplift scoring, cohort routing, and net retention ROI calculator.",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

artifact = joblib.load(MODEL_PATH)
causal_model = artifact["model"]
feature_cols = artifact["feature_cols"]


class CustomerScoreRequest(BaseModel):
    customer_id: str = Field(..., min_length=1, max_length=64, examples=["CUST_00042"])
    tenure_months: int = Field(..., ge=1, le=240, examples=[14])
    monthly_spend: float = Field(..., gt=0, le=100000, examples=[120.0])
    usage_drop_pct: float = Field(..., ge=0.0, le=100.0, examples=[38.5])
    support_tickets: int = Field(..., ge=0, le=100, examples=[1])
    days_since_login: int = Field(..., ge=0, le=365, examples=[12])
    is_annual_plan: int = Field(..., ge=0, le=1, examples=[0])
    offer_cost: float = Field(default=10.0, ge=0.0, le=10000.0, examples=[10.0])
    retention_value_multiplier: float = Field(default=3.0, ge=0.1, le=24.0, examples=[3.0])


class CustomerScoreResponse(BaseModel):
    customer_id: str
    predicted_cate: float
    expected_retained_value: float
    expected_net_value: float
    cohort: str
    recommended_action: str


def classify_cohort_and_action(pred_cate: float, expected_net_value: float) -> tuple[str, str]:
    if pred_cate < -0.05:
        return "Sleeping Dog", "SUPPRESS_OUTREACH"
    if pred_cate >= 0.08 and expected_net_value > 0:
        return "Persuadable", "TRIGGER_RETENTION_OFFER"
    if pred_cate >= 0.08 and expected_net_value <= 0:
        return "Persuadable", "HOLD_LOW_NET_ROI"
    if pred_cate < 0.02 and abs(pred_cate) <= 0.05:
        return "Sure Thing / Low Lift", "SKIP_NO_OFFER"
    return "Lost Cause / Marginal", "SKIP_NO_OFFER"


@app.get("/")
def root() -> dict:
    return {
        "service": "Autonomous Counterfactual Customer Retention API",
        "status": "running",
        "endpoints": ["/health", "/score", "/docs"],
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "model_loaded": True, "features": feature_cols}


@app.post("/score", response_model=CustomerScoreResponse)
@limiter.limit("60/minute")
def score_customer(request: Request, payload: CustomerScoreRequest) -> CustomerScoreResponse:
    try:
        row = pd.DataFrame([{col: getattr(payload, col) for col in feature_cols}])
        pred_cate = float(causal_model.effect(row).ravel()[0])
        retained_value = pred_cate * payload.monthly_spend * payload.retention_value_multiplier
        net_value = retained_value - payload.offer_cost
        cohort, action = classify_cohort_and_action(pred_cate, net_value)

        return CustomerScoreResponse(
            customer_id=payload.customer_id,
            predicted_cate=round(pred_cate, 4),
            expected_retained_value=round(retained_value, 2),
            expected_net_value=round(net_value, 2),
            cohort=cohort,
            recommended_action=action,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Scoring failed: {exc}") from exc
