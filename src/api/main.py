import hmac
import os
from pathlib import Path

import joblib
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app import auth
from app.config import ROOT, get_bool, get_list, get_setting
from app.logging_utils import log_exception
from app.security import CUSTOMER_ID_RE, is_public_ip

MODEL_PATH = os.getenv("MODEL_PATH") or str(Path(ROOT) / "models" / "causal_forest_crm.joblib")
SESSION_COOKIE = "retention_session"
MIN_API_KEY_LENGTH = 24
MAX_BODY_BYTES = 16 * 1024
ENABLE_DOCS = get_bool("ENABLE_API_DOCS")
CORS_ORIGINS = [o for o in get_list("CORS_ALLOWED_ORIGINS") if o != "*"]

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Autonomous Counterfactual Customer Retention API",
    version="1.1.0",
    description="Real-time CATE uplift scoring, cohort routing, and net retention ROI calculator.",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url=None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
if CORS_ORIGINS:  # with none configured, browsers are limited to same-origin requests
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

artifact = joblib.load(MODEL_PATH)
causal_model = artifact["model"]
feature_cols = artifact["feature_cols"]


@app.middleware("http")
async def harden(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and (length is None or not length.isdigit() or int(length) > MAX_BODY_BYTES):
        return JSONResponse({"detail": "Request body missing a length or too large."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Field names and reasons only; submitted values are never echoed back.
    errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


class CustomerScoreRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    customer_id: str = Field(
        ..., min_length=1, max_length=64, pattern=CUSTOMER_ID_RE.pattern, examples=["CUST_00042"]
    )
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


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


def require_scorer(request: Request) -> None:
    """A service API key, or a signed-in admin/analyst session cookie."""
    supplied = request.headers.get("x-api-key", "")
    expected = get_setting("SCORING_API_KEY")
    if supplied and len(expected) >= MIN_API_KEY_LENGTH and hmac.compare_digest(supplied.encode(), expected.encode()):
        return
    token = request.cookies.get(SESSION_COOKIE)
    user = auth.resolve_api_session(token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    origin = request.headers.get("origin")
    if origin and origin.lower() not in CORS_ORIGINS and origin.split("//")[-1] != request.headers.get("host"):
        raise HTTPException(status_code=403, detail="Cross-site request refused.")
    if not user.can_write:
        raise HTTPException(status_code=403, detail="Your role cannot score events.")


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
        "endpoints": ["/health", "/auth/login", "/auth/logout", "/score"],
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "model_loaded": True, "features": feature_cols}


@app.post("/auth/login")
@limiter.limit("10/minute")
def login(request: Request, response: Response, payload: LoginRequest) -> dict:
    address = get_remote_address(request)
    result = auth.attempt_login(payload.username, payload.password, address if is_public_ip(address) else None)
    if result.retry_after:
        raise HTTPException(429, detail=result.message, headers={"Retry-After": str(result.retry_after)})
    if result.user is None:
        raise HTTPException(401, detail="Invalid username or password.")
    response.set_cookie(
        SESSION_COOKIE,
        auth.create_api_session(result.user),
        max_age=auth.api_session_seconds(),
        httponly=True,
        secure=True,
        samesite="strict",
    )
    return {"username": result.user.username, "role": result.user.role}


@app.post("/auth/logout")
def logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        auth.revoke_api_session(token)
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="strict")
    return {"status": "signed_out"}


@app.post("/score", response_model=CustomerScoreResponse, dependencies=[Depends(require_scorer)])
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
        log_exception("api.scoring_failed")
        raise HTTPException(status_code=500, detail="Scoring failed.") from exc
