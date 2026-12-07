# Autonomous Counterfactual Customer Retention Engine

An end-to-end applied causal machine learning, event-driven decision routing, and interactive retention simulator built with a zero-cost, open-source stack (no paid API keys or subscription fees).

## What It Solves
Standard churn models rank customers by baseline risk (`P(churn)`), which wastes retention incentives on loyal users who would stay anyway, users who churn regardless, and **Sleeping Dogs** whose retention outreach backfires. This system estimates **Heterogeneous Treatment Effects (CATE)** using `EconML` (`CausalForestDML` and `XLearner`) and routes actions by expected net value:

$$\text{Expected Net Value} = \hat{\tau}(x) \times \text{Monthly Spend} \times \text{Multiplier} - \text{Offer Cost}$$

## Architecture & Stack
- **Data Pipeline (`src/data/prepare_data.py`):** Builds the 64,000-row Hillstrom MineThatData randomized benchmark and a 10,000-row privacy-safe synthetic CRM dataset with known ground-truth CATE and uplift cohorts.
- **Causal ML Models (`src/models/train_uplift.py`):** Benchmarks a `LightGBM` baseline against `XLearner` and `CausalForestDML` (`EconML`), evaluates Qini/Uplift@k on Hillstrom, and persists `models/causal_forest_crm.joblib`.
- **Real-Time Scoring API (`src/api/main.py`):** `FastAPI` service with `Pydantic` validation, `slowapi` rate limiting, cohort classification, and net-ROI calculation.
- **Event & DLQ Router (`src/automation/event_router.py`):** Retries transient failures, logs processed decisions to CSV, and isolates failed events into a Dead-Letter Queue (`data/processed/dlq_events.jsonl`) with replay support.
- **Interactive Simulator (`app/dashboard.py`):** `Streamlit` app for testing campaign budgets, offer costs, cohort breakdowns, and live customer events.
