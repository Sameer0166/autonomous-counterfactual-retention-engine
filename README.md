# Autonomous Counterfactual Customer Retention Engine

**An End-to-End Causal Inference, Econometric Uplift Modeling, and Automated Retention Decision System**

[![Live Deployment](https://img.shields.io/badge/Live_Demo-Streamlit_Cloud-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Causal Inference](https://img.shields.io/badge/Econometrics-CausalForestDML_(EconML)-0F172A?style=flat-square)](https://econml.azurewebsites.net/)
[![Database](https://img.shields.io/badge/PostgreSQL-Supabase_Cloud-3ECF8E?style=flat-square&logo=postgresql&logoColor=white)](https://supabase.com/)
[![Automation](https://img.shields.io/badge/Workflow_Automation-Windmill_&_SMTP-E5A93C?style=flat-square)](https://www.windmill.dev/)

**Live Production Workbench:** [https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app](https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app)

---

## Abstract & Problem Motivation

Traditional customer churn prediction models estimate baseline attrition risk $P(Y = 1 \mid X)$, implicitly assuming that contacting high-risk customers always yields positive retention. In empirical subscription environments, this assumption fails systematically: promotional outreach frequently triggers adverse reactions among latent dissatisfied users (**Sleeping Dogs**), while subsidizing customers who would have renewed organically (**Sure Things**) erodes net margin.

The **Autonomous Counterfactual Customer Retention Engine** reformulates retention intervention as a **heterogeneous treatment effect estimation and constrained economic optimization problem**. Using Double Machine Learning (`CausalForestDML`), the system estimates customer-level Conditional Average Treatment Effects ($\widehat{\text{CATE}}(x) = \mathbb{E}[Y(1) - Y(0) \mid X = x]$), translates causal lift into expected net monetary return under configurable campaign economics, suppresses negative-lift outreach, and persists user-level simulations and event logs in a cloud PostgreSQL backend.

---

## Core Engineering & Research Contributions

1. **Non-Parametric Heterogeneous Uplift Modeling (`CausalForestDML`):**
   - Decomposes treatment assignment and outcome nuisance functions via cross-fitted residualization before fitting honest causal trees over behavioral and billing covariates (`tenure_months`, `monthly_spend`, `usage_drop_pct`, `support_tickets`, `days_since_login`, `is_annual_plan`).
   - Achieves strong out-of-sample alignment between estimated and ground-truth individual treatment effects ($r = 0.8806$ on held-out evaluation cohorts).
2. **Economic Policy Optimization & Cohort Stratification:**
   - Evaluates individual expected net value after incentive cost and benchmarks budget-constrained causal ranking directly against naive churn-probability ranking across cumulative targeting deciles.
   - Enforces automated outreach suppression ($\widehat{\text{CATE}} < -0.05$) to eliminate negative-ROI interventions.
3. **Resilient Data Ingestion & Schema Normalization Pipeline:**
   - Includes a deterministic preprocessing layer (`prepare_dataset_safely`) capable of ingesting heterogeneous external CRM exports via alias resolution, currency/percentage sanitization, median imputation, deduplication, and domain boundary clipping.
4. **Full-Stack Production Deployment & Event Automation:**
   - Multi-user authentication system with salted PBKDF2-HMAC-SHA256 credential hashing, account lockout tracking, time-bound 6-digit password reset workflows, and transactional email notifications via Windmill webhooks and direct TLS SMTP.
   - Centralized data access layer (`app/db_store.py`) supporting cloud PostgreSQL (Supabase Session Pooler) with seamless local SQLite fallback.

---

## System Architecture

```text
+-----------------------------------------------------------------------------------+
|                        STREAMLIT INTERACTIVE WORKBENCH                            |
|  - Campaign Economics Simulator (Budget Cap, Offer Cost, LTV Multiplier)          |
|  - Cumulative Uplift vs. Naive Churn ROI Curves & Cohort Analytics (Plotly)       |
|  - Live Single-Customer Event Scorer & Custom CSV Auto-Cleaner                    |
+-----------------------------------------+-----------------------------------------+
                                          |
                    +---------------------+---------------------+
                    |                                           |
                    v                                           v
+---------------------------------------+   +---------------------------------------+
|       CAUSAL INFERENCE ENGINE         |   |    PERSISTENCE & EVENT AUTOMATION     |
|  - CausalForestDML (.joblib artifact) |   |  - app/db_store.py (Data Access Layer)|
|  - API-First / Local Model Fallback   |   |  - Supabase PostgreSQL (Cloud Prod)   |
|  - Policy Stratification & Suppression|   |  - SQLite Fallback & Windmill/SMTP    |
+---------------------------------------+   +---------------------------------------+
```

---

## Mathematical Formulation & Decision Policy

For customer $i$ with feature vector $X_i$, binary retention intervention $T_i \in \{0, 1\}$, monthly recurring spend $S_i$, LTV horizon multiplier $M$, and unit incentive cost $C_{\text{offer}}$, the expected net retention value of intervention is defined as:

$$\widehat{\text{CATE}}(X_i) = \mathbb{E}\left[Y_i(1) - Y_i(0) \mid X_i\right]$$

$$\text{Expected Net Value}_i = \left(\widehat{\text{CATE}}(X_i) \times S_i \times M\right) - C_{\text{offer}}$$

Given total campaign budget $B$, the policy selects the subset $\mathcal{S}^* \subseteq \{1, \dots, N\}$ maximizing cumulative expected net return subject to $\vert{}\mathcal{S}^*\vert{} \le \lfloor B / C_{\text{offer}} \rfloor$ and strict exclusion of negative-lift segments:

| Behavioral Cohort | Quantitative Decision Boundary | Operational Policy |
| :--- | :--- | :--- |
| **Persuadable** | $\widehat{\text{CATE}}(X_i) \ge 0.08 \;\land\; \text{Expected Net Value}_i > 0$ | **Trigger Retention Offer** (prioritized by net value within budget $B$) |
| **Sleeping Dog** | $\widehat{\text{CATE}}(X_i) < -0.05$ | **Suppress Outreach** (hard block to prevent treatment-induced churn) |
| **Sure Thing** | $P_{\text{baseline}}(Y_i = 1) \ge 0.70 \;\land\; \widehat{\text{CATE}}(X_i) < 0.05$ | **Skip Incentive** (organic renewal expected; preserve margin) |
| **Lost Cause / Low Lift** | All remaining observations | **Monitor / No Offer** (insufficient uplift to justify offer cost) |

---

## Repository Structure

```text
autonomous-counterfactual-retention-engine/
├── app/
│   ├── dashboard.py                  # Full-stack Streamlit UI, auth flow, simulator & visual analytics
│   └── db_store.py                   # PostgreSQL / SQLite persistence layer, PBKDF2 auth & SMTP mailer
├── automation/
│   ├── __init__.py
│   └── windmill_auth_mailer.py       # Event-driven transactional email handler for Windmill workflows
├── data/
│   └── processed/
│       └── scored_crm_test.csv       # Held-out evaluation cohort with baseline probabilities & CATE scores
├── models/
│   └── causal_forest_crm.joblib      # Serialized CausalForestDML model & feature schema
├── reports/                          # Covariate balance diagnostics (SMD/IPTW) & uplift evaluation outputs
├── src/
│   ├── automation/
│   │   └── windmill_retention_flow.py# Automated retention trigger pipeline
│   └── data/                         # Data generation and causal feature engineering modules
├── tests/                            # Automated verification and regression test suite
├── docker-compose.windmill.yml       # Local Windmill orchestration configuration
├── requirements.txt                  # Production Python dependencies
└── README.md                         # System documentation
```

---

## Database Schema (PostgreSQL / SQLite)

The persistence layer (`app/db_store.py`) automatically provisions three normalized relational tables upon initialization:

- **`users`**: Stores `username`, `display_name`, `email`, salted `password_hash` (`PBKDF2-HMAC-SHA256`, 100,000 iterations), `failed_attempts`, time-expiring `reset_code`, and UTC creation timestamps.
- **`user_events`**: Logs every live single-customer inference request with input covariates, `predicted_cate`, `expected_net_value`, assigned `cohort`, and `recommended_action` per authenticated operator.
- **`user_scenarios`**: Persists user-defined economic simulations (`budget_cap`, `offer_cost`, `multiplier`, and realized `expected_roi`) for cross-session comparison and CSV export.

---

## Local Installation & Reproduction

### 1. Clone and Install Dependencies
```bash
git clone [https://github.com/Sameer0166/autonomous-counterfactual-retention-engine.git](https://github.com/Sameer0166/autonomous-counterfactual-retention-engine.git)
cd autonomous-counterfactual-retention-engine
pip install -r requirements.txt
```

### 2. Configure Runtime Secrets (Optional for Local SQLite Mode)
When `DATABASE_URL` is unset, the workbench seamlessly initializes a local SQLite database at `data/app_users.db`. To connect to PostgreSQL and enable live SMTP email alerts:

```bash
export DATABASE_URL="postgresql://<user>:<password>@<host>:5432/postgres"
export SMTP_HOST="smtp.gmail.com"
export SMTP_PORT="587"
export SMTP_USER="your-email@gmail.com"
export SMTP_PASS="your-16-char-app-password"
export SMTP_FROM="your-email@gmail.com"
```

### 3. Launch the Workbench
```bash
streamlit run app/dashboard.py
```

---

## Verification & Testing

Run the automated test suite to validate causal scoring logic, cohort stratification rules, schema auto-cleaning, and database persistence:

```bash
pytest -v
```

---

## Author

**Mohd Sameer Pasha**  
B.Tech in Computer Science and Engineering · Data Science & Causal Machine Learning  
- **GitHub:** [github.com/Sameer0166](https://github.com/Sameer0166)  
- **LinkedIn:** [linkedin.com/in/mohd-sameer-pasha-987785363](https://www.linkedin.com/in/mohd-sameer-pasha-987785363)  
- **Live System:** [Causal Retention Workbench](https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app)
