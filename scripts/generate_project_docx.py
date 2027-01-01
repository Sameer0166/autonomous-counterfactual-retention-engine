import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, ns
from docx.shared import Inches, Pt, RGBColor


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(ns.qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_table_borders(table, color: str = "CBD5E1", sz: str = "6") -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(ns.qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(ns.qn("w:val"), "single")
        el.set(ns.qn("w:sz"), sz)
        el.set(ns.qn("w:space"), "0")
        el.set(ns.qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def clear_table_borders(table, bottom_accent: bool = False) -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(ns.qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        if bottom_accent and edge == "bottom":
            el.set(ns.qn("w:val"), "single")
            el.set(ns.qn("w:sz"), "6")
            el.set(ns.qn("w:space"), "0")
            el.set(ns.qn("w:color"), "CBD5E1")
        else:
            el.set(ns.qn("w:val"), "none")
        borders.append(el)
    tblPr.append(borders)

    for cell in table._tbl.iter_tcs():
        tcPr = cell.get_or_add_tcPr()
        tc_b = tcPr.find(ns.qn("w:tcBorders"))
        if tc_b is not None:
            tcPr.remove(tc_b)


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


def configure_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11.5)
    normal.font.color.rgb = RGBColor(15, 23, 42)

    h1 = doc.styles["Heading 1"]
    h1.font.name = "Calibri"
    h1.font.size = Pt(16)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor(15, 23, 42)

    h2 = doc.styles["Heading 2"]
    h2.font.name = "Calibri"
    h2.font.size = Pt(13.5)
    h2.font.bold = True
    h2.font.color.rgb = RGBColor(30, 58, 138)

    h3 = doc.styles["Heading 3"]
    h3.font.name = "Calibri"
    h3.font.size = Pt(12)
    h3.font.bold = True
    h3.font.color.rgb = RGBColor(51, 65, 85)


def add_h1(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=1)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=2)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True


def add_h3(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=3)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True


def add_p(
    doc: Document,
    text: str,
    bold_prefix: str = "",
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    space_after: int = 8,
) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.5
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11.5)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(15, 23, 42)


def add_bullet(doc: Document, text: str, bold_prefix: str = "") -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.5
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11.5)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(15, 23, 42)


def add_num(doc: Document, text: str, bold_prefix: str = "") -> None:
    p = doc.add_paragraph(style="List Number")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.5
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.name = "Calibri"
        rp.font.size = Pt(11.5)
        rp.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11.5)
    r.font.color.rgb = RGBColor(15, 23, 42)


def add_code_box(doc: Document, code_text: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="6")
    cell = tbl.rows[0].cells[0]
    cell.width = Inches(6.5)
    set_cell_shading(cell, "F8FAFC")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(code_text)
    r.font.name = "Consolas"
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor(15, 23, 42)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float] | None = None,
) -> None:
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
        p.paragraph_format.space_before = Pt(5)
        p.paragraph_format.space_after = Pt(5)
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
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            run = p.add_run(str(val))
            run.font.name = "Calibri"
            run.font.size = Pt(10.5)
            run.font.color.rgb = RGBColor(15, 23, 42)
            if col_widths:
                cell.width = Inches(col_widths[c_idx])

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(6)


def add_fig_slot(doc: Document, img_path: str, caption: str, fallback_text: str, width_in: float = 5.8) -> None:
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
        cp.paragraph_format.space_before = Pt(34)
        cp.paragraph_format.space_after = Pt(34)
        cr = cp.add_run(fallback_text)
        cr.italic = True
        cr.font.name = "Calibri"
        cr.font.size = Pt(10.5)
        cr.font.color.rgb = RGBColor(71, 85, 105)

    pcap = doc.add_paragraph()
    pcap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pcap.paragraph_format.space_before = Pt(4)
    pcap.paragraph_format.space_after = Pt(12)
    rcap = pcap.add_run(caption)
    rcap.bold = True
    rcap.font.name = "Calibri"
    rcap.font.size = Pt(10.5)
    rcap.font.color.rgb = RGBColor(51, 65, 85)


def setup_running_header_and_footer(sec, logo_path: str = "sure_trust_logo.png") -> None:
    sec.different_first_page_header_footer = False
    header = sec.header

    default_hp = header.paragraphs[0]
    default_hp.paragraph_format.space_before = Pt(0)
    default_hp.paragraph_format.space_after = Pt(0)

    hdr_table = header.add_table(rows=1, cols=2, width=Inches(6.5))
    hdr_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(hdr_table, bottom_accent=True)

    c_logo = hdr_table.rows[0].cells[0]
    c_text = hdr_table.rows[0].cells[1]
    c_logo.width = Inches(0.85)
    c_text.width = Inches(5.65)
    c_logo.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c_text.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p_logo = c_logo.paragraphs[0]
    p_logo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_logo.paragraph_format.space_before = Pt(0)
    p_logo.paragraph_format.space_after = Pt(2)
    if os.path.exists(logo_path):
        p_logo.add_run().add_picture(logo_path, width=Inches(0.55))

    p_txt = c_text.paragraphs[0]
    p_txt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_txt.paragraph_format.space_before = Pt(0)
    p_txt.paragraph_format.space_after = Pt(2)
    r_txt = p_txt.add_run("Innovation & Entrepreneurship Hub for Educated Rural Youth (SURE Trust - IERY)")
    r_txt.bold = True
    r_txt.font.name = "Calibri"
    r_txt.font.size = Pt(10)
    r_txt.font.color.rgb = RGBColor(51, 65, 85)

    default_hp._element.getparent().remove(default_hp._element)

    footer = sec.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fr1 = fp.add_run("Autonomous Counterfactual Customer Retention Engine | Page ")
    fr1.font.name = "Calibri"
    fr1.font.size = Pt(9.5)
    fr1.font.color.rgb = RGBColor(100, 116, 139)
    fr_pg = fp.add_run()
    fr_pg.font.name = "Calibri"
    fr_pg.font.size = Pt(9.5)
    add_page_number_to_run(fr_pg)


def build_documentation(
    output_path: str = "Autonomous_Counterfactual_Customer_Retention_Engine_Documentation.docx",
) -> None:
    doc = Document()
    configure_styles(doc)

    sec = doc.sections[0]
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(0.95)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)
    setup_running_header_and_footer(sec, logo_path="sure_trust_logo.png")

    # ---------------- COVER PAGE ----------------
    p_org = doc.add_paragraph()
    p_org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_org.paragraph_format.space_before = Pt(20)
    r_org = p_org.add_run("Innovation & Entrepreneurship Hub for Educated Rural Youth (SURE Trust - IERY)")
    r_org.bold = True
    r_org.font.name = "Calibri"
    r_org.font.size = Pt(14)
    r_org.font.color.rgb = RGBColor(30, 58, 138)

    if os.path.exists("sure_trust_logo.png"):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(22)
        p_logo.paragraph_format.space_after = Pt(22)
        p_logo.add_run().add_picture("sure_trust_logo.png", width=Inches(1.85))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(24)
    p_title.paragraph_format.space_after = Pt(32)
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

    # ---------------- DECLARATION ----------------
    p_dh = doc.add_paragraph()
    p_dh.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dh.paragraph_format.space_after = Pt(22)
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
    p_tm.paragraph_format.space_before = Pt(22)
    p_tm.paragraph_format.space_after = Pt(24)
    rtm1 = p_tm.add_run("Team Members:\n")
    rtm1.bold = True
    rtm1.font.name = "Calibri"
    rtm1.font.size = Pt(11.5)
    rtm2 = p_tm.add_run("Mr. Mohd Sameer Pasha")
    rtm2.font.name = "Calibri"
    rtm2.font.size = Pt(11.5)

    sig = doc.add_table(rows=1, cols=2)
    sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    clear_table_borders(sig, bottom_accent=False)
    sc0, sc1 = sig.rows[0].cells
    sp0 = sc0.paragraphs[0]
    r0a = sp0.add_run("Mentor's Name\n")
    r0a.bold = True
    r0a.font.name = "Calibri"
    r0a.font.size = Pt(11.5)
    r0b = sp0.add_run("Keerthana V.\nSenior Executive\nBusiness Analyst, EXL Service")
    r0b.font.name = "Calibri"
    r0b.font.size = Pt(11.5)

    sp1 = sc1.paragraphs[0]
    sp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1a = sp1.add_run("Prof. Radhakumari\n")
    r1a.bold = True
    r1a.font.name = "Calibri"
    r1a.font.size = Pt(11.5)
    r1b = sp1.add_run("Executive Director & Founder\nSURE Trust")
    r1b.font.name = "Calibri"
    r1b.font.size = Pt(11.5)

    doc.add_page_break()

    # ---------------- TABLE OF CONTENTS ----------------
    p_tch = doc.add_paragraph()
    p_tch.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tch.paragraph_format.space_after = Pt(16)
    rtch = p_tch.add_run("TABLE OF CONTENTS")
    rtch.bold = True
    rtch.font.name = "Calibri"
    rtch.font.size = Pt(16)

    add_styled_table(
        doc,
        ["Section", "Title", "Page"],
        [
            ["Front Matter", "Cover Page, Declaration & Table of Contents", "1–3"],
            ["1.", "Executive Summary", "4"],
            ["2.", "Introduction", "6"],
            ["3.", "Project Objectives", "9"],
            ["4.", "Methodology and Results", "11"],
            ["5.", "Social/Industry Relevance of the Project", "19"],
            ["6.", "Learning and Reflection", "21"],
            ["7.", "Conclusion and Future Scope", "23"],
            ["8.", "System Requirements, Environment Setup & Configuration", "25"],
            ["9.", "Data Schema, Feature Dictionary & Policy Rules", "27"],
            ["10.", "API Contract, Automation Flows & Database Schema", "29"],
            ["11.", "Testing, Verification & Runbook Operations", "31"],
            ["12.", "Security, Privacy & Ethical Considerations", "32"],
            ["13.", "Repository Structure & Appendices", "33"],
            ["14.", "References", "35"],
        ],
        col_widths=[1.2, 4.3, 1.0],
    )
    add_p(
        doc,
        "Note: After embedding your application screenshots into Chapter 4, you may also insert Word's automatic References -> Table of Contents field and press Ctrl+A followed by F9 to populate exact page numbers.",
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )

    doc.add_page_break()

    # ---------------- CHAPTER 1: EXECUTIVE SUMMARY ----------------
    add_h1(doc, "1. Executive Summary")
    add_p(doc, "Subscription software, telecommunications, fintech, and membership commerce platforms rely on customer retention to protect recurring revenue and long-term customer equity. Conventional retention pipelines train supervised classification models that estimate baseline attrition probability without quantifying whether an outreach offer will positively influence an individual subscriber. Acting strictly on predicted churn risk wastes promotional budget on loyal users who would renew organically (Sure Things), expends incentives on structural non-responders (Lost Causes), and provokes higher cancellation rates among outreach-sensitive subscribers (Sleeping Dogs).")
    add_p(doc, "The Autonomous Counterfactual Customer Retention Engine replaces passive churn-risk sorting with counterfactual treatment effect estimation and constrained economic optimization. By combining Double Machine Learning (CausalForestDML) with unit-economic net value rules, fault-tolerant workflow automation, and persistent cloud storage, the platform identifies recoverable Persuadables while actively suppressing Sleeping Dogs.")
    add_bullet(doc, "The data engineering layer (src/data/prepare_data.py) processes two complementary datasets: the 64,000-record Kevin Hillstrom MineThatData randomized email benchmark (hillstrom_clean.csv, 19 columns after one-hot encoding, exhibiting a 0.1062 control vs. 0.1670 treated two-week visit rate) and a 10,000-record privacy-safe synthetic SaaS/CRM dataset (synthetic_crm.csv, 12 columns) incorporating six behavioral/billing features, bounded propensity scores (0.15 to 0.85), baseline retention probabilities, and ground-truth Conditional Average Treatment Effects (true_cate).")
    add_bullet(doc, "Observational covariate diagnostics in src/models/diagnostics.py verified treatment-control balance through Inverse Probability of Treatment Weighting (IPTW). Raw Standardized Mean Differences on usage_drop_pct (0.2439) and is_annual_plan (0.1275) exceeded the standard 0.10 balance criterion; IPTW weighting reduced Standardized Mean Differences across all six covariates to <= 0.0016.")
    add_bullet(doc, "On the 3,000-row held-out CRM test split (70/30 stratified partition), a baseline LightGBM retention classifier reached Test ROC-AUC 0.7360, while EconML causal estimators modeled treatment lift directly: XLearner achieved MAE 0.1404, RMSE 0.1800, and Pearson r = 0.6995, whereas CausalForestDML achieved MAE 0.0698, RMSE 0.0842, and Pearson r = 0.8806 against true_cate.")
    add_bullet(doc, "Under a $10,000 campaign budget cap, $10.00 incentive cost, and 3.0x monthly spend LTV multiplier, the causal policy targeted 1,000 Persuadables, suppressed 338 Sleeping Dogs, and yielded $47,287.43 in expected net ROI ($54,294 in realized causal net ROI, +$47,246 above naive churn-risk targeting of the identical budget).")
    add_bullet(doc, "The deployed platform exposes low-latency scoring via FastAPI (src/api/main.py) verified by pytest (4/4 passing tests), executes Windmill-compatible Python workflows (src/automation/windmill_retention_flow.py, automation/windmill_auth_mailer.py) with exponential backoff retries and Dead-Letter Queue (dlq_events.jsonl) isolation, persists multi-user data in Supabase PostgreSQL (app/db_store.py) with salted PBKDF2-HMAC-SHA256 authentication and SMTP alerts, and runs publicly on Streamlit Community Cloud.")

    doc.add_page_break()

    # ---------------- CHAPTER 2: INTRODUCTION ----------------
    add_h1(doc, "2. Introduction")
    add_h2(doc, "2.1 Background and Context of the Project")
    add_p(doc, "Customer retention has become a decisive financial driver in modern subscription economies. Across SaaS tools, telecom plans, digital banking, and membership commerce, acquiring a new user frequently costs several times more than retaining an existing subscriber. Consequently, retention analytics teams invest heavily in churn prediction models trained on historical usage frequency, product engagement drops, billing plans, login recency, and support ticket volume.")
    add_p(doc, "Despite strong classification accuracy in predicting who might cancel, standard churn models suffer from a fundamental methodological limitation: they evaluate correlation rather than intervention causality. Under the Rubin causal model, every subscriber i possesses two potential outcomes under a binary retention action T in {0, 1}: Y_i(1) if the retention incentive is sent, and Y_i(0) if no incentive is sent. The causal uplift for customer i is tau_i = Y_i(1) - Y_i(0). Because historical campaign logs record only the single realized outcome corresponding to the treatment actually delivered, standard classifiers estimate conditional survival E[Y | X] rather than conditional treatment lift E[Y(1) - Y(0) | X].")
    add_p(doc, "When a subscriber population is stratified by counterfactual responsiveness, four actionable cohorts appear. Persuadables respond positively to retention outreach and stay only when offered timely incentives or support. Sure Things renew organically without promotional discounts, meaning outreach erodes net margin. Lost Causes cancel regardless of incentives, yielding negative return on incentive cost. Sleeping Dogs exhibit negative treatment lift—promotional emails or reminder calls annoy them or highlight billing dissatisfaction, increasing churn above baseline. Estimating individual uplift and pairing it with unit economics solves this inefficiency.")

    add_h2(doc, "2.2 Problem Statement")
    add_p(doc, "How can experimental and behavioral customer telemetry be cleaned, validated for covariate balance, modeled with causal uplift estimators to isolate Persuadables from Sleeping Dogs, and operationalized into an automated, fault-tolerant, and publicly accessible multi-user retention workbench that maximizes net ROI under real budget constraints?", bold_prefix="Core Problem Statement: ")
    add_p(doc, "To answer this problem cleanly without incurring commercial software or API fees, the system must bridge six engineering requirements:")
    add_bullet(doc, "Ingest and standardize both randomized experimental benchmarks (Hillstrom) and privacy-safe synthetic SaaS/CRM data with known counterfactual truth.")
    add_bullet(doc, "Verify observational positivity and covariate balance using propensity weighting (IPTW) and Standardized Mean Differences prior to trusting treatment effect estimates.")
    add_bullet(doc, "Compare standard churn-risk classification (LightGBM) against causal meta-learners (XLearner) and Double Machine Learning causal forests (CausalForestDML).")
    add_bullet(doc, "Serve validated low-latency CATE and net-ROI decisions through a rate-limited FastAPI microservice.")
    add_bullet(doc, "Automate batch event routing and security notifications through open-source Windmill Python workflows with exponential backoff retries, Dead-Letter Queue capture, and SMTP email delivery.")
    add_bullet(doc, "Provide an interactive multi-user Streamlit workbench persisted in Supabase PostgreSQL that supports authentication, password recovery, scenario bookmarking, and raw CSV auto-cleaning.")

    add_h2(doc, "2.3 Scope of the Project")
    add_p(doc, "The project covers the complete end-to-end engineering lifecycle across six coordinated subsystems:")
    add_h3(doc, "Data Ingestion and Defensive CSV Normalization")
    add_p(doc, "Offline scripts (src/data/prepare_data.py) process the 64,000-row Hillstrom dataset into hillstrom_clean.csv (19 columns) and construct the 10,000-row synthetic CRM dataset (synthetic_crm.csv, 12 columns). Inside the web workbench (app/dashboard.py), prepare_dataset_safely ingests uncleaned user CSV uploads by normalizing headers, resolving column aliases, stripping currency/percentage symbols, parsing billing plan strings, median-imputing missing values, deduplicating records, and clipping bounds.")
    add_h3(doc, "Causal Balance Diagnostics and Uplift Modeling")
    add_p(doc, "Diagnostic routines (src/models/diagnostics.py) compute unweighted and IPTW-weighted Standardized Mean Differences across all six covariates. Modeling scripts (src/models/train_uplift.py) train LightGBM, EconML XLearner, and EconML CausalForestDML, evaluate out-of-sample fidelity against true_cate, and export heterogeneity feature importances.")
    add_h3(doc, "Economic Policy Routing and Campaign Simulation")
    add_p(doc, "The policy engine converts predicted CATE into expected retained value and net monetary return after offer cost, suppresses Sleeping Dogs (CATE < -0.05), ranks Persuadables under a configurable budget cap, and plots cumulative ROI against naive churn targeting.")
    add_h3(doc, "Real-Time Scoring API")
    add_p(doc, "A FastAPI service (src/api/main.py) exposes GET /, GET /health, and POST /score over models/causal_forest_crm.joblib, protected by Pydantic boundary enforcement and slowapi rate limiting (60/minute).")
    add_h3(doc, "Open-Source Workflow Automation and Fault Tolerance")
    add_p(doc, "Python automation scripts (src/automation/windmill_retention_flow.py, src/automation/event_router.py, automation/windmill_auth_mailer.py) and docker-compose.windmill.yml support Windmill execution, exponential backoff retries, Dead-Letter Queue logging/replay (dlq_events.jsonl), and SMTP email notifications.")
    add_h3(doc, "Multi-User Cloud Workbench and Persistence")
    add_p(doc, "Hosted on Streamlit Community Cloud, app/dashboard.py integrates salted PBKDF2-HMAC-SHA256 authentication, 3-strike login security alerts, 15-minute 6-digit password reset codes, interactive Plotly charts, and Supabase PostgreSQL persistence via app/db_store.py with local SQLite fallback.")

    add_h2(doc, "2.4 Limitations of the Project")
    add_num(doc, "Because real customers cannot simultaneously receive and not receive the same campaign intervention, ground-truth individual CATE accuracy (r = 0.8806) is evaluated on the synthetic CRM generator, while external real-world validation relies on the Hillstrom randomized experiment (visit outcome).")
    add_num(doc, "CausalForestDML relies on conditional ignorability and positivity. Unmeasured confounders—such as competitor pricing shifts, offline account-manager outreach, or macro seasonality—could bias observational uplift estimates if omitted.")
    add_num(doc, "On the 19,200-row Hillstrom test split (visit target), the uncalibrated XLearner benchmark produced negative ranking scores (Qini AUC = -0.1367, Uplift@30% = -0.0532), highlighting sensitivity to 2:1 treatment-control imbalance and subgroup variance without uplift calibration.")
    add_num(doc, "The policy router currently models one binary intervention versus control with a linear LTV multiplier rather than multi-arm offer optimization across varying discount tiers.")
    add_num(doc, "Free-tier cloud hosting introduces operational constraints: Streamlit Community Cloud sleeps apps after 12 hours without traffic, and Supabase pauses free databases after 7 days of inactivity within a 500 MB quota. When no dedicated cloud FastAPI host is attached to SCORING_API_URL, the web app waits up to 3 seconds before falling back to local in-process CausalForestDML inference.")
    add_num(doc, "The authentication module provides salted PBKDF2 hashing, 3-strike security email alerts, and 15-minute reset codes, leaving IP-based rate limiting, pre-activation email verification links, and PostgreSQL Row-Level Security (RLS) for future enterprise hardening.")

    add_h2(doc, "2.5 Innovation Component of the Project")
    add_p(doc, "Conventional data science capstones frequently end at static exploratory notebooks or standard churn classifiers that predict risk without guiding economic action or fault-tolerant deployment. The innovation of this project lies in uniting econometric counterfactual estimation (CausalForestDML), net-margin budget optimization, Dead-Letter Queue workflow resilience, and multi-user Supabase PostgreSQL persistence inside a zero-subscription open-source architecture.")
    add_p(doc, "Operational safeguards—such as hard suppression of Sleeping Dogs (CATE < -0.05), deterministic rejection of invalid telemetry (HTTP 422 -> DLQ), and a defensive CSV auto-cleaner for raw spreadsheets—transform causal machine learning from an offline research exercise into an accessible decision engine.")

    doc.add_page_break()

    # ---------------- CHAPTER 3: PROJECT OBJECTIVES ----------------
    add_h1(doc, "3. Project Objectives")
    add_h2(doc, "3.1 Objectives of the Project")
    add_p(doc, "The primary goal of the Autonomous Counterfactual Customer Retention Engine is to design, validate, and deploy an end-to-end causal uplift and retention automation platform. Its specific objectives are:")
    add_num(doc, "Construct a reproducible ETL pipeline ingesting the 64,000-row Hillstrom randomized email dataset and generating a 10,000-row synthetic SaaS/CRM cohort dataset.")
    add_num(doc, "Verify treatment-control covariate balance and positivity using Logistic Regression propensity scores, IPTW weights, and Standardized Mean Differences (SMD < 0.10).")
    add_num(doc, "Benchmark a standard LightGBM retention classifier against EconML XLearner and CausalForestDML estimators and quantify treatment heterogeneity drivers.")
    add_num(doc, "Engineer a real-time FastAPI scoring microservice (/health, /score) protected by Pydantic boundary validation and slowapi rate limiting.")
    add_num(doc, "Implement Windmill-compatible Python automation scripts featuring exponential backoff retries, Dead-Letter Queue logging/replay, and SMTP email alerting.")
    add_num(doc, "Deploy a public multi-user Streamlit workbench connected to Supabase PostgreSQL supporting salted PBKDF2 authentication, scenario bookmarking, and raw CSV auto-cleaning.")
    add_num(doc, "Verify dataset integrity, API health, scoring contracts, and invalid-payload rejection via automated pytest tests.")

    add_h2(doc, "3.2 Expected Outcomes and Deliverables")
    add_bullet(doc, "Cleaned datasets (data/processed/hillstrom_clean.csv, synthetic_crm.csv, scored_crm_test.csv) and a downloadable 100-row sample CSV template.")
    add_bullet(doc, "Serialized CausalForestDML estimator (models/causal_forest_crm.joblib) and diagnostic chart (reports/cate_feature_importance.png).")
    add_bullet(doc, "Validated FastAPI scoring service (src/api/main.py) and automated pytest regression suite (tests/test_pipeline_and_api.py).")
    add_bullet(doc, "Windmill Python orchestration flows (src/automation/windmill_retention_flow.py, automation/windmill_auth_mailer.py), Docker Compose setup, and DLQ router (src/automation/event_router.py).")
    add_bullet(doc, "Publicly hosted multi-user Streamlit workbench (app/dashboard.py) backed by Supabase PostgreSQL / SQLite (app/db_store.py).")
    add_bullet(doc, "Comprehensive project documentation structured to SURE Trust institutional guidelines.")

    add_h3(doc, "Final Outcome")
    add_p(doc, "The final outcome is a live, publicly accessible Causal Retention Workbench (https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app) backed by GitHub (https://github.com/Sameer0166/autonomous-counterfactual-retention-engine) and Supabase PostgreSQL. Operators can register accounts, receive welcome and security emails, upload raw customer CSVs, simulate budget allocations, score single events in real time, and export decision logs.")

    doc.add_page_break()

    # ---------------- CHAPTER 4: METHODOLOGY AND RESULTS ----------------
    add_h1(doc, "4. Methodology and Results")
    add_h2(doc, "4.1 Methodology")
    add_p(doc, "The project followed a disciplined six-stage engineering methodology, progressing from raw experimental inspection and IPTW covariate balancing to Double Machine Learning training, REST API construction, Windmill/DLQ workflow engineering, and cloud deployment.")

    add_h3(doc, "4.1.1 Data Understanding")
    add_p(doc, "The first stage examined both the 64,000-row Kevin Hillstrom MineThatData email dataset (loaded via scikit-uplift's fetch_hillstrom) and the six-feature SaaS/CRM retention schema. The Hillstrom experiment randomly partitioned customers who purchased within the past twelve months into a Men's merchandise email arm (1/3), a Women's merchandise email arm (1/3), and a control arm (1/3), tracking two-week outcomes for website visit, conversion, and dollar spend. To reflect subscription retention dynamics safely, the synthetic SaaS/CRM dataset captures six operational covariates: tenure_months, monthly_spend, usage_drop_pct, support_tickets, days_since_login, and is_annual_plan.")

    add_h3(doc, "4.1.2 Data Cleaning and Preparation")
    add_p(doc, "Data cleaning and feature engineering were automated in src/data/prepare_data.py. On the Hillstrom dataset, headers were normalized to lowercase, the known 'Surburban' spelling discrepancy in zip_code was corrected to 'Suburban', a binary treatment indicator (1 for Men's or Women's e-mail, 0 for No E-Mail) was added, and categorical fields (history_segment, zip_code, channel, segment) were one-hot encoded (drop_first=True), yielding 64,000 rows and 19 columns (hillstrom_clean.csv). Concurrently, build_synthetic_crm_dataset generated 10,000 customer records (synthetic_crm.csv, 12 columns) with propensity scores bounded in [0.15, 0.85] and cohort-specific treatment lift.")
    add_p(doc, "To handle messy user-uploaded files at runtime inside app/dashboard.py, prepare_dataset_safely standardizes column names, maps business aliases (such as mrr or arpu to monthly_spend, and tickets to support_tickets), strips currency and percentage symbols, parses text plan flags, median-imputes missing numerics, drops duplicate rows, and clips feature bounds before scoring.")

    add_h3(doc, "4.1.3 Exploratory Data Analysis and Covariate Balance")
    add_p(doc, "Exploratory analysis on hillstrom_clean.csv confirmed a 2:1 binary treatment split (66.7% treated, 33.3% control) with two-week visit rates increasing from 0.1062 in control to 0.1670 in treated records (+6.08 percentage points). On the observational synthetic CRM cohort, treatment propensity depended on usage_drop_pct and is_annual_plan, creating measurable unweighted imbalance: usage_drop_pct exhibited SMD = 0.2439 and is_annual_plan exhibited SMD = 0.1275. In src/models/diagnostics.py, Logistic Regression propensity scores clipped to [0.05, 0.95] were converted into IPTW weights (1/ps for treated, 1/(1-ps) for control), reducing Standardized Mean Differences across all six covariates to <= 0.0016.")

    add_h3(doc, "4.1.4 Causal Uplift Modeling and Statistical Evaluation")
    add_p(doc, "The 10,000-row synthetic CRM dataset was divided via stratified 70/30 splitting (7,000 training rows / 3,000 test rows, random_state=42). Three models were evaluated in src/models/train_uplift.py: a supervised LightGBM classifier predicting baseline retention Y (150 trees, learning_rate=0.05, Test ROC-AUC = 0.7360); an EconML XLearner using LGBMClassifier outcome models and LGBMRegressor CATE models (MAE = 0.1404, RMSE = 0.1800, Corr = 0.6995); and an EconML CausalForestDML (LGBMRegressor outcome and treatment nuisance models, 200 honest causal trees, min_samples_leaf=20), which achieved MAE = 0.0698, RMSE = 0.0842, and Pearson correlation = 0.8806 against true_cate.")
    add_p(doc, "Because scikit-learn 1.8.0 replaced check_array(force_all_finite=...) with check_array(ensure_all_finite=...), a lightweight compatibility wrapper (_patched_check_array) was applied across prepare_data.py, train_uplift.py, diagnostics.py, and src/api/main.py so EconML executes cleanly on Python 3.13.9.")

    add_h3(doc, "4.1.5 Scoring API and Windmill Workflow Automation")
    add_p(doc, "The trained CausalForestDML artifact (models/causal_forest_crm.joblib) is served by src/api/main.py using FastAPI, exposing GET /, GET /health, and POST /score with Pydantic validation and slowapi rate limiting (60 requests/minute). Event routing in src/automation/windmill_retention_flow.py and src/automation/event_router.py posts events to /score, retries transient HTTP 429, 5xx, or network errors with exponential backoff (0.5s, 1.0s, 2.0s), appends processed records to data/processed/decision_logs.csv, and isolates permanent HTTP 422 errors or exhausted retries in data/processed/dlq_events.jsonl with replay support (replay_dlq). Automated welcome emails, 3-strike login security alerts, and 15-minute 6-digit password reset codes run via automation/windmill_auth_mailer.py and app/db_store.py.")

    add_h3(doc, "4.1.6 Interactive Workbench and Database Persistence")
    add_p(doc, "The Streamlit workbench (app/dashboard.py) provides single-screen Sign In, Sign Up, and Forgot Password workflows over a cursor-reactive space canvas, campaign budget sliders, cohort filters, four interactive Plotly visualizations, a live single-customer event scorer, and CSV export. Persistence in app/db_store.py connects to Supabase PostgreSQL (Session Pooler) via DATABASE_URL and automatically falls back to local SQLite (data/app_users.db) when DATABASE_URL is unset.")

    add_h2(doc, "4.2 Tools and Technologies Used")
    add_styled_table(
        doc,
        ["Technology", "Purpose in Project"],
        [
            ["Python (3.13.9 local / 3.11+ cloud)", "Primary language across data prep, causal ML, APIs, workflows, and UI"],
            ["Pandas & NumPy", "Data loading, schema alias normalization, cleaning, and ROI math"],
            ["Scikit-learn", "Stratified train/test splitting, logistic propensity scoring, and evaluation metrics"],
            ["LightGBM", "Baseline retention classifier and Double Machine Learning nuisance estimators"],
            ["EconML", "CausalForestDML and XLearner heterogeneous treatment effect estimators"],
            ["scikit-uplift", "Hillstrom benchmark ingestion (fetch_hillstrom) and Qini / Uplift@k metrics"],
            ["Matplotlib & Plotly", "Diagnostic feature importance plot and interactive dashboard charts"],
            ["FastAPI, Uvicorn, Pydantic & slowapi", "REST scoring service, boundary validation, and per-IP rate limiting"],
            ["Windmill (Open Source) & Docker Compose", "Code-first Python workflow automation and self-hosted orchestration setup"],
            ["Streamlit & Streamlit Community Cloud", "Interactive multi-user web workbench and free public cloud deployment"],
            ["PostgreSQL (Supabase) & SQLite", "Persistent cloud relational store (users, user_events, user_scenarios) & local fallback"],
            ["pytest & httpx2", "Automated regression testing for datasets, API health, and HTTP 422 validation"],
            ["VS Code & Git / GitHub", "Development environment, version control, and public repository hosting"],
        ],
        col_widths=[2.5, 4.0],
    )

    add_h2(doc, "4.3 Data Collection and Preparation")
    add_styled_table(
        doc,
        ["Dataset / Log Artifact", "Dimensions / Format", "Role in System"],
        [
            ["data/raw/hillstrom_raw.csv", "64,000 rows (CSV)", "Raw MineThatData randomized email benchmark (ignored in Git)"],
            ["data/processed/hillstrom_clean.csv", "64,000 rows, 19 cols", "Cleaned, one-hot encoded Hillstrom uplift benchmark"],
            ["data/processed/synthetic_crm.csv", "10,000 rows, 12 cols", "Privacy-safe SaaS/CRM dataset with propensity_score and true_cate"],
            ["data/processed/scored_crm_test.csv", "3,000 rows, 12 cols", "Held-out 30% test split scored by baseline, XLearner, and CausalForestDML"],
            ["data/processed/decision_logs.csv", "Append-only CSV", "Audit trail of processed event routing decisions"],
            ["data/processed/dlq_events.jsonl", "JSON Lines", "Dead-Letter Queue capturing failed or HTTP 422 events for replay"],
        ],
        col_widths=[2.3, 1.5, 2.7],
    )

    add_styled_table(
        doc,
        ["Ground-Truth Cohort (10,000 Rows)", "Customer Count", "Population Share", "Underlying Data-Generating Condition"],
        [
            ["Persuadable", "6,330", "63.30%", "true_cate >= 0.10 (mid-tenure and 20% to 65% usage drop)"],
            ["Lost Cause", "1,423", "14.23%", "prob_y0 < 0.65 and true_cate < 0.10"],
            ["Sleeping Dog", "1,139", "11.39%", "true_cate < -0.05 (support tickets >= 3 and annual plan)"],
            ["Sure Thing", "1,108", "11.08%", "prob_y0 >= 0.65 and true_cate < 0.10"],
        ],
        col_widths=[1.8, 1.1, 1.1, 2.5],
    )

    add_h2(doc, "4.4 Project Architecture")
    add_styled_table(
        doc,
        ["Layer", "Key Modules", "Inputs -> Outputs", "Architectural Responsibility"],
        [
            ["1. Data & Causal ML", "prepare_data.py, train_uplift.py, diagnostics.py", "Raw/synthetic data -> .joblib, scored_crm_test.csv, importance plot", "Data prep, IPTW balance checks, model training, driver diagnostics"],
            ["2. Scoring API", "src/api/main.py", "JSON telemetry -> JSON CATE, net value, cohort & action", "Pydantic validation, slowapi rate limit (60/min), cohort routing"],
            ["3. Automation & Persistence", "windmill_retention_flow.py, event_router.py, windmill_auth_mailer.py, db_store.py", "Events & auth -> PostgreSQL/SQLite, SMTP, logs, DLQ", "Backoff retries, DLQ capture/replay, PBKDF2 auth, relational storage"],
            ["4. Web Workbench", "app/dashboard.py", "Controls & raw CSVs -> Plotly charts, tables, CSV exports", "Single-screen auth/reset, budget simulator, CSV cleaner, live scorer"],
        ],
        col_widths=[1.3, 1.8, 1.6, 1.8],
    )

    add_h3(doc, "Architecture Explanation")
    add_p(doc, "Raw and synthetic records enter Layer 1 for cleaning, IPTW covariate balance auditing, and CausalForestDML estimation, producing models/causal_forest_crm.joblib and scored_crm_test.csv. Layer 2 serves low-latency REST scoring via FastAPI (/health, /score). Layer 3 coordinates resilient batch execution and Dead-Letter Queue capture alongside PBKDF2 authentication, SMTP transactional alerts, and Supabase PostgreSQL persistence. Layer 4 delivers an interactive Streamlit workbench allowing operators to test budget constraints, upload uncleaned customer CSVs, and score live individual customer events.")

    add_h2(doc, "4.5 Results")
    add_h3(doc, "Model Evaluation Benchmarks")
    add_styled_table(
        doc,
        ["Benchmark & Estimator", "Target", "Observed Metric Result", "Analytical Interpretation"],
        [
            ["CRM Test (3,000 rows) - LightGBM Baseline", "Retention (Y)", "Test ROC-AUC = 0.7360", "Predicts baseline retention likelihood, not treatment lift"],
            ["CRM Test (3,000 rows) - EconML XLearner", "true_cate", "MAE = 0.1404 | RMSE = 0.1800 | Corr = 0.6995", "Captures treatment signal with moderate estimation error"],
            ["CRM Test (3,000 rows) - EconML CausalForestDML", "true_cate", "MAE = 0.0698 | RMSE = 0.0842 | Corr = 0.8806", "Highest CATE fidelity; selected for production scoring"],
            ["Hillstrom RCT (64,000 rows) - Observed Lift", "visit", "Control 0.1062 vs. Treated 0.1670 (+6.08 pp)", "Confirms positive aggregate email treatment effect"],
            ["Hillstrom RCT (19,200 test) - EconML XLearner", "visit", "Qini AUC = -0.1367 | Uplift@30% = -0.0532", "Demonstrates sensitivity to 2:1 imbalance without calibration"],
        ],
        col_widths=[1.9, 1.0, 1.8, 1.8],
    )

    add_h3(doc, "Covariate Balance Diagnostics (IPTW Standardized Mean Difference)")
    add_styled_table(
        doc,
        ["Covariate", "Raw SMD (Unweighted)", "IPTW SMD (Weighted)", "Balanced (SMD < 0.10)"],
        [
            ["usage_drop_pct", "0.2439", "0.0016", "True"],
            ["is_annual_plan", "0.1275", "0.0001", "True"],
            ["tenure_months", "0.0660", "0.0002", "True"],
            ["monthly_spend", "0.0212", "0.0002", "True"],
            ["support_tickets", "0.0104", "0.0004", "True"],
            ["days_since_login", "0.0006", "0.0009", "True"],
        ],
        col_widths=[2.0, 1.5, 1.5, 1.5],
    )

    add_fig_slot(
        doc,
        "reports/cate_feature_importance.png",
        "Figure 4.1: CausalForestDML Treatment Heterogeneity Feature Importance (reports/cate_feature_importance.png)",
        "[Insert Screenshot Here: reports/cate_feature_importance.png — support_tickets (0.7599), is_annual_plan (0.1224), usage_drop_pct (0.0721), monthly_spend (0.0206), tenure_months (0.0130), days_since_login (0.0120)]",
    )

    add_h3(doc, "Economic Policy Results ($10,000 Budget, $10.00 Offer Cost, 3.0x LTV Multiplier)")
    add_styled_table(
        doc,
        ["Assigned Cohort (3,000 Test Rows)", "Customers", "Mean Pred CATE", "Mean True CATE", "Mean Expected Net Value", "Policy Action"],
        [
            ["Persuadable (Target)", "2,215", "+0.2015", "+0.2187", "+$28.68", "Target top 1,000 within $10k cap"],
            ["Lost Cause / Low Lift (Skip)", "423", "+0.0421", "+0.0273", "-$6.58", "Skip offer (negative net ROI)"],
            ["Sure Thing (Skip)", "24", "+0.0053", "+0.0144", "-$10.14", "Skip offer (organic renewal)"],
            ["Sleeping Dog (Suppress)", "338", "-0.0862", "-0.1379", "-$26.29", "Suppress outreach"],
        ],
        col_widths=[1.5, 0.8, 0.9, 0.9, 1.0, 1.4],
    )
    add_p(doc, "Targeting the top 1,000 Persuadables ($10,000.00 spent) generated $47,287.43 in expected net ROI and $54,294 in realized causal net ROI—outperforming naive churn-risk targeting of the same 1,000-customer budget by +$47,246 while suppressing 338 Sleeping Dogs. On an uploaded 100-row custom batch (sample_crm_batch.csv) under identical economics, the auto-cleaner scored all 100 rows, targeted 69 Persuadables ($690 spent), suppressed 10 Sleeping Dogs, and delivered $2,116 in causal net ROI (+$354 above naive churn targeting).")

    add_h2(doc, "4.6 Application Implementation")
    add_h3(doc, "4.6.1 Authentication, Security Alerts, and Account Recovery")
    add_p(doc, "The entry portal provides single-screen Sign In, Sign Up, and Forgot Password workflows over a full-viewport cursor-reactive spiral galaxy canvas, framed with the crown emblem and Causal Retention Workbench header. Passwords use salted PBKDF2-HMAC-SHA256 (100,000 iterations) verified via hmac.compare_digest. Registration triggers a welcome email, three consecutive failed login attempts send a security alert email, and password recovery issues a 15-minute 6-digit code.")
    add_fig_slot(doc, "reports/fig_4_2_login_portal.png", "Figure 4.2: Causal Retention Workbench Sign-In and Account Recovery Portal", "[Insert Screenshot Here: reports/fig_4_2_login_portal.png]")

    add_h3(doc, "4.6.2 Analytics and Campaign ROI Studio")
    add_p(doc, "Authenticated operators adjust Budget Cap, Offer Cost / User, and LTV Multiplier sliders in the sidebar alongside a Cohort Filter multiselect. Four interactive Plotly visualizations present cumulative net ROI curves (Causal Uplift vs. Naive Churn), mean expected net value by cohort, predicted CATE vs. 30-day usage drop scatter distributions, and CausalForestDML feature importances.")
    add_fig_slot(doc, "reports/fig_4_3_analytics_studio.png", "Figure 4.3: Dynamic Analytics and Campaign ROI Studio Dashboard", "[Insert Screenshot Here: reports/fig_4_3_analytics_studio.png]")

    add_h3(doc, "4.6.3 Live Single-Customer Event Scorer")
    add_p(doc, "The Live Event Scorer tab supports archetype presets (Persuadable, Sleeping Dog, Sure Thing) or custom covariate inputs, calls POST /score (or executes local CausalForestDML fallback), renders color-coded action pills (TRIGGER OFFER, SUPPRESS OUTREACH, SKIP NO OFFER), and records scored events to Supabase PostgreSQL.")
    add_fig_slot(doc, "reports/fig_4_4_live_scorer.png", "Figure 4.4: Live Single-Customer Event Scorer and Decision Routing Output", "[Insert Screenshot Here: reports/fig_4_4_live_scorer.png]")

    add_h3(doc, "4.6.4 Saved Scenarios, Event Vault, and Custom CSV Auto-Cleaner")
    add_p(doc, "In Saved Scenarios & Events, operators review bookmarked economic simulations (user_scenarios), export event histories (user_events) as CSV, upload raw customer CSV files for defensive cleaning and uplift scoring, and permanently delete account records via transactional SQL in Account & Data.")
    add_fig_slot(doc, "reports/fig_4_5_vault_and_csv.png", "Figure 4.5: Custom CSV Auto-Cleaner Results and Saved User Vault", "[Insert Screenshot Here: reports/fig_4_5_vault_and_csv.png]")

    add_h2(doc, "4.7 Event Automation, API Verification, and Fault Tolerance")
    add_p(doc, "Direct verification confirmed FastAPI scoring on CUST_00042 (predicted_cate = 0.2642, expected_retained_value = 95.1, expected_net_value = 85.1, Persuadable, TRIGGER_RETENTION_OFFER) and event routing via src/automation/event_router.py on a three-event batch: CUST_EVT_01 (Persuadable, predicted_cate = 0.2686, expected_net_value = 102.8, PROCESSED) and CUST_EVT_02 (Sleeping Dog, predicted_cate = -0.0854, expected_net_value = -34.33, SUPPRESS_OUTREACH, PROCESSED) wrote cleanly to decision_logs.csv, while malformed CUST_BAD_03 (tenure_months = -5) bypassed futile retries on deterministic HTTP 422 and routed to data/processed/dlq_events.jsonl (status = DLQ). Windmill orchestration is implemented in src/automation/windmill_retention_flow.py and docker-compose.windmill.yml.")
    add_fig_slot(doc, "reports/fig_4_6_api_and_dlq.png", "Figure 4.6: FastAPI Scoring Endpoint and Dead-Letter Queue Execution Log", "[Insert Screenshot Here: reports/fig_4_6_api_and_dlq.png]")

    add_h2(doc, "4.8 Application and Test Results")
    add_p(doc, "Running python -m pytest -v against tests/test_pipeline_and_api.py passed 4/4 test cases in 3.22 seconds: test_processed_datasets_exist, test_api_health, test_api_score_valid_payload, and test_api_score_invalid_payload_returns_422.")

    add_h2(doc, "4.9 Project GitHub Repository and Live Deployment")
    add_bullet(doc, "https://github.com/Sameer0166/autonomous-counterfactual-retention-engine", bold_prefix="GitHub Repository: ")
    add_bullet(doc, "https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app", bold_prefix="Live Public Workbench: ")

    doc.add_page_break()

    # ---------------- CHAPTER 5: SOCIAL/INDUSTRY RELEVANCE ----------------
    add_h1(doc, "5. Social/Industry Relevance of the Project")
    add_h2(doc, "5.1 Industry Relevance")
    add_p(doc, "Subscription software, telecommunications, banking, and digital commerce firms routinely forfeit substantial net margin when retention incentives are distributed strictly by raw churn probability. Operationalizing Double Machine Learning (CausalForestDML), net-value budget optimization, and Dead-Letter Queue event workflows aligns directly with modern enterprise decision-science practices.")

    add_h2(doc, "5.2 Practical Applications")
    add_bullet(doc, "Target recoverable mid-tenure usage declines without discounting loyal organic renewals.", bold_prefix="SaaS & Subscription Retention: ")
    add_bullet(doc, "Eliminate blanket retention vouchers while suppressing irritating outreach to support-heavy accounts.", bold_prefix="Telecommunications & FinTech: ")
    add_bullet(doc, "Rank promotional incentives by incremental net lift rather than raw purchase propensity.", bold_prefix="E-Commerce & Loyalty Programs: ")
    add_bullet(doc, "Connect REST scoring microservices to Windmill webhooks with exponential backoff and DLQ safeguards.", bold_prefix="Growth Operations: ")

    add_h2(doc, "5.3 Social Relevance")
    add_p(doc, "Independent founders, small enterprises, and emerging-market teams often lack budgets for proprietary customer-intelligence platforms or paid workflow-automation subscriptions. Built entirely on open-source Python packages and free-tier cloud infrastructure (EconML, FastAPI, Windmill, Streamlit Community Cloud, Supabase), this system lowers barriers to rigorous causal analytics and serves as an accessible educational resource.")

    add_h2(doc, "5.4 Industry Skills Demonstrated")
    add_p(doc, "Developing and deploying the platform demonstrated proficiency across causal inference and econometrics (CausalForestDML, XLearner, IPTW, Standardized Mean Differences), defensive ETL and data sanitization, gradient boosting (LightGBM), REST API engineering (FastAPI, Pydantic, slowapi), resilient workflow orchestration (Windmill, exponential backoff, Dead-Letter Queues), relational database administration (Supabase PostgreSQL, SQLite, psycopg2-binary), application security (PBKDF2-HMAC-SHA256, constant-time digest comparison, time-limited reset tokens, SMTP TLS), interactive visualization (Plotly, Streamlit), and automated testing (pytest).")

    add_h2(doc, "5.5 Overall Relevance")
    add_p(doc, "By combining counterfactual statistics with fault-tolerant backend services and a live multi-user cloud workbench, the project demonstrates how analytical rigor and software engineering cooperate to allocate scarce intervention budgets effectively.")

    doc.add_page_break()

    # ---------------- CHAPTER 6: LEARNING AND REFLECTION ----------------
    add_h1(doc, "6. Learning and Reflection")
    add_h2(doc, "6.1 Technical Learning")
    add_p(doc, "Technical learning spanned five core areas: distinguishing baseline outcome prediction (LightGBM ROC-AUC 0.7360) from counterfactual treatment effect estimation (CausalForestDML r = 0.8806); verifying IPTW covariate balance (SMD < 0.10) before causal inference; resolving cross-library transitions such as patching force_all_finite to ensure_all_finite for scikit-learn 1.8.0 under Python 3.13.9; engineering Pydantic-validated FastAPI endpoints with exponential backoff and Dead-Letter Queue replay; and configuring Supabase Session Pooler PostgreSQL alongside salted PBKDF2 hashing and SMTP TLS alerts.")

    add_h2(doc, "6.2 Project Experience and Reflection")
    add_p(doc, "Progressing from initial scripts to a publicly hosted multi-user web workbench underscored that model fitting represents only one part of reliable data engineering. Handling uncleaned external CSV uploads defensively, setting up IPv4-compatible PostgreSQL pooling for cloud hosting, and ensuring local model fallback when an external API is detached required systematic debugging. Observing and reporting the negative Qini score (-0.1367) on the uncalibrated Hillstrom XLearner benchmark also reinforced transparent empirical reporting.")

    add_h2(doc, "6.3 Overall Learning Outcome")
    add_p(doc, "This capstone unified statistical modeling, API development, workflow resilience, cloud database architecture, and interactive UI design into a single verifiable system suited for both industry Data Science roles and graduate research.")

    doc.add_page_break()

    # ---------------- CHAPTER 7: CONCLUSION AND FUTURE SCOPE ----------------
    add_h1(doc, "7. Conclusion and Future Scope")
    add_h2(doc, "7.1 Conclusion")
    add_p(doc, "The Autonomous Counterfactual Customer Retention Engine provides a complete solution for counterfactual uplift modeling and automated retention decisioning. Validated across the 64,000-row Hillstrom randomized benchmark and a 10,000-row synthetic SaaS/CRM cohort, CausalForestDML (r = 0.8806, MAE = 0.0698) backed by IPTW balance checks (SMD <= 0.0016) generated $54,294 in realized net ROI (+$47,246 above naive churn targeting) while suppressing 338 Sleeping Dogs, deployed end to end with FastAPI, Windmill/DLQ automation, pytest verification (4/4 passing), and Supabase PostgreSQL.")

    add_h2(doc, "7.2 Future Scope")
    add_num(doc, "Extend binary treatment scoring to multiple discrete treatments (tiered discounts, concierge onboarding, feature credits) to optimize both target selection and offer type.", bold_prefix="Multi-Arm Treatment Policy Optimization: ")
    add_num(doc, "Calibrate meta-learner propensity weights on Hillstrom and benchmark throughput on stratified samples of the 13.98M-row Criteo Uplift v2.1 benchmark.", bold_prefix="Hillstrom Calibration & Large-Scale Benchmarking: ")
    add_num(doc, "Integrate Rosenbaum bounds or E-value sensitivity checks to quantify policy robustness against unobserved confounders.", bold_prefix="Observational Sensitivity Analysis: ")
    add_num(doc, "Schedule Windmill drift jobs computing Population Stability Index (PSI) and Kolmogorov-Smirnov covariate shifts across live user_events.", bold_prefix="Automated Drift Monitoring & Retraining: ")
    add_num(doc, "Host FastAPI on a dedicated cloud container and enforce PostgreSQL Row-Level Security (RLS) alongside email-verification activation links.", bold_prefix="Decoupled Cloud Microservice & RLS: ")

    add_h2(doc, "7.3 Final Statement")
    add_p(doc, "By shifting customer retention from passive churn prediction to counterfactual uplift estimation and fault-tolerant workflow execution, the project establishes a transparent, reproducible, and extensible blueprint for modern decision-science applications.")

    doc.add_page_break()

    # ---------------- SECTION 8: SYSTEM REQUIREMENTS & CONFIGURATION ----------------
    add_h1(doc, "8. System Requirements, Environment Setup & Configuration")
    add_h2(doc, "8.1 Runtime Environment and Dependencies")
    add_p(doc, "The system runs on Python 3.13.9 locally and Python 3.11+ on Streamlit Community Cloud using open-source packages declared in requirements.txt: pandas, numpy, scikit-learn, lightgbm, econml, scikit-uplift, fastapi, uvicorn, pydantic, slowapi, streamlit, plotly, matplotlib, psycopg2-binary, pytest, and httpx2. Under scikit-learn 1.8.0 and Python 3.13.9, prepare_data.py, train_uplift.py, diagnostics.py, and src/api/main.py include _patched_check_array to map legacy force_all_finite arguments to ensure_all_finite.")

    add_h2(doc, "8.2 Environment Variables and Cloud Secrets")
    add_styled_table(
        doc,
        ["Variable / Setting", "Purpose", "Fallback Behavior"],
        [
            ["DATABASE_URL", "Supabase PostgreSQL Session Pooler URI", "Falls back to local SQLite at data/app_users.db"],
            ["SCORING_API_URL", "Optional external FastAPI base URL", "Executes local CausalForestDML inference on timeout"],
            ["SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM", "Outbound TLS/SSL mail credentials for welcome, 3-strike & reset emails", "Records local dispatch log without crashing auth flows"],
            ["Streamlit Cloud Secrets", "Encrypted TOML config in Community Cloud settings", "Reads OS environment variables locally"],
        ],
        col_widths=[2.0, 2.3, 2.2],
    )

    add_h2(doc, "8.3 Local and Container Startup Sequence")
    add_code_box(
        doc,
        "# 1. Prepare datasets, train causal estimators, and generate diagnostics\n"
        "python src/data/prepare_data.py\n"
        "python src/models/train_uplift.py\n"
        "python src/models/diagnostics.py\n\n"
        "# 2. Start FastAPI scoring microservice\n"
        "uvicorn src.api.main:app --reload\n\n"
        "# 3. Start Streamlit interactive workbench\n"
        "streamlit run app/dashboard.py\n\n"
        "# 4. Optional containerized Windmill orchestration\n"
        "docker compose -f docker-compose.windmill.yml up -d"
    )

    doc.add_page_break()

    # ---------------- SECTION 9: DATA SCHEMA & POLICY RULES ----------------
    add_h1(doc, "9. Data Schema, Feature Dictionary & Policy Rules")
    add_h2(doc, "9.1 Six-Covariate SaaS CRM Feature Dictionary")
    add_styled_table(
        doc,
        ["Feature Name", "Type", "Domain Meaning & Validation Bounds"],
        [
            ["tenure_months", "Integer", "Months customer has remained subscribed (1 to 240 in cleaner; >= 1 in API)"],
            ["monthly_spend", "Float", "Recurring monthly subscription spend in USD (1.0 to 100,000.0)"],
            ["usage_drop_pct", "Float", "Percentage decline in recent product usage (0.0 to 100.0)"],
            ["support_tickets", "Integer", "Count of customer support tickets filed (0 to 100)"],
            ["days_since_login", "Integer", "Days elapsed since last platform login (0 to 365)"],
            ["is_annual_plan", "Binary (0 / 1)", "1 for annual billing commitment, 0 for monthly plan"],
        ],
        col_widths=[1.8, 1.3, 3.4],
    )

    add_h2(doc, "9.2 Defensive CSV Auto-Cleaner (prepare_dataset_safely)")
    add_p(doc, "When users upload raw external spreadsheets inside app/dashboard.py, prepare_dataset_safely normalizes headers to lowercase snake case, maps common aliases (mrr/arpu -> monthly_spend, tickets -> support_tickets, inactive_days -> days_since_login, contract_type -> is_annual_plan), strips currency/percentage characters, parses text billing plans, median-imputes missing numerics, drops duplicates, clips bounds, and computes CausalForestDML predictions.")

    add_h2(doc, "9.3 Cohort Routing and Net-ROI Policy Rules")
    add_code_box(
        doc,
        "expected_retained_value = predicted_cate * monthly_spend * ltv_multiplier\n"
        "expected_net_value      = expected_retained_value - offer_cost\n\n"
        "if predicted_cate < -0.05:\n"
        '    cohort, action = "Sleeping Dog", "SUPPRESS_OUTREACH"\n'
        "elif predicted_cate >= 0.08 and expected_net_value > 0:\n"
        '    cohort, action = "Persuadable", "TRIGGER_RETENTION_OFFER"\n'
        "else:\n"
        '    cohort, action = "Sure Thing / Lost Cause", "SKIP_NO_OFFER"'
    )

    doc.add_page_break()

    # ---------------- SECTION 10: API CONTRACT, AUTOMATION & DATABASE SCHEMA ----------------
    add_h1(doc, "10. API Contract, Automation Flows & Database Schema")
    add_h2(doc, "10.1 FastAPI Endpoints and Rate Limiting")
    add_p(doc, "src/api/main.py registers GET / (service metadata), GET /health (returns status ok and model_loaded true), and POST /score. POST /score validates payloads with CustomerScoreRequest (Pydantic), enforces slowapi rate limiting at 60 requests/minute, and returns CustomerScoreResponse (customer_id, predicted_cate, expected_retained_value, expected_net_value, cohort, recommended_action), rejecting out-of-bounds payloads with HTTP 422.")

    add_h2(doc, "10.2 Windmill Event Routing, Backoff Retries, and DLQ")
    add_p(doc, "src/automation/windmill_retention_flow.py and src/automation/event_router.py process individual or batch retention events. Transient HTTP 429, HTTP 5xx, and network errors trigger exponential backoff retries (0.5s, 1.0s, 2.0s). Processed events append to data/processed/decision_logs.csv, while permanent HTTP 422 errors or exhausted retries write structured records to data/processed/dlq_events.jsonl with replay support via replay_dlq().")

    add_h2(doc, "10.3 Relational Database Schema (app/db_store.py)")
    add_styled_table(
        doc,
        ["Table Name", "Columns", "Operational Role"],
        [
            ["users", "id, username (UNIQUE), display_name, email, password_hash, failed_attempts, reset_code, reset_expires_at, created_at", "Operator accounts, salted PBKDF2 hashes, 3-strike lockout count & 15-min reset codes"],
            ["user_events", "id, username, customer_id, tenure_months, monthly_spend, usage_drop_pct, support_tickets, days_since_login, is_annual_plan, predicted_cate, expected_net_value, cohort, recommended_action, created_at", "Audit history of live single-customer scoring events per operator"],
            ["user_scenarios", "id, username, scenario_name, budget_cap, offer_cost, multiplier, expected_roi, created_at", "Saved campaign budget simulations for cross-session comparison and CSV export"],
        ],
        col_widths=[1.3, 2.8, 2.4],
    )

    doc.add_page_break()

    # ---------------- SECTION 11: TESTING, VERIFICATION & RUNBOOK ----------------
    add_h1(doc, "11. Testing, Verification & Runbook Operations")
    add_h2(doc, "11.1 Automated Regression Test Suite")
    add_p(doc, "Running python -m pytest -v executes tests/test_pipeline_and_api.py, passing 4/4 test cases in 3.22 seconds:")
    add_bullet(doc, "Verifies hillstrom_clean.csv, synthetic_crm.csv (10,000 rows), and scored_crm_test.csv exist and are non-empty.", bold_prefix="test_processed_datasets_exist: ")
    add_bullet(doc, "Verifies GET /health returns HTTP 200 with model_loaded=True.", bold_prefix="test_api_health: ")
    add_bullet(doc, "Verifies POST /score accepts valid customer telemetry and returns bounded CATE, expected net value, and valid routing action.", bold_prefix="test_api_score_valid_payload: ")
    add_bullet(doc, "Verifies POST /score rejects negative tenure_months (-1) with HTTP 422.", bold_prefix="test_api_score_invalid_payload_returns_422: ")

    add_h2(doc, "11.2 Operational Runbook")
    add_num(doc, "Execute python -m pytest -v and python -m compileall -q src app tests prior to committing pipeline or API updates.")
    add_num(doc, "Review data/processed/dlq_events.jsonl to distinguish HTTP 422 schema validation errors from transient timeouts, correct malformed payloads, and replay recoverable events via replay_dlq().")
    add_num(doc, "Before live evaluations, open the Streamlit Community Cloud URL and Supabase project to wake free-tier instances from idle sleep (12 hours on Community Cloud; 7 days on Supabase).")

    doc.add_page_break()

    # ---------------- SECTION 12: SECURITY, PRIVACY & ETHICS ----------------
    add_h1(doc, "12. Security, Privacy & Ethical Considerations")
    add_h2(doc, "12.1 Authentication, Cryptography, and Account Alerts")
    add_p(doc, "Passwords are never stored in plaintext. app/db_store.py derives keys using hashlib.pbkdf2_hmac('sha256', ...) across 100,000 iterations with random 16-byte salts (os.urandom(16)) and compares digests in constant time via hmac.compare_digest. Registration triggers a welcome notice (NEW_USER_SIGNUP), three wrong password attempts dispatch a THREE_FAILED_LOGINS email alert, and Forgot Password issues a 15-minute 6-digit code via secrets.randbelow. Operators can erase their profile, saved scenarios, and event logs in one SQL transaction via delete_user_account.")

    add_h2(doc, "12.2 Data Privacy and Causal Decision Ethics")
    add_p(doc, "Training and public demonstrations rely exclusively on the public Hillstrom benchmark and synthetic SaaS/CRM data so no confidential customer PII is exposed. Suppressing Sleeping Dogs (predicted_cate < -0.05) prevents unnecessary promotional friction. Because observational uplift remains vulnerable to unmeasured confounders and free-tier auth lacks IP throttling or PostgreSQL RLS, human domain review remains essential before live offer dispatch.")

    doc.add_page_break()

    # ---------------- SECTION 13: REPOSITORY STRUCTURE, REFERENCES & APPENDICES ----------------
    add_h1(doc, "13. Repository Structure & Appendices")
    add_h2(doc, "13.1 Annotated Repository Layout")
    add_code_box(
        doc,
        "autonomous-counterfactual-retention-engine/\n"
        "|-- app/\n"
        "| |-- dashboard.py                 # Streamlit workbench, CSV cleaner & space canvas\n"
        "| `-- db_store.py                  # Supabase PostgreSQL / SQLite & PBKDF2 auth\n"
        "|-- automation/\n"
        "| `-- windmill_auth_mailer.py      # Transactional email helper\n"
        "|-- data/processed/                  # hillstrom_clean.csv, synthetic_crm.csv, logs & DLQ\n"
        "|-- models/causal_forest_crm.joblib  # Serialized CausalForestDML estimator\n"
        "|-- reports/cate_feature_importance.png\n"
        "|-- scripts/generate_project_docx.py # Editable DOCX report generator\n"
        "|-- src/\n"
        "| |-- api/main.py                  # FastAPI /health & /score microservice\n"
        "| |-- automation/\n"
        "| | |-- event_router.py          # Retry backoff, routing & DLQ replay\n"
        "| | `-- windmill_retention_flow.py\n"
        "| |-- data/prepare_data.py         # Hillstrom & synthetic CRM preparation\n"
        "| `-- models/\n"
        "| |-- diagnostics.py           # IPTW & SMD covariate balance checks\n"
        "| `-- train_uplift.py          # LightGBM, XLearner & CausalForestDML training\n"
        "|-- tests/test_pipeline_and_api.py   # pytest integration tests\n"
        "|-- docker-compose.windmill.yml\n"
        "`-- requirements.txt"
    )

    add_h2(doc, "13.2 Appendix: Sample API Payloads, DLQ Records & SQL DDL")
    add_code_box(
        doc,
        "# POST /score Request (CUST_00042)\n"
        '{"customer_id": "CUST_00042", "tenure_months": 14, "monthly_spend": 120.0,\n'
        ' "usage_drop_pct": 38.5, "support_tickets": 1, "days_since_login": 12,\n'
        ' "is_annual_plan": 0, "offer_cost": 10.0, "retention_value_multiplier": 3.0}\n\n'
        "# POST /score Response (CUST_00042)\n"
        '{"customer_id": "CUST_00042", "predicted_cate": 0.2642,\n'
        ' "expected_retained_value": 95.1, "expected_net_value": 85.1,\n'
        ' "cohort": "Persuadable", "recommended_action": "TRIGGER_RETENTION_OFFER"}\n\n'
        "# DLQ Record (data/processed/dlq_events.jsonl)\n"
        '{"customer_id": "CUST_BAD_03", "status": "DLQ",\n'
        ' "reason": "HTTP 422: Input should be greater than or equal to 1 (tenure_months: -5)"}'
    )
    add_code_box(
        doc,
        "-- PostgreSQL DDL (app/db_store.py)\n"
        "CREATE TABLE IF NOT EXISTS users (\n"
        "    id SERIAL PRIMARY KEY, username TEXT UNIQUE NOT NULL,\n"
        "    display_name TEXT NOT NULL, email TEXT NOT NULL,\n"
        "    password_hash TEXT NOT NULL, failed_attempts INTEGER NOT NULL DEFAULT 0,\n"
        "    reset_code TEXT, reset_expires_at TEXT, created_at TEXT NOT NULL\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS user_events (\n"
        "    id SERIAL PRIMARY KEY, username TEXT NOT NULL, customer_id TEXT NOT NULL,\n"
        "    tenure_months INTEGER, monthly_spend DOUBLE PRECISION,\n"
        "    usage_drop_pct DOUBLE PRECISION, support_tickets INTEGER,\n"
        "    days_since_login INTEGER, is_annual_plan INTEGER,\n"
        "    predicted_cate DOUBLE PRECISION, expected_net_value DOUBLE PRECISION,\n"
        "    cohort TEXT, recommended_action TEXT, created_at TEXT NOT NULL\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS user_scenarios (\n"
        "    id SERIAL PRIMARY KEY, username TEXT NOT NULL, scenario_name TEXT NOT NULL,\n"
        "    budget_cap DOUBLE PRECISION, offer_cost DOUBLE PRECISION,\n"
        "    multiplier DOUBLE PRECISION, expected_roi DOUBLE PRECISION,\n"
        "    created_at TEXT NOT NULL\n"
        ");"
    )


    doc.add_page_break()

    add_h1(doc, "14. References")
    add_bullet(doc, "GitHub Repository: https://github.com/Sameer0166/autonomous-counterfactual-retention-engine")
    add_bullet(doc, "Live Public Workbench: https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app")
    add_bullet(doc, "Hillstrom, K. (2008). The MineThatData E-Mail Analytics and Data Mining Challenge Dataset: https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html")
    add_bullet(doc, "Chernozhukov, V., Chetverikov, D., Demirer, M., Duflo, E., Hansen, C., Newey, W., & Robins, J. (2018). Double/Debiased Machine Learning for Treatment and Structural Parameters: https://arxiv.org/abs/1608.00060")
    add_bullet(doc, "Athey, S., Tibshirani, J., & Wager, S. (2019). Generalized Random Forests (CausalForestDML): https://arxiv.org/abs/1610.01271")
    add_bullet(doc, "Athey, S., & Imbens, G. (2016). Recursive Partitioning for Heterogeneous Causal Effects: https://www.pnas.org/doi/10.1073/pnas.1510489113")
    add_bullet(doc, "Diemert, E., Betlei, A., Renaudin, C., & Amini, M.-R. (2018). A Large Scale Benchmark for Uplift Modeling (Criteo AI Lab): https://ailab.criteo.com/criteo-uplift-prediction-dataset/")
    add_bullet(doc, "Austin, P. C. (2009). Balance Diagnostics for Comparing Baseline Covariates in Propensity-Score Matched Samples: https://onlinelibrary.wiley.com/doi/10.1002/sim.3697")
    add_bullet(doc, "EconML Documentation: https://econml.azurewebsites.net/")
    add_bullet(doc, "scikit-uplift Documentation: https://www.uplift-modeling.com/")
    add_bullet(doc, "LightGBM Documentation: https://lightgbm.readthedocs.io/")
    add_bullet(doc, "FastAPI Documentation: https://fastapi.tiangolo.com/")
    add_bullet(doc, "Windmill Documentation: https://www.windmill.dev/docs/intro")
    add_bullet(doc, "Streamlit Documentation: https://docs.streamlit.io/")
    add_bullet(doc, "Supabase Documentation: https://supabase.com/docs")
    add_bullet(doc, "python-docx Documentation: https://python-docx.readthedocs.io/")

    doc.save(output_path)
    print(f"Generated editable DOCX documentation -> {output_path}")


if __name__ == "__main__":
    build_documentation()


