import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, ns

def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(ns.qn("w:fill"), fill_hex)
    tcPr.append(shd)

def set_table_borders(table, color: str = "CBD5E1", sz: str = "6") -> None:
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(ns.qn("w:val"), "single")
        el.set(ns.qn("w:sz"), sz)
        el.set(ns.qn("w:space"), "0")
        el.set(ns.qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)

def add_page_number_to_run(run) -> None:
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(ns.qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(ns.qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(ns.qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(ns.qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)

def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(16)
    r.font.color.rgb = RGBColor(15, 23, 42)
    return p

def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(11)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor(30, 58, 138)
    return p

def add_h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(51, 65, 85)
    return p

def add_p(doc, text, bold_prefix="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(15, 23, 42)
    return p

def add_bullet(doc, text, bold_prefix=""):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(15, 23, 42)
    return p

def add_num(doc, text, bold_prefix=""):
    p = doc.add_paragraph(style="List Number")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(15, 23, 42)
    return p

def add_code_block(doc, code_text):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="6")
    cell = tbl.rows[0].cells[0]
    cell.width = Inches(6.5)
    set_cell_shading(cell, "F8FAFC")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(code_text)
    r.font.name = "Consolas"
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(15, 23, 42)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)

def add_table_block(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        cell = hdr_cells[idx]
        set_cell_shading(cell, "0F172A")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        run = p.add_run(text)
        run.bold = True
        run.font.name = "Calibri"
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(255, 255, 255)
        if col_widths:
            cell.width = Inches(col_widths[idx])
    for r_idx, row_vals in enumerate(rows):
        row_cells = table.add_row().cells
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_cells[c_idx]
            set_cell_shading(cell, bg)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(str(val))
            run.font.name = "Calibri"
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(15, 23, 42)
            if col_widths:
                cell.width = Inches(col_widths[c_idx])
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)

def add_fig_slot(doc, img_path, caption, fallback_text, width_in=5.8):
    if img_path and os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.keep_with_next = True
        p_img.add_run().add_picture(img_path, width=Inches(width_in))
    else:
        box = doc.add_table(rows=1, cols=1)
        box.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(box, color="94A3B8", sz="6")
        cell = box.rows[0].cells[0]
        cell.width = Inches(width_in)
        set_cell_shading(cell, "F1F5F9")
        cp = cell.paragraphs[0]
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(28)
        cp.paragraph_format.space_after = Pt(28)
        cr = cp.add_run(fallback_text)
        cr.italic = True
        cr.font.name = "Calibri"
        cr.font.size = Pt(10)
        cr.font.color.rgb = RGBColor(71, 85, 105)

    pcap = doc.add_paragraph()
    pcap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pcap.paragraph_format.space_before = Pt(4)
    pcap.paragraph_format.space_after = Pt(10)
    rcap = pcap.add_run(caption)
    rcap.bold = True
    rcap.font.name = "Calibri"
    rcap.font.size = Pt(10)
    rcap.font.color.rgb = RGBColor(51, 65, 85)

def build_comprehensive_doc(filename="Autonomous_Counterfactual_Customer_Retention_Engine_Documentation_v3.docx"):
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(1.0)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = hp.add_run("Innovation & Entrepreneurship Hub for Educated Rural Youth (SURE Trust - IERY)")
    hr.font.name = "Calibri"
    hr.font.size = Pt(9.5)
    hr.font.color.rgb = RGBColor(71, 85, 105)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fr1 = fp.add_run("Autonomous Counterfactual Customer Retention Engine   |   Page ")
    fr1.font.name = "Calibri"
    fr1.font.size = Pt(9.5)
    fr1.font.color.rgb = RGBColor(100, 116, 139)
    fr_pg = fp.add_run()
    fr_pg.font.name = "Calibri"
    fr_pg.font.size = Pt(9.5)
    add_page_number_to_run(fr_pg)

    # COVER PAGE
    p_org = doc.add_paragraph()
    p_org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_org.paragraph_format.space_before = Pt(24)
    r_org = p_org.add_run("Innovation & Entrepreneurship Hub for Educated Rural Youth (SURE Trust - IERY)")
    r_org.bold = True
    r_org.font.name = "Calibri"
    r_org.font.size = Pt(14)
    r_org.font.color.rgb = RGBColor(30, 58, 138)

    if os.path.exists("sure_trust_logo.png"):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(20)
        p_logo.paragraph_format.space_after = Pt(20)
        p_logo.add_run().add_picture("sure_trust_logo.png", width=Inches(1.8))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(36)
    p_title.paragraph_format.space_after = Pt(36)
    r_title = p_title.add_run("Autonomous Counterfactual Customer Retention Engine")
    r_title.bold = True
    r_title.font.name = "Calibri"
    r_title.font.size = Pt(24)
    r_title.font.color.rgb = RGBColor(15, 23, 42)

    for label, val in [
        ("The domain of the Project:", "Data Analytics & Causal Machine Learning"),
        ("Course:", "Data Analytics"),
        ("Team Mentors (and their designation):", "Keerthana V. Mam (Senior Executive - Business Analyst, EXL Service)"),
        ("Team Member:", "Mr. Mohd Sameer Pasha - Data Analytics"),
        ("Period of the project:", "July 2026 to December 2026"),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)
        rl = p.add_run(label + " ")
        rl.bold = True
        rl.font.name = "Calibri"
        rl.font.size = Pt(12)
        rv = p.add_run(val)
        rv.font.name = "Calibri"
        rv.font.size = Pt(12)

    doc.add_page_break()

    # DECLARATION
    p_dh = doc.add_paragraph()
    p_dh.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dh.paragraph_format.space_after = Pt(20)
    rdh = p_dh.add_run("Declaration")
    rdh.bold = True
    rdh.font.name = "Calibri"
    rdh.font.size = Pt(18)

    add_p(
        doc,
        "The project titled Autonomous Counterfactual Customer Retention Engine has been mentored by "
        "Keerthana V. Mam, organised by SURE Trust, from July 2026 to December 2026, for the benefit of "
        "the educated unemployed rural youth for gaining hands-on experience in working on industry relevant "
        "projects that would take them closer to the prospective employer. I declare that to the best of my "
        "knowledge the members of the team mentioned below, have worked on it successfully and enhanced "
        "their practical knowledge in the domain.",
    )

    p_tm = doc.add_paragraph()
    p_tm.paragraph_format.space_before = Pt(20)
    p_tm.paragraph_format.space_after = Pt(20)
    rtm1 = p_tm.add_run("Team Members:\n")
    rtm1.bold = True
    rtm1.font.name = "Calibri"
    rtm1.font.size = Pt(11.5)
    rtm2 = p_tm.add_run("Mr. Mohd Sameer Pasha")
    rtm2.font.name = "Calibri"
    rtm2.font.size = Pt(11.5)

    sig = doc.add_table(rows=1, cols=2)
    sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    sc0, sc1 = sig.rows[0].cells
    sp0 = sc0.paragraphs[0]
    r0a = sp0.add_run("Mentor's Name\n")
    r0a.bold = True
    r0a.font.name = "Calibri"
    r0a.font.size = Pt(11)
    r0b = sp0.add_run("Keerthana V.\nSenior Executive\nBusiness Analyst, EXL Service")
    r0b.font.name = "Calibri"
    r0b.font.size = Pt(11)

    sp1 = sc1.paragraphs[0]
    sp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1a = sp1.add_run("Prof. Radhakumari\n")
    r1a.bold = True
    r1a.font.name = "Calibri"
    r1a.font.size = Pt(11)
    r1b = sp1.add_run("Executive Director & Founder\nSURE Trust")
    r1b.font.name = "Calibri"
    r1b.font.size = Pt(11)

    doc.add_page_break()

    # TABLE OF CONTENTS
    p_tch = doc.add_paragraph()
    p_tch.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tch.paragraph_format.space_after = Pt(16)
    rtch = p_tch.add_run("TABLE OF CONTENTS")
    rtch.bold = True
    rtch.font.name = "Calibri"
    rtch.font.size = Pt(16)

    add_table_block(
        doc,
        ["Section", "Title", "Detailed Coverage"],
        [
            ["1", "Executive Summary", "Problem shift, datasets, IPTW balance, uplift models, ROI & production stack"],
            ["2", "Introduction", "Context, problem statement, scope, limitations, innovation component"],
            ["3", "Project Objectives", "Core objectives, deliverables, and final deployed workbench"],
            ["4", "Methodology and Results", "ETL, IPTW diagnostics, uplift models, API, Windmill/DLQ, UI, tests, repo"],
            ["5", "Social/Industry Relevance of the Project", "Industry alignment, practical applications, social value, skills, impact"],
            ["6", "Learning and Reflection", "Technical lessons, engineering challenges, overall reflection"],
            ["7", "Conclusion and Future Scope", "Conclusions, future roadmap, final closing statement"],
            ["A", "Technical Appendices", "API contracts, DLQ/event logs, SQL schema, and verification commands"],
        ],
        col_widths=[0.8, 2.5, 3.2],
    )
    add_p(doc, "Note: After embedding any final screenshots in Word, press Ctrl+A and F9 to refresh dynamic page numbers.", align=WD_ALIGN_PARAGRAPH.LEFT)

    doc.add_page_break()

    # CHAPTER 1: EXECUTIVE SUMMARY
    add_h1(doc, "1. Executive Summary")
    add_p(doc, "Recurring-revenue businesses across software-as-a-service (SaaS), telecommunications, fintech, and subscription commerce invest substantial budgets to keep customers active. Conventional customer retention workflows estimate baseline attrition risk and dispatch retention offers to the highest-risk accounts. That approach assumes that higher churn probability implies greater responsiveness to retention outreach. In practice, ranking strictly by churn risk misallocates budget: loyal customers who would renew without incentives receive unnecessary discounts, customers whose cancellation stems from structural factors unresponsive to outreach consume budget without returning, and sensitive customers can react negatively to unsolicited retention messages.")
    add_p(doc, "The Autonomous Counterfactual Customer Retention Engine replaces passive churn-risk sorting with counterfactual uplift estimation and budget-constrained economic policy routing. Instead of estimating only who might leave, the engine estimates how a customer's retention probability changes under intervention versus no intervention. Using Double Machine Learning (CausalForestDML) and unit-economic net value calculations, the system separates Persuadables from Sleeping Dogs, Sure Things, and Lost Causes.")
    add_bullet(doc, "The data preparation module (src/data/prepare_data.py) processes the 64,000-record Kevin Hillstrom MineThatData randomized email dataset (hillstrom_clean.csv, 19 columns after cleaning and one-hot encoding, showing two-week visit rates of 0.1062 in control versus 0.1670 in treated records) and generates a 10,000-row privacy-safe synthetic SaaS/CRM dataset (synthetic_crm.csv, 12 columns) containing six behavioral/billing features, bounded propensity scores (0.15 to 0.85), baseline retention probabilities, and ground-truth individual treatment effects (true_cate).")
    add_bullet(doc, "Prior to evaluating observational uplift models, Inverse Probability of Treatment Weighting (IPTW) diagnostics in src/models/diagnostics.py measured covariate balance via Standardized Mean Differences (SMD). Unweighted features showed imbalance on usage_drop_pct (SMD = 0.2439) and is_annual_plan (SMD = 0.1275); after IPTW weighting, all six covariates reached SMD <= 0.0016, below the 0.10 balance threshold.")
    add_bullet(doc, "On the 3,000-row held-out CRM test set, a baseline LightGBM retention classifier achieved Test ROC-AUC 0.7360 for baseline retention prediction, while causal uplift estimators directly modeled treatment lift against true_cate: EconML XLearner achieved MAE 0.1404, RMSE 0.1800, and correlation 0.6995, whereas EconML CausalForestDML achieved MAE 0.0698, RMSE 0.0842, and correlation 0.8806.")
    add_bullet(doc, "Under a $10,000 budget cap, $10.00 offer cost, and 3.0x LTV multiplier on the 3,000-row test cohort, the causal policy targeted 1,000 Persuadables, suppressed 338 Sleeping Dogs, and produced $47,287.43 in expected net ROI ($54,294 in realized causal net ROI, outperforming naive churn-risk targeting of the same 1,000-customer budget by +$47,246).")
    add_bullet(doc, "To support operational execution, the project provides a rate-limited FastAPI service (src/api/main.py) verified by pytest (4/4 passing tests), Windmill-compatible Python event flows (src/automation/windmill_retention_flow.py and automation/windmill_auth_mailer.py) with exponential backoff retries and a Dead-Letter Queue (dlq_events.jsonl), a multi-user Streamlit workbench deployed on Streamlit Community Cloud, and Supabase PostgreSQL persistence (app/db_store.py) with salted PBKDF2-HMAC-SHA256 authentication and SMTP email notifications.")

    doc.add_page_break()

    # CHAPTER 2: INTRODUCTION
    add_h1(doc, "2. Introduction")
    add_h2(doc, "2.1 Background and Context of the Project")
    add_p(doc, "Sustaining recurring revenue is central to subscription software, telecom plans, financial services, and membership businesses. Acquiring a new subscriber typically costs substantially more than retaining an existing one, making churn reduction a primary operational priority. Many organizations address churn by training supervised classification models that output a customer's probability of canceling within a given window based on usage frequency, engagement drop-off, login recency, billing cycle, and support ticket activity.")
    add_p(doc, "However, knowing that a customer is likely to churn does not tell an organization whether a retention offer will change that outcome. In causal decision terms, every customer has two potential retention outcomes under a binary outreach action: retention if treated, Y(1), and retention if untreated, Y(0). The individual causal effect is the difference between these two counterfactual states, Y(1) - Y(0). Because only one outcome is observed for a given customer in a single campaign interaction, estimating heterogeneous treatment effects requires causal machine learning rather than standard predictive classification alone.")
    add_p(doc, "Segmenting customers by counterfactual responsiveness highlights four distinct behavioral groups. Persuadables respond positively to retention outreach and stay when offered timely support or incentives. Sure Things remain active regardless of outreach, meaning promotional offers on them reduce net profit without increasing retention. Lost Causes churn even when contacted, making outreach spend unproductive. Sleeping Dogs experience a negative reaction to outreach—such as annoyance from promotional reminders or friction from ticket follow-ups—making them less likely to stay if contacted.")
    add_p(doc, "By combining heterogeneous treatment effect estimation with net monetary return calculations and automated workflow routing, a retention engine can direct scarce promotional funds toward Persuadables, avoid discounting Sure Things or chasing Lost Causes, and actively suppress outreach to Sleeping Dogs.")

    add_h2(doc, "2.2 Problem Statement")
    add_p(doc, "Retention teams frequently face two practical challenges: first, standard churn scoring cannot distinguish customers who will respond positively to retention outreach from those who have zero or negative uplift; second, many analytical prototypes often remain disconnected from real-time scoring APIs, resilient workflow automation, and persistent multi-user reporting.")
    add_p(doc, "The problem addressed by this project is: How can experimental and behavioral customer datasets be cleaned, validated for covariate balance, modeled with causal uplift estimators to estimate individual treatment effects, and deployed into an automated, fault-tolerant retention workbench that maximizes net retention ROI under budget constraints?")
    add_bullet(doc, "Prepare and standardize the 64,000-row Hillstrom randomized email benchmark alongside a 10,000-row synthetic SaaS/CRM dataset with explicit potential outcomes and ground-truth CATE.")
    add_bullet(doc, "Evaluate treatment-control balance using propensity scores and IPTW Standardized Mean Differences before estimating causal effects.")
    add_bullet(doc, "Benchmark a LightGBM baseline retention classifier against EconML XLearner and CausalForestDML estimators and identify key treatment heterogeneity drivers.")
    add_bullet(doc, "Expose real-time CATE inference and net-ROI policy routing through a FastAPI microservice with Pydantic boundary validation and slowapi rate limiting.")
    add_bullet(doc, "Automate event scoring and email alerts through Windmill-compatible Python flows with exponential backoff retries, Dead-Letter Queue logging/replay, and SMTP delivery.")
    add_bullet(doc, "Provide an interactive Streamlit workbench backed by Supabase PostgreSQL with salted PBKDF2 authentication, saved scenarios, and defensive CSV auto-cleaning.")

    add_h2(doc, "2.3 Scope of the Project")
    add_p(doc, "The scope of the Autonomous Counterfactual Customer Retention Engine spans six integrated functional areas across data engineering, causal inference, API engineering, workflow automation, cloud persistence, and web interface development.")
    add_h3(doc, "Data Preparation and Defensive Cleaning")
    add_p(doc, "The offline pipeline in src/data/prepare_data.py processes the 64,000-row Hillstrom dataset into hillstrom_clean.csv (19 columns) and generates the 10,000-row synthetic CRM dataset (synthetic_crm.csv, 12 columns). For interactive uploads in app/dashboard.py, prepare_dataset_safely normalizes column aliases, strips currency and percentage symbols, parses billing plan text, median-imputes missing numerics, drops duplicate rows, and clips out-of-range values.")
    add_h3(doc, "Causal Diagnostics and Uplift Modeling")
    add_p(doc, "The modeling pipeline computes unweighted and IPTW-weighted Standardized Mean Differences across covariates, trains a LightGBM baseline classifier alongside EconML XLearner and CausalForestDML estimators, evaluates CATE prediction accuracy and correlation on a 3,000-row held-out test set, and computes feature importance for treatment heterogeneity.")
    add_h3(doc, "Economic Policy Routing and Budget Simulation")
    add_p(doc, "The decision policy computes expected retained value and expected net value from predicted CATE, monthly spend, LTV multiplier, and offer cost, classifies customers into cohorts, suppresses negative-uplift outreach, and benchmarks cumulative causal ROI against naive churn-risk targeting.")
    add_h3(doc, "Real-Time Scoring API")
    add_p(doc, "A FastAPI service (src/api/main.py) serves GET /, GET /health, and POST /score using the serialized CausalForestDML artifact (models/causal_forest_crm.joblib), enforcing input bounds with Pydantic and limiting requests via slowapi (60/minute).")
    add_h3(doc, "Workflow Automation and Fault Tolerance")
    add_p(doc, "Orchestration scripts (src/automation/windmill_retention_flow.py, src/automation/event_router.py, and automation/windmill_auth_mailer.py) execute event scoring with exponential backoff retries, write valid decisions to decision_logs.csv, route HTTP 422 or exhausted errors to data/processed/dlq_events.jsonl with replay support, and send transactional SMTP email alerts.")
    add_h3(doc, "Interactive Web Workbench and Cloud Database")
    add_p(doc, "A Streamlit application (app/dashboard.py) provides single-screen Sign In, Sign Up, and Forgot Password flows, interactive Plotly ROI and cohort visuals, live single-customer event scoring, custom CSV cleaning/scoring, and persistent storage in Supabase PostgreSQL (app/db_store.py) with local SQLite fallback.")

    add_h2(doc, "2.4 Limitations of the Project")
    add_num(doc, "In live observational CRM data, each customer receives either treatment or control at a given observation point, so ground-truth individual lift Y(1) - Y(0) is not directly observable in both states at once. Ground-truth CATE accuracy (r = 0.8806) is therefore evaluated on the synthetic CRM generator, while external real-world validation uses the Hillstrom randomized experiment (visit outcome).")
    add_num(doc, "CausalForestDML relies on conditional ignorability and covariate overlap. Unobserved confounders—such as unlogged retention calls, competitor promotions, or account-specific contract terms—could bias uplift estimates if correlated with both treatment assignment and retention.")
    add_num(doc, "On the Hillstrom benchmark (visit outcome), the uncalibrated XLearner benchmark produced negative ranking metrics (Qini AUC = -0.1367, Uplift@30% = -0.0532), illustrating sensitivity to 2:1 treated-to-control arm imbalance, binary event sparsity, and lack of uplift calibration on that dataset.")
    add_num(doc, "The policy engine currently evaluates a single binary retention offer against non-intervention using a linear LTV multiplier rather than optimizing across multi-tier incentives or multi-period sequential dynamics.")
    add_num(doc, "Free-tier cloud hosting on Streamlit Community Cloud and Supabase has operational constraints: free-tier apps may sleep after 12 hours of inactivity, free Supabase projects pause after 7 days without activity within a 500 MB quota, and when no standalone FastAPI URL is set in SCORING_API_URL, the dashboard waits up to 3 seconds on the API request before running local in-process CausalForestDML inference.")
    add_num(doc, "Authentication provides salted PBKDF2-HMAC-SHA256 hashing, 3-strike security emails, and 15-minute 6-digit password reset codes, without IP-level rate limiting, pre-login email verification links, or PostgreSQL Row-Level Security (RLS) policies.")

    add_h2(doc, "2.5 Innovation Component of the Project")
    add_p(doc, "Many churn analytics projects stop at descriptive dashboards or standard classification metrics without translating causal lift into budget-aware decisions or fault-tolerant workflows. This project combines Double Machine Learning (CausalForestDML) with economic policy optimization, Dead-Letter Queue fault isolation, and multi-user cloud persistence using open-source software.")
    add_p(doc, "Key practical additions include explicit suppression of negative-lift Sleeping Dogs (predicted CATE < -0.05), ranking Persuadables by net monetary return after offer cost, automated retry/DLQ event routing, and a defensive CSV auto-cleaner that prepares messy external customer files for interactive uplift analysis.")

    doc.add_page_break()

    # CHAPTER 3: PROJECT OBJECTIVES
    add_h1(doc, "3. Project Objectives")
    add_h2(doc, "3.1 Objectives of the Project")
    add_p(doc, "The main objective of the project is to build and deploy a complete counterfactual customer retention engine that estimates heterogeneous treatment effects, allocates retention budgets toward positive-net-value segments, and automates decision workflows.")
    add_num(doc, "Construct a reproducible data preparation pipeline for the 64,000-row Hillstrom randomized email dataset and a 10,000-row synthetic SaaS/CRM dataset.")
    add_num(doc, "Verify treatment-control covariate balance using propensity weighting (IPTW) and Standardized Mean Differences (SMD < 0.10).")
    add_num(doc, "Benchmark a LightGBM baseline classifier against EconML XLearner and CausalForestDML uplift models and examine heterogeneity feature importance.")
    add_num(doc, "Build a FastAPI scoring microservice (POST /score, GET /health) with Pydantic validation and slowapi rate limiting.")
    add_num(doc, "Implement Windmill-compatible Python workflow scripts with exponential backoff retries, Dead-Letter Queue logging/replay, and SMTP email alerts.")
    add_num(doc, "Deploy a public multi-user Streamlit workbench connected to Supabase PostgreSQL with salted PBKDF2 authentication, saved scenarios, and CSV auto-cleaning.")
    add_num(doc, "Validate datasets, API health, scoring contracts, and malformed-payload rejection (HTTP 422) via automated pytest tests.")

    add_h2(doc, "3.2 Expected Outcomes and Deliverables")
    add_bullet(doc, "Processed datasets in data/processed/ (hillstrom_clean.csv, synthetic_crm.csv, and scored_crm_test.csv) plus a 100-row sample CSV template (sample_crm_batch.csv).")
    add_bullet(doc, "Serialized CausalForestDML artifact (models/causal_forest_crm.joblib) and feature importance chart (reports/cate_feature_importance.png).")
    add_bullet(doc, "FastAPI scoring service (src/api/main.py) and automated pytest test suite (tests/test_pipeline_and_api.py).")
    add_bullet(doc, "Windmill Python scripts (src/automation/windmill_retention_flow.py and automation/windmill_auth_mailer.py), Docker Compose setup (docker-compose.windmill.yml), and Dead-Letter Queue router (src/automation/event_router.py).")
    add_bullet(doc, "Multi-user Streamlit application (app/dashboard.py) with PostgreSQL/SQLite persistence (app/db_store.py) deployed on Streamlit Community Cloud.")
    add_bullet(doc, "Structured final project documentation following the SURE Trust report format.")

    add_h3(doc, "Final Outcome")
    add_p(doc, "The final outcome is a live, publicly accessible Causal Retention Workbench (https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app) backed by GitHub (https://github.com/Sameer0166/autonomous-counterfactual-retention-engine) and Supabase PostgreSQL. Users can register, receive onboarding and security emails, inspect causal ROI curves against naive churn targeting, score individual customer events, upload raw customer CSVs for automated cleaning and uplift scoring, and export saved scenarios and event histories.")

    doc.add_page_break()

    # CHAPTER 4: METHODOLOGY AND RESULTS
    add_h1(doc, "4. Methodology and Results")
    add_h2(doc, "4.1 Methodology")
    add_p(doc, "The project followed a structured six-stage workflow moving from data inspection and IPTW balance checking to causal uplift estimation, REST API development, Windmill/DLQ workflow automation, automated testing, and cloud web deployment.")

    add_h3(doc, "4.1.1 Data Understanding")
    add_p(doc, "Initial data inspection covered the 64,000-record Hillstrom MineThatData email dataset and the synthetic SaaS/CRM customer schema. The Hillstrom dataset contains customer history, email campaign assignment (Men's e-mail, Women's e-mail, or No E-Mail control), and two-week outcomes (visit, conversion, and spend). The synthetic SaaS/CRM schema defines six covariates—tenure_months, monthly_spend, usage_drop_pct, support_tickets, days_since_login, and is_annual_plan—alongside propensity scores, baseline retention probabilities, observed retention outcomes, and ground-truth CATE.")

    add_h3(doc, "4.1.2 Data Cleaning and Preparation")
    add_p(doc, "In src/data/prepare_data.py, Hillstrom column headers were lowercased, the 'Surburban' typo in zip_code was standardized to 'Suburban', a binary treatment flag was created (1 for email treatment, 0 for control), and categorical attributes were one-hot encoded (drop_first=True), yielding hillstrom_clean.csv (64,000 rows, 19 columns). The same module generates synthetic_crm.csv (10,000 rows, 12 columns) with propensity scores bounded to [0.15, 0.85] and cohort-specific treatment effects. For live CSV uploads in app/dashboard.py, prepare_dataset_safely resolves column aliases, removes currency and percentage symbols ($, EUR, GBP, INR, commas, %), parses text billing plan indicators, imputes missing numeric values with medians, removes duplicates, and clips values to valid ranges.")

    add_h3(doc, "4.1.3 Exploratory Data Analysis and Covariate Balance")
    add_p(doc, "Exploratory analysis of the Hillstrom dataset confirmed a 2:1 treated-to-control split (66.7% treated vs. 33.3% control) and two-week visit rates of 0.1062 in control versus 0.1670 in treated records (+6.08 percentage points). On the observational synthetic CRM dataset, treatment assignment was intentionally correlated with usage_drop_pct and is_annual_plan. In src/models/diagnostics.py, Logistic Regression propensity scores (clipped to [0.05, 0.95]) were used to compute IPTW weights and check Standardized Mean Differences across all six covariates before and after weighting.")

    add_h3(doc, "4.1.4 Causal Uplift Modeling and Statistical Evaluation")
    add_p(doc, "The 10,000-row synthetic CRM dataset was split 70/30 into training (7,000 rows) and test (3,000 rows) sets with stratification (random_state=42). In src/models/train_uplift.py, a LightGBM classifier served as a predictive retention baseline (Test ROC-AUC = 0.7360), while EconML XLearner and EconML CausalForestDML (200 causal trees, min_samples_leaf=20, LightGBM nuisance estimators) modeled individual treatment effects. A compatibility patch (_patched_check_array) mapped force_all_finite to ensure_all_finite for scikit-learn 1.8.0 on Python 3.13.9. Estimators were benchmarked against ground-truth true_cate using MAE, RMSE, and Pearson correlation.")

    add_h3(doc, "4.1.5 Scoring API and Windmill Workflow Automation")
    add_p(doc, "Real-time scoring is served via FastAPI in src/api/main.py using models/causal_forest_crm.joblib. Pydantic models validate feature bounds, slowapi enforces a 60 requests/minute limit, and POST /score returns predicted_cate, expected_retained_value, expected_net_value, cohort, and recommended_action. Workflow automation in src/automation/windmill_retention_flow.py and src/automation/event_router.py applies exponential backoff retries (0.5s, 1.0s, 2.0s) for transient errors (HTTP 429, HTTP 5xx, network errors), logs valid decisions to decision_logs.csv, and writes HTTP 422 errors or exhausted retries to data/processed/dlq_events.jsonl with replay support. Account welcome emails, 3-strike login security alerts, and 15-minute 6-digit password reset emails are dispatched through automation/windmill_auth_mailer.py and app/db_store.py.")

    add_h3(doc, "4.1.6 Interactive Workbench and Database Persistence")
    add_p(doc, "The Streamlit application in app/dashboard.py provides single-screen Sign In, Sign Up, and Forgot Password flows, interactive budget/offer/LTV controls, Plotly ROI and cohort visuals, live single-customer event scoring, custom CSV cleaning/scoring, and a cursor-reactive space background. Database persistence in app/db_store.py connects to Supabase PostgreSQL via DATABASE_URL (using psycopg2-binary) when set and falls back automatically to SQLite (data/app_users.db) locally.")

    add_h2(doc, "4.2 Tools and Technologies Used")
    add_table_block(
        doc,
        ["Technology", "Purpose in Project"],
        [
            ["Python (3.13.9 local / 3.11+ cloud)", "Core language across data prep, causal ML, API, workflows, and UI"],
            ["Pandas & NumPy", "Data loading, schema normalization, cleaning, and ROI calculations"],
            ["Scikit-learn", "Stratified train/test splitting, logistic propensity scoring, and evaluation metrics"],
            ["LightGBM", "Baseline retention classifier and DML nuisance estimators"],
            ["EconML", "CausalForestDML and XLearner estimators for individual treatment effects"],
            ["scikit-uplift", "Hillstrom dataset access and Qini / Uplift@k evaluation helpers"],
            ["Matplotlib & Plotly", "Feature importance chart and interactive dashboard visualizations"],
            ["FastAPI, Uvicorn, Pydantic & slowapi", "REST scoring service, input validation boundaries, and rate limiting"],
            ["Windmill & Docker Compose", "Python workflow orchestration and containerized automation setup"],
            ["Streamlit & Streamlit Community Cloud", "Interactive multi-user web workbench and public cloud deployment"],
            ["PostgreSQL (Supabase) & SQLite", "Cloud relational storage (users, user_events, user_scenarios) and local fallback"],
            ["pytest & httpx2", "Automated tests for datasets, API health, scoring, and HTTP 422 responses"],
            ["VS Code & Git / GitHub", "Development environment, version control, and repository hosting"],
        ],
        col_widths=[2.4, 4.1],
    )

    add_h2(doc, "4.3 Data Collection and Preparation")
    add_table_block(
        doc,
        ["Dataset / Log File", "Size & Format", "Role"],
        [
            ["data/raw/hillstrom_raw.csv", "64,000 rows (CSV)", "Raw Hillstrom randomized email benchmark (ignored in Git)"],
            ["data/processed/hillstrom_clean.csv", "64,000 rows, 19 cols", "Cleaned, one-hot encoded Hillstrom dataset with binary treatment flag"],
            ["data/processed/synthetic_crm.csv", "10,000 rows, 12 cols", "Synthetic SaaS/CRM cohort with propensity_score and true_cate"],
            ["data/processed/scored_crm_test.csv", "3,000 rows, 12 cols", "Held-out 30% test split scored by baseline, XLearner, and CausalForestDML"],
            ["data/processed/decision_logs.csv", "CSV log", "Append-only log of routed retention decisions"],
            ["data/processed/dlq_events.jsonl", "JSONL log", "Dead-Letter Queue storing failed or HTTP 422 events for replay"],
        ],
        col_widths=[2.3, 1.5, 2.7],
    )

    add_table_block(
        doc,
        ["Synthetic CRM Cohort (10,000 Rows)", "Count", "Share", "Data-Generating Definition"],
        [
            ["Persuadable", "6,330", "63.30%", "true_cate >= 0.10 (mid-tenure and 20% to 65% usage drop)"],
            ["Lost Cause", "1,423", "14.23%", "prob_y0 < 0.65 and true_cate < 0.10"],
            ["Sleeping Dog", "1,139", "11.39%", "true_cate < -0.05 (support tickets >= 3 and annual plan)"],
            ["Sure Thing", "1,108", "11.08%", "prob_y0 >= 0.65 and true_cate < 0.10"],
        ],
        col_widths=[1.8, 0.9, 1.0, 2.8],
    )

    add_h2(doc, "4.4 Project Architecture")
    add_table_block(
        doc,
        ["Layer", "Key Modules", "Responsibilities"],
        [
            ["Data & Causal ML", "src/data/prepare_data.py, src/models/train_uplift.py, src/models/diagnostics.py", "Dataset preparation, IPTW SMD diagnostics, model training, feature importance"],
            ["Scoring API", "src/api/main.py", "FastAPI /health and /score endpoints, Pydantic checks, slowapi rate limiting"],
            ["Automation & Storage", "src/automation/windmill_retention_flow.py, src/automation/event_router.py, automation/windmill_auth_mailer.py, app/db_store.py", "Retry backoff, DLQ capture/replay, SMTP alerts, PostgreSQL/SQLite persistence"],
            ["Web Workbench", "app/dashboard.py", "Authentication, budget ROI simulator, CSV auto-cleaner, live event scorer"],
        ],
        col_widths=[1.6, 2.4, 2.5],
    )
    add_p(doc, "Raw and synthetic data flow into cleaned CSV files and a trained CausalForestDML artifact. FastAPI and Windmill workflows score incoming customer events with retry and Dead-Letter Queue safeguards, while Streamlit and Supabase PostgreSQL power interactive analysis, scenario saving, and user event histories.")

    add_h2(doc, "4.5 Results")
    add_table_block(
        doc,
        ["Model / Benchmark", "Target", "Result"],
        [
            ["LightGBM Baseline Classifier (CRM Test, 3,000 rows)", "Retention (Y)", "Test ROC-AUC = 0.7360"],
            ["EconML XLearner (CRM Test, 3,000 rows)", "true_cate", "MAE = 0.1404 | RMSE = 0.1800 | Corr = 0.6995"],
            ["EconML CausalForestDML (CRM Test, 3,000 rows)", "true_cate", "MAE = 0.0698 | RMSE = 0.0842 | Corr = 0.8806"],
            ["Hillstrom RCT (64,000 rows)", "visit", "Control 0.1062 vs. Treated 0.1670 (+6.08 pp lift)"],
            ["EconML XLearner on Hillstrom (19,200 test rows)", "visit", "Qini AUC = -0.1367 | Uplift@30% = -0.0532"],
        ],
        col_widths=[2.5, 1.5, 2.5],
    )

    add_table_block(
        doc,
        ["Covariate", "Raw SMD", "IPTW SMD", "Balanced (< 0.10)"],
        [
            ["usage_drop_pct", "0.2439", "0.0016", "True"],
            ["is_annual_plan", "0.1275", "0.0001", "True"],
            ["tenure_months", "0.0660", "0.0002", "True"],
            ["monthly_spend", "0.0212", "0.0002", "True"],
            ["support_tickets", "0.0104", "0.0004", "True"],
            ["days_since_login", "0.0006", "0.0009", "True"],
        ],
        col_widths=[2.0, 1.4, 1.4, 1.7],
    )

    add_fig_slot(
        doc,
        "reports/cate_feature_importance.png",
        "Figure 4.1: CausalForestDML Feature Importance (reports/cate_feature_importance.png)",
        "[Insert Screenshot Here: reports/cate_feature_importance.png — support_tickets (0.7599), is_annual_plan (0.1224), usage_drop_pct (0.0721), monthly_spend (0.0206), tenure_months (0.0130), days_since_login (0.0120)]",
    )

    add_table_block(
        doc,
        ["Assigned Cohort (3,000 Test Rows)", "Customers", "Mean Pred CATE", "Mean True CATE", "Mean Expected Net Value"],
        [
            ["Persuadable (Target)", "2,215", "+0.2015", "+0.2187", "+$28.68"],
            ["Lost Cause / Low Lift (Skip)", "423", "+0.0421", "+0.0273", "-$6.58"],
            ["Sure Thing (Skip)", "24", "+0.0053", "+0.0144", "-$10.14"],
            ["Sleeping Dog (Suppress)", "338", "-0.0862", "-0.1379", "-$26.29"],
        ],
        col_widths=[2.1, 0.9, 1.1, 1.1, 1.3],
    )
    add_p(doc, "Under a $10,000 budget cap, $10.00 offer cost, and 3.0x LTV multiplier, targeting 1,000 Persuadables ($10,000 spent) produced $47,287.43 in expected net ROI and $54,294 in realized causal net ROI (+$47,246 higher than naive churn-risk targeting of the same 1,000-customer budget) while suppressing 338 Sleeping Dogs. On a 100-row custom batch CSV (sample_crm_batch.csv) under the same economics, the auto-cleaner scored all 100 rows, targeted 69 Persuadables ($690 spent), suppressed 10 Sleeping Dogs, and generated $2,116 in causal net ROI (+$354 above naive churn targeting).")

    add_h2(doc, "4.6 Application Implementation")
    add_h3(doc, "4.6.1 Authentication and Security Portal")
    add_p(doc, "The entry view provides single-screen Sign In, Sign Up, and Forgot Password flows over a space background with a custom crown emblem. Passwords use salted PBKDF2-HMAC-SHA256 (100,000 iterations) with hmac.compare_digest verification, registration sends a welcome email, three failed login attempts trigger a security email alert, and password resets issue a 15-minute 6-digit code via secrets.randbelow.")
    add_fig_slot(doc, "reports/fig_4_2_login_portal.png", "Figure 4.2: Causal Retention Workbench Authentication Portal (reports/fig_4_2_login_portal.png)", "[Insert Screenshot Here: reports/fig_4_2_login_portal.png]")

    add_h3(doc, "4.6.2 Analytics and Campaign ROI Studio")
    add_p(doc, "Authenticated users adjust budget cap, offer cost, and LTV multiplier sliders in the sidebar and filter cohorts in the Analytics & ROI tab. Four Plotly charts display cumulative net ROI (Causal Uplift vs. Naive Churn), mean expected net value by cohort, CATE versus 30-day usage drop, and CausalForestDML feature importances.")
    add_fig_slot(doc, "reports/fig_4_3_analytics_studio.png", "Figure 4.3: Dynamic Analytics and Campaign ROI Studio (reports/fig_4_3_analytics_studio.png)", "[Insert Screenshot Here: reports/fig_4_3_analytics_studio.png]")

    add_h3(doc, "4.6.3 Live Single-Customer Event Scorer")
    add_p(doc, "The Live Event Scorer tab supports archetype presets (Persuadable, Sleeping Dog, Sure Thing) or custom covariate inputs, calls POST /score (with local CausalForestDML fallback if unreachable), displays policy badges, and logs scored events to the user's PostgreSQL/SQLite history.")
    add_fig_slot(doc, "reports/fig_4_4_live_scorer.png", "Figure 4.4: Live Single-Customer Event Scorer (reports/fig_4_4_live_scorer.png)", "[Insert Screenshot Here: reports/fig_4_4_live_scorer.png]")

    add_h3(doc, "4.6.4 Saved Scenarios, Event Vault, and Custom CSV Auto-Cleaner")
    add_p(doc, "Operators save simulation scenarios, review and export event histories as CSV, delete accounts permanently when needed, and upload raw customer CSV files for automated cleaning and uplift scoring.")
    add_fig_slot(doc, "reports/fig_4_5_vault_and_csv.png", "Figure 4.5: Saved Scenarios, Event Vault, and Custom CSV Auto-Cleaner (reports/fig_4_5_vault_and_csv.png)", "[Insert Screenshot Here: reports/fig_4_5_vault_and_csv.png]")

    add_h2(doc, "4.7 Event Automation and Fault Tolerance")
    add_p(doc, "Direct testing verified FastAPI scoring on CUST_00042 (predicted_cate = 0.2642, expected_net_value = 85.1, TRIGGER_RETENTION_OFFER) and event routing via src/automation/event_router.py on a three-event batch: CUST_EVT_01 (Persuadable, predicted_cate = 0.2686, expected_net_value = 102.8) and CUST_EVT_02 (Sleeping Dog, predicted_cate = -0.0854, expected_net_value = -34.33, SUPPRESS_OUTREACH) were written to decision_logs.csv, while invalid CUST_BAD_03 (tenure_months = -5) was isolated in data/processed/dlq_events.jsonl with HTTP 422. Windmill execution is provided in src/automation/windmill_retention_flow.py and docker-compose.windmill.yml.")
    add_fig_slot(doc, "reports/fig_4_6_api_and_dlq.png", "Figure 4.6: FastAPI Scoring Output and Dead-Letter Queue Execution (reports/fig_4_6_api_and_dlq.png)", "[Insert Screenshot Here: reports/fig_4_6_api_and_dlq.png — FastAPI /score response & dlq_events.jsonl output]")

    add_h2(doc, "4.8 Application and Test Results")
    add_p(doc, "Running python -m pytest -v on tests/test_pipeline_and_api.py passed 4/4 tests in 3.22 seconds: test_processed_datasets_exist, test_api_health, test_api_score_valid_payload, and test_api_score_invalid_payload_returns_422.")

    add_h2(doc, "4.9 Project GitHub Repository and Live Deployment")
    add_bullet(doc, "https://github.com/Sameer0166/autonomous-counterfactual-retention-engine", bold_prefix="GitHub Repository: ")
    add_bullet(doc, "https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app", bold_prefix="Live Web Application: ")

    doc.add_page_break()

    # CHAPTER 5: SOCIAL/INDUSTRY RELEVANCE
    add_h1(doc, "5. Social/Industry Relevance of the Project")
    add_h2(doc, "5.1 Industry Relevance")
    add_p(doc, "Subscription, telecom, finance, and recurring-commerce organizations lose retention budget when outreach is triggered by churn risk alone without measuring treatment lift. Pairing CausalForestDML uplift estimation with net-margin optimization, outreach suppression, and DLQ-backed workflow routing reflects practical decision-science engineering for resource-constrained retention teams.")

    add_h2(doc, "5.2 Practical Applications")
    add_bullet(doc, "Target mid-tenure accounts showing usage declines while avoiding discounts on organic renewals.", bold_prefix="SaaS & Subscriptions: ")
    add_bullet(doc, "Reduce wasted incentive spend and avoid sending unwanted outreach to support-burdened customers with negative uplift.", bold_prefix="Telecom & FinTech: ")
    add_bullet(doc, "Prioritize outreach recipients by net incremental gain and capture malformed or failed webhook payloads in a Dead-Letter Queue for inspection and replay.", bold_prefix="Growth & Workflow Automation: ")

    add_h2(doc, "5.3 Social Relevance")
    add_p(doc, "Built with open-source libraries and free-tier cloud services (EconML, FastAPI, Windmill, Streamlit Community Cloud, and Supabase), the project provides an accessible reference implementation for students, startups, and small teams that lack budgets for proprietary analytics suites.")

    add_h2(doc, "5.4 Industry Skills Demonstrated")
    add_p(doc, "Developing the system demonstrated hands-on work in causal inference (CausalForestDML, XLearner, IPTW, SMD diagnostics), data cleaning and LightGBM modeling, FastAPI microservice design with Pydantic validation and slowapi rate limiting, Windmill Python automation with retry/DLQ handling, Supabase PostgreSQL and SQLite data management, salted PBKDF2 authentication with SMTP alerts, Plotly visualization, and pytest testing.")

    add_h2(doc, "5.5 Overall Relevance")
    add_p(doc, "Combining counterfactual uplift estimation with fault-tolerant backend workflows and an interactive web workbench shows how statistical modeling and software engineering support more disciplined budget allocation.")

    doc.add_page_break()

    # CHAPTER 6: LEARNING AND REFLECTION
    add_h1(doc, "6. Learning and Reflection")
    add_h2(doc, "6.1 Technical Learning")
    add_p(doc, "The project reinforced the difference between predicting baseline retention probability (LightGBM ROC-AUC 0.7360) and estimating individual treatment effects (CausalForestDML correlation 0.8806). It also underscored checking covariate balance via IPTW and SMD (< 0.10) before causal estimation, handling library updates (such as patching force_all_finite to ensure_all_finite for scikit-learn 1.8.0 on Python 3.13.9), building Pydantic-validated APIs with retry/DLQ handling, and configuring Supabase Session Pooler PostgreSQL alongside salted PBKDF2 hashing and SMTP email alerts.")

    add_h2(doc, "6.2 Project Experience and Reflection")
    add_p(doc, "Moving from initial scripts to a deployed multi-user application highlighted the importance of handling real-world edge cases—such as uncleaned CSV uploads, free-tier cloud sleep/pause behavior, and unreachable external API endpoints. Reporting the negative Hillstrom XLearner Qini score (-0.1367) alongside positive synthetic CRM results also reinforced transparent evaluation across datasets.")

    add_h2(doc, "6.3 Overall Learning Outcome")
    add_p(doc, "The project brought data preparation, causal econometrics, API engineering, workflow resilience, database persistence, and interactive UI design together into a single cohesive system.")

    doc.add_page_break()

    # CHAPTER 7: CONCLUSION AND FUTURE SCOPE
    add_h1(doc, "7. Conclusion and Future Scope")
    add_h2(doc, "7.1 Conclusion")
    add_p(doc, "The Autonomous Counterfactual Customer Retention Engine provides a complete workflow for causal uplift estimation, net-ROI policy routing, and automated event handling. Evaluated across the 64,000-row Hillstrom dataset and a 10,000-row synthetic CRM dataset, CausalForestDML (r = 0.8806) with net-ROI policy routing achieved $54,294 in realized net ROI (+$47,246 above naive churn targeting) while suppressing 338 Sleeping Dogs, and is deployed with FastAPI, Windmill/DLQ automation, pytest checks (4/4 passing), and Supabase PostgreSQL.")

    add_h2(doc, "7.2 Future Scope")
    add_num(doc, "Extend binary treatment estimation to multiple offer types or discount tiers to optimize both the recipient and the offer.", bold_prefix="Multi-Arm Treatment Policy: ")
    add_num(doc, "Evaluate calibration on Hillstrom and benchmark estimator performance on larger uplift datasets such as Criteo Uplift.", bold_prefix="Calibration and Scale: ")
    add_num(doc, "Add sensitivity analysis (such as Rosenbaum bounds or E-values) to test robustness against unobserved confounders.", bold_prefix="Confounding Sensitivity: ")
    add_num(doc, "Schedule automated drift monitoring (PSI/KS) on incoming customer events to track covariate shift and guide retraining.", bold_prefix="Drift Monitoring: ")
    add_num(doc, "Host FastAPI on a dedicated cloud service and add PostgreSQL Row-Level Security (RLS) policies and email verification links.", bold_prefix="Cloud Hardening: ")

    add_h2(doc, "7.3 Final Statement")
    add_p(doc, "This project establishes a structured, reproducible foundation for applying counterfactual uplift modeling and fault-tolerant workflow automation to customer retention decisions.")

    doc.add_page_break()

    # APPENDIX A: TECHNICAL APPENDICES
    add_h1(doc, "Appendix A: Technical Reference and Verification Artifacts")
    add_h2(doc, "A.1 FastAPI Scoring Endpoint Contract (POST /score)")
    add_code_block(
        doc,
        "Request JSON:\n"
        "{\n"
        '  "customer_id": "CUST_00042",\n'
        '  "tenure_months": 14,\n'
        '  "monthly_spend": 120.0,\n'
        '  "usage_drop_pct": 38.5,\n'
        '  "support_tickets": 1,\n'
        '  "days_since_login": 12,\n'
        '  "is_annual_plan": 0,\n'
        '  "budget_cap": 10000.0,\n'
        '  "offer_cost": 10.0,\n'
        '  "ltv_multiplier": 3.0\n'
        "}\n\n"
        "Response JSON:\n"
        "{\n"
        '  "customer_id": "CUST_00042",\n'
        '  "predicted_cate": 0.2642,\n'
        '  "expected_retained_value": 95.1,\n'
        '  "expected_net_value": 85.1,\n'
        '  "cohort": "Persuadable",\n'
        '  "recommended_action": "TRIGGER_RETENTION_OFFER"\n'
        "}"
    )

    add_h2(doc, "A.2 Dead-Letter Queue and Event Routing Log Samples")
    add_code_block(
        doc,
        "Processed Events (data/processed/decision_logs.csv):\n"
        "CUST_EVT_01 | cohort=Persuadable  | predicted_cate=0.2686  | expected_net_value=102.80 | status=PROCESSED\n"
        "CUST_EVT_02 | cohort=Sleeping Dog | predicted_cate=-0.0854 | expected_net_value=-34.33 | action=SUPPRESS_OUTREACH | status=PROCESSED\n\n"
        "Dead-Letter Queue Entry (data/processed/dlq_events.jsonl):\n"
        '{"event_id": "CUST_BAD_03", "reason": "HTTP_422_VALIDATION_ERROR", "detail": "tenure_months must be >= 0", "status": "DLQ"}'
    )

    add_h2(doc, "A.3 Relational Database Tables (app/db_store.py)")
    add_table_block(
        doc,
        ["Table Name", "Key Columns", "Operational Role"],
        [
            ["users", "id, username, display_name, email, password_hash, failed_attempts, reset_code, reset_expires_at, created_at", "Stores user profiles, PBKDF2 password hashes, login lockouts, and reset tokens"],
            ["user_events", "id, user_id, customer_id, features_json, predicted_cate, expected_net_value, cohort, recommended_action, created_at", "Records individual customer scoring events per authenticated user"],
            ["user_scenarios", "id, user_id, scenario_name, budget_cap, offer_cost, multiplier, expected_roi, created_at", "Saves campaign economic simulation runs for comparison and CSV export"],
        ],
        col_widths=[1.4, 2.7, 2.4],
    )

    add_h2(doc, "A.4 Local Verification and Test Commands")
    add_code_block(
        doc,
        "python -m pytest -v\n"
        "# Result: 4 passed in 3.22s (test_processed_datasets_exist, test_api_health,\n"
        "# test_api_score_valid_payload, test_api_score_invalid_payload_returns_422)\n\n"
        "uvicorn src.api.main:app --reload\n"
        "streamlit run app/dashboard.py"
    )

    doc.save(filename)
    print("Saved:", filename)

if __name__ == "__main__":
    build_comprehensive_doc()
