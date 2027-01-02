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
   - Multi-user authentication with Argon2id password hashing, login lockout, expiring sessions, Admin / Analyst / Viewer roles, per-user data isolation, and emailed one-time password reset codes (see [Security](#security)).
   - Centralized data access layer (`app/db_store.py`) with pooled PostgreSQL (Supabase Session Pooler) connections, and a temporary local SQLite fallback when the cloud database is unreachable.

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
│   ├── dashboard.py                  # Streamlit UI, simulator and visual analytics
│   ├── auth.py                       # Registration, login, lockout, sessions, password reset
│   ├── security.py                   # Hashing, validation, roles, SSRF and CSV-injection guards
│   ├── db_store.py                   # PostgreSQL / SQLite data access, owner-scoped queries
│   ├── admin.py                      # Admin-only operations (role checked server-side)
│   ├── backup.py                     # Encrypted backups with rotation
│   ├── data_prep.py                  # Upload validation and cleaning
│   ├── mailer.py                     # SMTP / webhook email
│   ├── config.py                     # Settings from environment or Streamlit secrets
│   └── logging_utils.py              # Structured JSON logging
├── src/
│   ├── api/main.py                   # FastAPI scoring service
│   ├── automation/event_router.py    # Event routing with retry and dead-letter queue
│   ├── data/prepare_data.py          # Dataset generation
│   └── models/                       # Training and diagnostics
├── automation/windmill_auth_mailer.py  # Windmill email script
├── sql/supabase_rls.sql              # Optional Supabase row-level-security hardening
├── data/processed/scored_crm_test.csv  # Held-out cohort with CATE scores
├── models/causal_forest_crm.joblib   # Trained CausalForestDML artifact
├── reports/                          # Diagnostics output
├── tests/
├── requirements.txt                  # Runtime dependencies
└── requirements-dev.txt              # Test, audit and retraining tools
```

---

## Database Schema (PostgreSQL / SQLite)

Tables are created, and older ones upgraded in place, on first connection:

- **`users`**: username, display name, email, Argon2id password hash, role, session version, hashed reset code.
- **`user_events`** / **`user_scenarios`**: scored events and saved simulations, each owned by a `user_id`.
- **`login_attempts`**: recent attempts used for lockout.
- **`api_sessions`**: hashes of API session tokens and their expiry.

---

## Security

| Area | Behaviour |
| :--- | :--- |
| Passwords | Argon2id; older PBKDF2 hashes are upgraded at the next successful login |
| Lockout | 5 failed attempts per username within 15 minutes (20 per public IP) |
| Sessions | UI: 30 minutes idle, 8 hours maximum. API: `HttpOnly`, `Secure`, `SameSite=Strict` cookie |
| Roles | `admin`, `analyst`, `viewer`; checked against the database, not the browser |
| Password reset | Emailed 6-digit code, 15-minute expiry, 5 guesses. Requires SMTP or a webhook |
| Uploads | 5 MB, 50,000 rows, 100 columns; exports are protected against spreadsheet formulas |
| Errors and logs | Generic messages to users; JSON logs server-side, without passwords or codes |

**Admins:** register the account first, then put its username in `ADMIN_USERNAMES`. It is promoted at the next sign-in.

**Known limits:** email addresses are not verified at sign-up, and someone who knows a username can lock it for 15 minutes by guessing.

**Backups:** set `BACKUP_ENCRYPTION_KEY`, then run `python -m app.backup run` (also `verify`, `restore`). The app makes one daily while it is in use, but Streamlit Cloud's disk is temporary, so run backups from your own machine too, and never publish them.

---

## Local Installation & Reproduction

### 1. Clone and Install Dependencies
```bash
git clone https://github.com/Sameer0166/autonomous-counterfactual-retention-engine.git
cd autonomous-counterfactual-retention-engine
pip install -r requirements.txt
```

### 2. Configure Runtime Secrets (Optional for Local SQLite Mode)
Without `DATABASE_URL` the app uses a local SQLite database at `data/app_users.db`. All settings are listed in `.env.example` (environment variables) and `.streamlit/secrets.toml.example` (Streamlit Cloud).

### 3. Launch the Workbench
```bash
streamlit run app/dashboard.py
```

Optional scoring API (`/score` needs `SCORING_API_KEY`, at least 24 characters, sent as `X-API-Key`, or a signed-in session):
```bash
uvicorn src.api.main:app --port 8000
```

Optional Windmill: set `SCORING_API_KEY` in your shell or `.env`, then run `docker compose -f docker-compose.windmill.yml up -d`. The compose file passes the key to scripts. Run `src/automation/windmill_retention_flow.py` with at least one event. On Linux, start the API with `--host 0.0.0.0` so the container can reach it (trusted networks only).

**Welcome email.** Each new account gets one welcome email (plain text and HTML) through the `SMTP_*` settings. Sign-up works without them; no email is sent. `APP_PUBLIC_URL` sets the link in it. To send it through Windmill instead, deploy `src/automation/windmill_welcome_flow.py` and set `WINDMILL_WELCOME_WEBHOOK_URL` and `WINDMILL_TOKEN`. Use the webhook that returns a job id straight away; SMTP is the fallback only if Windmill does not accept the job. A hosted Windmill host must be in `WEBHOOK_ALLOWED_HOSTS`. On the local Windmill, the compose file passes the `SMTP_*` values to scripts, so any script there can read them.

---

## Verification & Testing

Run the tests and security checks:

```bash
pip install -r requirements-dev.txt
python -m pytest -v
bandit -r app src automation
pip-audit -r requirements.txt
```

---

## Author

**Mohd Sameer Pasha**  
B.Tech in Computer Science and Engineering · Data Science & Causal Machine Learning  
- **GitHub:** [github.com/Sameer0166](https://github.com/Sameer0166)  
- **LinkedIn:** [linkedin.com/in/mohd-sameer-pasha-987785363](https://www.linkedin.com/in/mohd-sameer-pasha-987785363)  
- **Live System:** [Causal Retention Workbench](https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app)
