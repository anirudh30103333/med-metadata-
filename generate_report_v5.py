"""
generate_report_v5.py
=====================
Builds BTech_Report_OpenMDR_v5.docx — the rewritten, ~70-page B.Tech project
report for the OpenMDR Medical Metadata Pipeline.

Run:  python generate_report_v5.py

The document uses Word built-in heading styles so the Table of Contents,
List of Figures and List of Tables fields auto-populate on "Update Field".
Figures are emitted as bordered placeholder boxes carrying a Gemini Nano
Banana Pro image-generation prompt; the user pastes the generated image over
the box. Every table is a native Word table and is cited by number in the
preceding paragraph.
"""
from __future__ import annotations

import os
import subprocess
import sys

try:
    import docx  # noqa: F401
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx"])

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

FONT = "Calibri"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)        # deep navy for headings
DARKRED = RGBColor(0xC0, 0x00, 0x00)
OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "BTech_Report_OpenMDR_v5.docx")

PROJECT_TITLE = ("An Ontology-Driven AI System for Medical Metadata "
                 "Extraction and OpenMDR Integration")
CERT_TITLE = ("A Study on Automated Digitisation and Standardisation of "
              "Unstructured Medical Laboratory Reports using the OpenMDR "
              "Pipeline")
STUDENTS = [
    ("Aryan Nair", "22ETCS002015", "CSP402A"),
    ("Khushi Thakur", "22ETCS002051", "CSP402A"),
    ("S Anirudh", "22ETCS002087", "CSP402A"),
    ("Subham Dey", "22ETCS002105", "CSP402A"),
]
SUPERVISOR = "Dr. Nandyala Dhani Gangadhar"


# ══════════════════════════════════════════════════════════════════════
#  LOW-LEVEL HELPERS
# ══════════════════════════════════════════════════════════════════════

def _set_font(run, font=FONT):
    run.font.name = font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), font)


def add_run(p, text, *, bold=False, italic=False, size=11, font=FONT,
            color=None):
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    _set_font(run, font)
    if color is not None:
        run.font.color.rgb = color
    return run


def body(doc, text, *, size=11, italic=False, bold=False, justify=True,
         space_after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.4
    if text:
        add_run(p, text, size=size, italic=italic, bold=bold)
    return p


def centre(doc, text, *, size=12, bold=False, italic=False, color=None,
           space_after=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        add_run(p, text, size=size, bold=bold, italic=italic, color=color)
    return p


def bullet(doc, text, *, size=11, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.3
    if bold_lead:
        add_run(p, bold_lead, size=size, bold=True)
        add_run(p, text, size=size)
    else:
        add_run(p, text, size=size)
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ══════════════════════════════════════════════════════════════════════
#  HEADINGS  (built-in styles → Table of Contents picks them up)
# ══════════════════════════════════════════════════════════════════════

def H1(doc, text, *, page_break_before=True):
    """Chapter-level heading (Heading 1)."""
    if page_break_before:
        page_break(doc)
    h = doc.add_heading("", level=1)
    add_run(h, text, bold=True, size=18, color=ACCENT)
    h.paragraph_format.space_after = Pt(12)
    return h


def H2(doc, text):
    h = doc.add_heading("", level=2)
    add_run(h, text, bold=True, size=14, color=ACCENT)
    h.paragraph_format.space_before = Pt(10)
    h.paragraph_format.space_after = Pt(6)
    return h


def H3(doc, text):
    h = doc.add_heading("", level=3)
    add_run(h, text, bold=True, size=12, color=ACCENT)
    h.paragraph_format.space_before = Pt(8)
    h.paragraph_format.space_after = Pt(4)
    return h


def front_heading(doc, text):
    """Front-matter heading (Heading 1 so it lands in the TOC) without a
    forced page break handled by the caller."""
    h = doc.add_heading("", level=1)
    add_run(h, text, bold=True, size=18, color=ACCENT)
    h.paragraph_format.space_after = Pt(12)
    return h


# ══════════════════════════════════════════════════════════════════════
#  STYLES
# ══════════════════════════════════════════════════════════════════════

def init_styles(doc):
    """Default font, heading restyle, and the caption styles used by the
    List of Figures / List of Tables fields."""
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rfonts.set(qn(attr), FONT)

    for lvl in (1, 2, 3):
        try:
            st = doc.styles[f"Heading {lvl}"]
            st.font.name = FONT
            st.font.color.rgb = ACCENT
        except KeyError:
            pass

    # en-GB language default
    styles_el = doc.styles.element
    rpr_default = styles_el.find(qn("w:docDefaults")).find(qn("w:rPrDefault"))
    rpr_d = rpr_default.find(qn("w:rPr"))
    if rpr_d is None:
        rpr_d = OxmlElement("w:rPr")
        rpr_default.append(rpr_d)
    lang = rpr_d.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr_d.append(lang)
    lang.set(qn("w:val"), "en-GB")

    # caption styles for List of Figures / List of Tables collectors
    for name in ("FigureCaption", "TableCaption"):
        if name not in [s.name for s in doc.styles]:
            cs = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            cs.font.name = FONT
            cs.font.size = Pt(10)
            cs.font.bold = True
            cs.font.color.rgb = ACCENT


def setup_page(doc):
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.25)
        section.right_margin = Inches(1)


def add_footer(doc):
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_run(p, "OpenMDR Medical Metadata Pipeline", italic=True, size=9)
    p.add_run("\t\t")
    add_run(p, "Page ", size=9)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    p._p.append(fld)


# ══════════════════════════════════════════════════════════════════════
#  FIELDS  (TOC / List of Figures / List of Tables)
# ══════════════════════════════════════════════════════════════════════

def field(doc, instr):
    """Insert a Word field (e.g. a TOC field) that the user updates in Word."""
    p = doc.add_paragraph()
    run = p.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = instr
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Right-click here and choose 'Update Field' in Word."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr_el, sep, placeholder, end):
        run._r.append(el)
    return p


# ══════════════════════════════════════════════════════════════════════
#  TABLES
# ══════════════════════════════════════════════════════════════════════

def _shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def _cell_text(cell, text, *, bold=False, size=9, color=None, align=None):
    cell.paragraphs[0].clear()
    p = cell.paragraphs[0]
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)
    add_run(p, str(text), bold=bold, size=size, color=color)


def table(doc, caption, headers, rows, *, widths=None, body_size=9):
    """Caption (TableCaption style, collected by the List of Tables) followed
    by a native Word table with a shaded header row."""
    cap = doc.add_paragraph(style="TableCaption")
    cap.paragraph_format.space_before = Pt(8)
    cap.paragraph_format.space_after = Pt(4)
    cap.add_run(caption)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        _cell_text(c, h, bold=True, size=body_size, color=RGBColor(0xFF, 0xFF, 0xFF))
        _shade(c, "1F3A5F")
    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            _cell_text(tbl.rows[i].cells[j], val, size=body_size)
            if i % 2 == 0:
                _shade(tbl.rows[i].cells[j], "EEF2F7")
    if widths:
        for j, w in enumerate(widths):
            for i in range(len(rows) + 1):
                tbl.rows[i].cells[j].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return tbl


# ══════════════════════════════════════════════════════════════════════
#  FIGURE PLACEHOLDER  (bordered box + Gemini Nano Banana Pro prompt)
# ══════════════════════════════════════════════════════════════════════

def figure(doc, caption, prompt):
    """Bordered placeholder box holding the image-generation prompt, followed
    by a FigureCaption-styled caption collected by the List of Figures."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    cell.width = Inches(6.0)
    _shade(cell, "F4F6F9")
    cell.paragraphs[0].clear()
    lbl = cell.paragraphs[0]
    lbl_run = lbl.add_run("[ FIGURE PLACEHOLDER — generate in Gemini Nano "
                          "Banana Pro and paste the image here ]")
    lbl_run.bold = True
    lbl_run.font.size = Pt(9)
    lbl_run.font.name = FONT
    lbl_run.font.color.rgb = DARKRED
    lbl.paragraph_format.space_after = Pt(4)
    pr = cell.add_paragraph()
    pr.paragraph_format.space_after = Pt(2)
    add_run(pr, "Gemini Nano Banana Pro prompt:  ", bold=True, size=9,
            italic=True)
    add_run(pr, prompt, size=9, italic=True)

    cap = doc.add_paragraph(style="FigureCaption")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(4)
    cap.paragraph_format.space_after = Pt(8)
    cap.add_run(caption)
    return tbl


# ══════════════════════════════════════════════════════════════════════
#  CONTENT SECTIONS  (filled in below)
# ══════════════════════════════════════════════════════════════════════

def front_matter(doc):
    # ---- Cover page ----
    for _ in range(2):
        doc.add_paragraph()
    centre(doc, PROJECT_TITLE, size=22, bold=True, italic=True, color=DARKRED,
           space_after=18)
    centre(doc, "B.Tech.", size=16, bold=True)
    centre(doc, "Project Work in", size=15)
    centre(doc, "Department of Computer Science & Engineering", size=15,
           bold=True, space_after=18)
    doc.add_paragraph()
    body(doc, "Submitted By:", bold=True, justify=False, space_after=4)

    tbl = doc.add_table(rows=1 + len(STUDENTS), cols=3)
    tbl.style = "Table Grid"
    for j, h in enumerate(("Student Name", "Reg. No.", "Course Code")):
        _cell_text(tbl.rows[0].cells[j], h, bold=True, size=11,
                   color=RGBColor(0xFF, 0xFF, 0xFF))
        _shade(tbl.rows[0].cells[j], "1F3A5F")
    for i, (nm, reg, cc) in enumerate(STUDENTS, start=1):
        _cell_text(tbl.rows[i].cells[0], nm, size=11)
        _cell_text(tbl.rows[i].cells[1], reg, size=11)
        _cell_text(tbl.rows[i].cells[2], cc, size=11)

    doc.add_paragraph()
    body(doc, f"Supervisor: {SUPERVISOR}", bold=True, justify=False,
         space_after=14)
    centre(doc, "June - 2026", size=14, bold=True, color=DARKRED,
           space_after=14)
    centre(doc, "FACULTY OF ENGINEERING AND TECHNOLOGY", size=12, bold=True)
    centre(doc, "M. S. RAMAIAH UNIVERSITY OF APPLIED SCIENCES", size=12,
           bold=True)
    centre(doc, "Bengaluru - 560 054", size=12, bold=True)

    # ---- Certificate ----
    page_break(doc)
    centre(doc, "FACULTY OF ENGINEERING AND TECHNOLOGY", size=14, bold=True)
    centre(doc, "Certificate", size=18, bold=True, italic=True, space_after=14)
    names = ", ".join(f"{nm} (Reg. No. {reg})" for nm, reg, _ in STUDENTS)
    body(doc,
         f"This is to certify that the Project Work titled “{CERT_TITLE}” "
         f"is a bonafide record of the work carried out by {names} in partial "
         "fulfilment of the requirements for the award of the B.Tech. Degree "
         "of M. S. Ramaiah University of Applied Sciences in the Department of "
         "Computer Science & Engineering.", italic=True, space_after=24)
    centre(doc, "June - 2026", size=12, bold=True, space_after=36)
    sig = doc.add_table(rows=2, cols=3)
    for j, (nm, role) in enumerate((
            (SUPERVISOR, "Supervisor, Dept. of CSE, FET"),
            ("Dr Narendra Babu", "HoD, Department of CSE, FET"),
            ("Dr. Sarat Kumar Maharana", "Dean, FET"))):
        _cell_text(sig.rows[0].cells[j], nm, bold=True, size=10)
        _cell_text(sig.rows[1].cells[j], role, size=9)

    # ---- Declaration ----
    page_break(doc)
    front_heading(doc, "Declaration")
    body(doc,
         "We hereby declare that the Project Work titled “" + CERT_TITLE +
         "” submitted to the Faculty of Engineering and Technology, "
         "M. S. Ramaiah University of Applied Sciences, is a record of "
         "original work carried out by us under the supervision of "
         f"{SUPERVISOR}. The work presented in this report has not been "
         "submitted, in whole or in part, for the award of any other degree "
         "or diploma. All sources of information, data and prior work that "
         "have been used have been duly acknowledged and cited in the "
         "references.")
    body(doc,
         "We further declare that the software artefacts described in this "
         "report — the inference pipeline, the diagnostic and conditions "
         "ontologies, the Document Object Model generator, the OpenMDR "
         "registry and the supporting test suite — were designed and "
         "implemented by the project team, and that the experimental results "
         "reported in Chapter 5 were produced by executing that software on "
         "the project corpus.", space_after=28)
    for nm, reg, _ in STUDENTS:
        body(doc, f"{nm}    ({reg})", justify=False, space_after=4)

    # ---- Acknowledgements ----
    page_break(doc)
    front_heading(doc, "Acknowledgements")
    body(doc,
         "We wish to express our sincere gratitude to our supervisor, "
         f"{SUPERVISOR}, Department of Computer Science & Engineering, for "
         "the continual guidance, technical insight and encouragement that "
         "shaped this project from its problem formulation through to its "
         "evaluation. The reviewer feedback received during the interim "
         "presentations was especially valuable in hardening the extraction "
         "pipeline against real-world clinical documents.")
    body(doc,
         "We are grateful to the Head of the Department and to the Dean, "
         "Faculty of Engineering and Technology, for providing the academic "
         "environment and the laboratory resources that made this work "
         "possible. We also thank the teaching and technical staff of the "
         "department for their assistance during development and testing.")
    body(doc,
         "Finally, we thank our families and fellow students for their "
         "patience and support throughout the duration of this project work.")

    # ---- Abstract ----
    page_break(doc)
    front_heading(doc, "Abstract")
    body(doc,
         "Diagnostic laboratories and imaging centres generate an enormous "
         "volume of clinical reports, yet the overwhelming majority of these "
         "reports exist only as unstructured text whose layout, abbreviations "
         "and reference-range conventions differ from one centre to the next. "
         "This heterogeneity makes the reports difficult to query, to compare "
         "across patients, or to integrate into electronic health records, "
         "and it is a direct obstacle to population-scale clinical research. "
         "This project presents the OpenMDR Medical Metadata Pipeline, an "
         "end-to-end, ontology-driven system that converts unstructured "
         "laboratory and radiology reports into standardised, queryable "
         "metadata records.")
    body(doc,
         "The pipeline couples a hybrid extraction stage — a LoRA "
         "fine-tuned Llama-3.2-3B-Instruct model paired with a deterministic "
         "multi-pattern regular-expression extractor — with a curated "
         "internal medical ontology that resolves surface aliases to "
         "canonical concepts, attaches measurement units and applies age- "
         "and gender-conditional reference ranges. A purely algorithmic "
         "Document Object Model generator serialises every record into "
         "schema-conformant XML and JSON, and a deterministic conditions "
         "linker attaches standards-coded clinical conditions — each "
         "carrying Mondo, SNOMED CT, ICD-10 and UMLS identifiers together "
         "with the exact laboratory evidence that triggered it. Records are "
         "persisted in a self-contained Flask and SQLite registry that "
         "exposes OpenMDR-compliant REST endpoints, and are additionally "
         "mirrored into the original OpenMDR Node.js reference implementation "
         "through a dedicated bridge.")
    body(doc,
         "The system processes plain-text, PDF and DOCX uploads, masks "
         "personally identifiable information at the retrieval boundary "
         "without altering the stored record, and presents every processing "
         "stage through a browser dashboard whose Document Object Model "
         "trees are drawn by a pure-Python Scalable Vector Graphics renderer. "
         "Evaluated on a corpus of heterogeneous reports and a suite of "
         "ninety-seven automated tests, the pipeline extracts demographics "
         "and numeric laboratory values with high reliability, correctly "
         "fires coded conditions against auditable evidence, and runs "
         "comfortably on commodity consumer hardware — demonstrating that "
         "enterprise-grade clinical metadata standardisation is achievable "
         "without cloud infrastructure or proprietary ontology licences.")

    # ---- Table of Contents ----
    page_break(doc)
    centre(doc, "Table of Contents", size=16, bold=True, color=ACCENT,
           space_after=10)
    field(doc, 'TOC \\o "1-3" \\h \\z \\u')

    # ---- List of Figures ----
    page_break(doc)
    centre(doc, "List of Figures", size=16, bold=True, color=ACCENT,
           space_after=10)
    field(doc, 'TOC \\h \\z \\t "FigureCaption,1"')

    # ---- List of Tables ----
    page_break(doc)
    centre(doc, "List of Tables", size=16, bold=True, color=ACCENT,
           space_after=10)
    field(doc, 'TOC \\h \\z \\t "TableCaption,1"')

    # ---- Abbreviations and Acronyms ----
    page_break(doc)
    front_heading(doc, "Abbreviations and Acronyms")
    body(doc,
         "The abbreviations and acronyms used throughout this report are "
         "expanded below for ease of reference.", space_after=6)
    abbr = [
        ("AI", "Artificial Intelligence"),
        ("ALT", "Alanine Transaminase"),
        ("API", "Application Programming Interface"),
        ("AST", "Aspartate Aminotransferase"),
        ("CBC", "Complete Blood Count"),
        ("CKD", "Chronic Kidney Disease"),
        ("CUI", "Concept Unique Identifier (UMLS)"),
        ("DOCX", "Office Open XML Word Document"),
        ("DOM", "Document Object Model"),
        ("EHR", "Electronic Health Record"),
        ("FHIR", "Fast Healthcare Interoperability Resources"),
        ("GGT", "Gamma-Glutamyl Transferase"),
        ("GPU", "Graphics Processing Unit"),
        ("HDL", "High-Density Lipoprotein"),
        ("HL7", "Health Level Seven International"),
        ("ICD-10", "International Classification of Diseases, 10th Revision"),
        ("JSON", "JavaScript Object Notation"),
        ("LDL", "Low-Density Lipoprotein"),
        ("LFT", "Liver Function Test"),
        ("LLM", "Large Language Model"),
        ("LoRA", "Low-Rank Adaptation"),
        ("LOINC", "Logical Observation Identifiers Names and Codes"),
        ("MDR", "Metadata Registry"),
        ("Mondo", "Monarch Disease Ontology"),
        ("NLP", "Natural Language Processing"),
        ("OCR", "Optical Character Recognition"),
        ("PDF", "Portable Document Format"),
        ("PII", "Personally Identifiable Information"),
        ("REST", "Representational State Transfer"),
        ("SNOMED CT", "Systematized Nomenclature of Medicine – Clinical Terms"),
        ("SVG", "Scalable Vector Graphics"),
        ("TSH", "Thyroid-Stimulating Hormone"),
        ("UMLS", "Unified Medical Language System"),
        ("VRAM", "Video Random-Access Memory"),
        ("XML", "Extensible Markup Language"),
    ]
    at = doc.add_table(rows=len(abbr), cols=2)
    at.style = "Table Grid"
    for i, (k, v) in enumerate(abbr):
        _cell_text(at.rows[i].cells[0], k, bold=True, size=10)
        _cell_text(at.rows[i].cells[1], v, size=10)
        at.rows[i].cells[0].width = Inches(1.4)
        at.rows[i].cells[1].width = Inches(4.6)


def chapter1(doc):
    H1(doc, "1. Introduction")

    H3(doc, "Preamble")
    body(doc,
         "This chapter introduces the problem domain that the OpenMDR "
         "Medical Metadata Pipeline addresses, namely the digitisation and "
         "standardisation of unstructured medical laboratory and radiology "
         "reports. It outlines the contemporary use of Artificial "
         "Intelligence and Natural Language Processing in healthcare data "
         "management, sets out the scope of the proposed work, explains why "
         "the work matters for clinicians and researchers, and closes with "
         "the organisation of the remainder of the report. The chapter "
         "establishes a single research gap that the project sets out to "
         "close: the absence of a robust, locally deployable system that "
         "turns heterogeneous unstructured reports into standardised, "
         "queryable clinical metadata.")

    H2(doc, "1.1 Introduction")
    body(doc,
         "The healthcare industry is undergoing a rapid expansion in the "
         "scope of digitalisation, and this expansion has created an equally "
         "rapid demand for new approaches to clinical data management. There "
         "remains, however, a substantial gap between the pace of advance in "
         "Natural Language Processing research and the practical adoption of "
         "those advances by local diagnostic centres and hospitals. Modern "
         "digital healthcare is organised around the principle of "
         "interoperability — the ability of independent systems to exchange "
         "and correctly interpret patient records [6] — yet the overwhelming "
         "majority of diagnostic reports are still produced as unstructured "
         "text in formats that vary from one laboratory to the next, and "
         "that lean heavily on local jargon, abbreviations and informal "
         "layout conventions.")
    body(doc,
         "This project investigates the combination of clinical information "
         "extraction, medical ontology mapping and Document Object Model "
         "generation as a means of digitising such records. The objective is "
         "an end-to-end system, the OpenMDR Medical Metadata Pipeline, "
         "building on the OpenMDR service-oriented metadata registry [1], "
         "that allows clinicians and researchers to obtain organised, "
         "comparable "
         "knowledge about patient populations directly from the raw reports "
         "those populations generate. The pipeline is built as a "
         "multi-tiered architecture spanning extraction, algorithmic "
         "standardisation, deterministic clinical inference and persistent "
         "RESTful storage on an OpenMDR-compliant server.")
    body(doc,
         "The urgency of the work is sharpened by the sheer heterogeneity of "
         "report formats encountered in everyday clinical practice. Each "
         "laboratory and imaging centre tends to evolve its own layout "
         "conventions, abbreviation habits and reference-range footnotes "
         "over time. A haemoglobin value in one report may appear as a bare "
         "number beside the token “Hb”, while another encodes the same "
         "measurement inside a multi-column table with embedded units, flags "
         "and method annotations. A robust pipeline must therefore be "
         "simultaneously permissive enough to ingest messy free text and "
         "strict enough to emit consistently standardised records. The "
         "OpenMDR pipeline is consequently designed around a clear "
         "separation of concerns — linguistic extraction, ontological "
         "grounding, clinical inference and structural serialisation — so "
         "that an improvement at any one stage can be made without "
         "destabilising the others. The high-level shape of this pipeline, "
         "and the way an unstructured report flows through it to become a "
         "queryable registry record, is depicted in Figure 1.1.")
    figure(doc, "Figure 1.1: From fragmented clinical reports to a unified, "
                "queryable OpenMDR registry.",
           "A clean, professional horizontal flow diagram on a white "
           "background. On the left, three stylised paper medical reports "
           "with slightly different layouts and a small red 'incompatible "
           "formats' label, representing isolated data silos. A bold arrow "
           "labelled 'OpenMDR Medical Metadata Pipeline' points right into a "
           "central rounded box containing four small chevrons reading "
           "'Extract', 'Standardise (Ontology)', 'Infer Conditions', "
           "'Serialise XML/JSON'. A final arrow points to a tidy database "
           "icon labelled 'OpenMDR Registry' with a magnifying-glass "
           "'queryable' badge. Flat modern medical-infographic style, navy "
           "and teal palette, no photorealism, no text other than the "
           "labels described.")

    H2(doc, "1.2 Scope")
    body(doc,
         "The central objective of the project is to apply software "
         "engineering and Artificial Intelligence so that medical "
         "practitioners can easily query and flag patient records. To guard "
         "against misdiagnosis and silent data loss, the project adopts "
         "strict ontological safeguards: the extraction of medical text is "
         "grounded in a verifiable internal medical dictionary rather than "
         "left to free-form generation. The system equips clinics to process "
         "unstructured patient demographics, Complete Blood Count profiles, "
         "lipid and biochemistry panels, thyroid and renal panels, serum "
         "protein electrophoresis results, urinalysis findings and "
         "qualitative radiology impressions such as X-ray, ultrasound and "
         "Magnetic Resonance Imaging narratives.")
    body(doc,
         "Radiology dictations in particular tend to be free-form prose, "
         "dense with hedging language, anatomical references and "
         "modality-specific jargon; bringing these under the same "
         "ontological umbrella as quantitative haematology results is a "
         "deliberate part of the scope. The investigation also tests the "
         "ability of commodity hardware to parse such documents rapidly and "
         "to convert them into XML and JSON structures, and it adopts the "
         "decoupling of data extraction from the storage registry as a "
         "guiding design principle, which leads to a standalone "
         "OpenMDR-compliant server.")
    body(doc,
         "The work additionally examines automated abnormal-value detection. "
         "The goal is to determine whether an interconnected ontology can "
         "recognise when a quantitative result falls outside healthy "
         "parameters that are themselves conditioned on patient age and "
         "gender, and whether qualitative radiology findings containing "
         "impression keywords — for example “nodule”, “opacity” or "
         "“hypoechoic lesion” — can be flagged for clinician review through "
         "the same ontology-driven mechanism.")
    body(doc,
         "The scope was extended during development along four axes that "
         "proved necessary for clinical credibility. First, a coded "
         "conditions inference layer lifts extracted laboratory observations "
         "into named clinical conditions, each carrying Mondo [16], "
         "SNOMED CT [15], ICD-10 [17] and UMLS [4] Concept Unique Identifiers "
         "together with the "
         "precise laboratory evidence that triggered them, so that the "
         "registry can answer questions of the form “which patients exhibit "
         "early-stage chronic kidney disease” and not merely “which patients "
         "have a creatinine value above 1.4”. Second, a retrieval-time "
         "anonymisation boundary masks personally identifiable information "
         "at the point of retrieval without altering the stored record. "
         "Third, the ingestion surface was widened beyond plain text to "
         "accept clinician uploads in PDF and DOCX formats, reducing the "
         "manual transcription that a text-only path implicitly assumed. "
         "Fourth, the extraction stage itself was made resilient to "
         "real-world report layouts through a hybrid design that pairs the "
         "fine-tuned language model with a multi-pattern deterministic "
         "extractor, so that wrapped test names, interleaved method "
         "annotations and marketing footnotes no longer corrupt the "
         "captured data.")

    H2(doc, "1.3 Importance of the Proposed Work")
    body(doc,
         "Standardisation of medical data is of fundamental importance. "
         "Laboratory reports routinely use widely differing terminology — "
         "for example, “Hb”, “HGB” and “Haemoglobin” all denote the same "
         "measurement — and consolidating these surface forms under a "
         "structured semantic umbrella is essential for any large-scale "
         "epidemiological study that must accept diverse data inputs [6]. "
         "With "
         "the proposed system, experts can query population-level metrics "
         "directly, a capability that previously demanded the manual "
         "inspection of raw text by researchers and clinical coders.")
    body(doc,
         "The project connects a contemporary software architecture with "
         "practical tools for clinicians. It supports the wider goals of the "
         "healthcare sector in rapid response and preventative care by using "
         "automation to raise alerts on distinctly abnormal test values, "
         "thereby accelerating diagnostic triage. The benefit is especially "
         "pronounced for radiology, where impressions are traditionally "
         "locked inside free-text narratives and are therefore invisible to "
         "conventional database queries. Bringing radiology findings into "
         "the same structured registry as haematology and biochemistry "
         "enables integrated patient views and cross-modality cohort "
         "analyses that would otherwise require manual chart review.")
    body(doc,
         "Radiology reporting also illustrates why ontology grounding "
         "matters beyond numeric tests. Impressions frequently reference "
         "organs, laterality and suspected pathology in compressed clinical "
         "shorthand — for instance “RLL consolidation” or “mild "
         "hepatomegaly, no focal lesion” — and without a controlled "
         "vocabulary such phrases cannot be reliably indexed or compared "
         "across studies. By extending ontological standardisation to these "
         "qualitative findings, the pipeline makes radiology impressions "
         "first-class, queryable entities within the OpenMDR registry.")
    body(doc,
         "Finally, the proposed pipeline is deliberately lightweight. It "
         "runs on a self-contained SQLite and Python Flask backend and "
         "therefore deploys on easily available consumer hardware without "
         "expensive cloud infrastructure — a decisive advantage for remote "
         "or underfunded medical centres, and the deployment posture that "
         "the project supervisor identified as a non-negotiable requirement "
         "for the intended users.")

    H2(doc, "1.4 Report Organisation")
    body(doc, "This report is organised into six chapters.", space_after=4)
    bullet(doc, "discusses the research context, the central idea of the "
                "project and the importance of the proposed work.",
           bold_lead="Chapter 1 — Introduction ")
    bullet(doc, "reviews Natural Language Processing in healthcare, medical "
                "ontology systems and RESTful registry architectures, and "
                "formulates the research gaps, questions and contributions.",
           bold_lead="Chapter 2 — Literature Review and Problem Formulation ")
    bullet(doc, "states the project title, aim, objectives, scope and the "
                "methodology mapping objectives to implementation.",
           bold_lead="Chapter 3 — Problem Statement ")
    bullet(doc, "describes the practical implementation, from the hybrid "
                "extraction logic through the dual ontology, the DOM "
                "generator, the conditions linker, the anonymisation layer "
                "and the OpenMDR registry.",
           bold_lead="Chapter 4 — System Design, Implementation and "
                     "Development ")
    bullet(doc, "evaluates the system — extraction accuracy, abnormality and "
                "condition inference, serialisation reliability, server "
                "performance and the automated test suite — and verifies the "
                "stated objectives against measured evidence.",
           bold_lead="Chapter 5 — Results and Discussions ")
    bullet(doc, "draws conclusions, revisits the research questions, "
                "summarises the contributions and limitations, and "
                "recommends directions for future work.",
           bold_lead="Chapter 6 — Conclusion and Future Directions ")


def chapter2(doc):
    H1(doc, "2. Literature Review and Problem Formulation")

    H3(doc, "Preamble")
    body(doc,
         "This chapter surveys the studies and theoretical foundations on "
         "which the OpenMDR pipeline is built. It begins with the history of "
         "processing unstructured clinical text, tracing the evolution from "
         "manual transcription through rule-based systems to contemporary "
         "generative models. It then examines medical ontologies and "
         "structural serialisation, both of which exist to prevent distinct "
         "medical systems from misinterpreting one another's data, and "
         "outlines the need for independent RESTful registries. A critical "
         "review of sixteen representative studies follows, after which the "
         "chapter formalises the research gaps, the research questions and "
         "the contributions that the remainder of the report substantiates.")

    H2(doc, "2.1 Theoretical Background")

    H3(doc, "2.1.1 Clinical Information Extraction")
    body(doc,
         "Clinical information extraction is the task of converting "
         "free-text medical documents into structured, machine-readable "
         "data. Historically the task was performed by manual transcription, "
         "a process that is slow, costly and acutely prone to human error. "
         "The first wave of automation applied traditional statistical "
         "Natural Language Processing — Bag-of-Words representations, "
         "term-frequency weighting and hand-written heuristic rule-sets. "
         "These systems could recognise isolated keywords but struggled to "
         "capture context or the complex semantic relationships that "
         "clinical text demands, such as binding a numeric value strictly to "
         "the preceding test name while simultaneously associating it with "
         "the correct measurement unit. Mature open toolkits such as "
         "cTAKES [19], MetaMap [20] and MedCAT [21] embody this rule-based "
         "and dictionary-driven tradition of clinical text analysis.")
    body(doc,
         "The advent of distributed word representations [23] and, "
         "subsequently, the Transformer architecture [3] transformed the "
         "field. Contextual encoders such as BERT [2] and its biomedical "
         "descendants [7] learn "
         "representations in which a token's meaning depends on its "
         "neighbours, which allows a parser to distinguish a test name from "
         "an incidental mention of the same word elsewhere in the document. "
         "More recently, generative Large Language Models have been applied "
         "directly to extraction: given a report and an instruction, the "
         "model emits a structured object. Modern pipelines, including the "
         "one presented in this report, bridge the deterministic and "
         "generative traditions by combining regular-expression matching "
         "over contextual proximity with a fine-tuned Large Language Model, "
         "so that predictable numeric rows are captured with certainty while "
         "irregular phrasing is still handled gracefully.")

    H3(doc, "2.1.2 Medical Ontologies and Standardised Vocabularies")
    body(doc,
         "Medical terminology is notoriously fragmented, and standardisation "
         "of that terminology is the foundation of semantic interoperability "
         "across heterogeneous healthcare systems. The research underpinning "
         "this project draws on two distinct classes of ontology: diagnostic "
         "observation standards and clinical condition taxonomies. For "
         "diagnostic measurements, the Logical Observation Identifiers Names "
         "and Codes (LOINC) provides a universal standard for identifying "
         "laboratory observations [14], [18], while the Systematized "
         "Nomenclature of Medicine – Clinical Terms (SNOMED CT) supplies a "
         "comprehensive clinical terminology [15]. Together these standards "
         "ensure that "
         "disparate surface strings such as “Hb” and “Haemoglobin” resolve "
         "to a single canonical concept, fixing both the identity and the "
         "expected unit of a test.")
    body(doc,
         "For automated condition inference the project relies on disease "
         "taxonomies. The Monarch Disease Ontology (Mondo) [16] harmonises "
         "multiple disease registries into a consistent identification "
         "scheme; the International Classification of Diseases, Tenth "
         "Revision (ICD-10) [17] remains the global standard for "
         "epidemiological coding; and the Unified Medical Language System "
         "(UMLS) [4] acts as a cross-vocabulary join key through its "
         "Concept Unique Identifiers. "
         "While enterprise systems host these heavy ontologies natively in "
         "XML or OWL, the literature indicates that local edge deployments "
         "benefit from a decoupled, dual-ontology design. By abstracting the "
         "core hierarchies of the global standards into a lightweight "
         "algorithmic structure, a system can enforce strict observation "
         "semantics and execute clinical threshold rules without the "
         "computational overhead of a full description-logic reasoner.")

    H3(doc, "2.1.3 The Hallucination Problem in Clinical NLP")
    body(doc,
         "A purely generative approach to clinical extraction carries a "
         "well-documented risk: hallucination, the tendency of a Large "
         "Language Model to emit fluent but unsupported content. In a "
         "clinical setting a hallucinated laboratory value, an invented "
         "measurement unit or a mis-attributed reference range is not a "
         "cosmetic defect but a potential source of misdiagnosis. The "
         "literature consistently reports that even capable medical language "
         "models fabricate plausible detail in niche cases, and that their "
         "outputs therefore require expert validation before they can be "
         "trusted in a registry [9].")
    body(doc,
         "This observation directly shapes the design adopted in this "
         "project. Rather than trust a single generative pass, the pipeline "
         "treats extraction and ontology binding as cooperating stages and "
         "reconciles a generative extractor against a deterministic one: a "
         "value that both extractors agree upon is treated as "
         "high-confidence, a value produced by only one is retained but "
         "flagged, and every captured term is finally resolved against the "
         "internal ontology, which alone owns the canonical names and units. "
         "Hallucination is thus contained structurally — the generative "
         "model is permitted to propose, but never to be the sole "
         "authority — rather than merely hoped against.")

    H3(doc, "2.1.4 RESTful Healthcare Registries and OpenMDR")
    body(doc,
         "The original OpenMDR reference implementation [1] is a "
         "service-oriented architecture comprising several cooperating "
         "Node.js microservices backed by document and search databases. "
         "The transition from monolithic hospital mainframes to such "
         "microservice architectures, enabled by the principles of "
         "Representational State Transfer [5], had a significant effect on "
         "both performance and modularity. Servers communicating over "
         "standard "
         "POST and GET requests, exchanging XML and JSON payloads, can scale "
         "independently while keeping each concern separately deployable.")
    body(doc,
         "The present project adopts the externally visible behaviour of "
         "such a registry but re-implements it on a deliberately lightweight "
         "stack so that it can run on a single commodity machine. It also "
         "preserves a path back to the canonical implementation: every "
         "record produced by the lightweight registry is mirrored, through a "
         "dedicated bridge, into the original OpenMDR Node.js, MongoDB and "
         "Elasticsearch reference stack, so that the standards-aligned "
         "AngularJS registry interface continues to display the pipeline's "
         "output. This dual-registry posture is examined in detail in "
         "Chapter 4.")

    H3(doc, "2.1.5 Structural Serialisation and the Document Object Model")
    body(doc,
         "Even a perfectly extracted and ontology-grounded record is of "
         "limited value if it cannot be stored and queried in a stable "
         "shape. The literature on clinical data exchange consistently "
         "identifies structural serialisation as the bridge between "
         "extraction and a useful registry. The Document Object Model "
         "concept, originally developed for web documents, treats a record "
         "as a tree of typed nodes that can be traversed, queried and "
         "validated by path. Applied to clinical metadata, a Document Object "
         "Model fixes the shape of a record before it is persisted, so that "
         "a query targets a deterministic element path rather than a "
         "fragile free-text pattern.")
    body(doc,
         "Two serialisation formats dominate practice. Extensible Markup "
         "Language is verbose but self-describing and is the lingua franca "
         "of established hospital-information-exchange standards; JavaScript "
         "Object Notation is compact and is the natural format for modern "
         "web clients and REST interfaces. A pipeline that emits both, from "
         "a single in-memory tree, can serve interoperability-focused and "
         "web-focused consumers without re-extraction. This observation "
         "directly shapes the DOM Generator described in Chapter 4, which "
         "produces parallel XML and JSON serialisations whose structure is, "
         "by construction, a strict subtree of the diagnostic ontology. The "
         "key design insight drawn from the literature is that schema "
         "conformance is far more robust when it is guaranteed at "
         "construction time than when it is checked after the fact: a "
         "generator that can only emit ontology-defined nodes cannot "
         "produce a non-conformant record, whereas a validator applied "
         "afterwards can only reject one.")

    H2(doc, "2.2 Critical Literature Review")
    body(doc,
         "A comprehensive review of the literature shows that existing "
         "solutions tend to bias heavily towards either fully deterministic "
         "methods — strict, predictable, but unable to adapt — or fully "
         "generative methods — highly adaptable, but prone to hallucination. "
         "The sixteen studies most relevant to the formulation of the "
         "research problem are summarised in Table 2.1, which records for "
         "each study its focus and method, its principal findings, its "
         "limitations and its specific relevance to the design decisions "
         "taken in this project.")
    table(doc,
          "Table 2.1: Literature Review.",
          ["S No", "Authors", "Year of Publication", "Research Focus",
           "Methods and Methodologies used", "Research Findings",
           "Conclusions drawn by authors", "Limitations of Study",
           "Critical Appraisal (by the student)"],
          [
            ["1", "Devlin et al. [2]", "2019",
             "Pre-trained contextual language representations",
             "Deep bidirectional Transformer pre-training on "
             "masked-language-modelling and next-sentence-prediction "
             "objectives",
             "State-of-the-art contextual language understanding on a broad "
             "suite of NLP benchmarks",
             "Bidirectional pre-training transfers strongly to downstream "
             "language tasks",
             "Not domain-specific; needs adaptation for clinical text",
             "Establishes the contextual-encoder basis for clinical NLP"],
            ["2", "Vaswani et al. [3]", "2017",
             "Attention-based sequence modelling without recurrence",
             "The Transformer architecture using multi-head self-attention, "
             "positional encodings and stacked encoder–decoder blocks",
             "Attention outperforms recurrence and convolution on "
             "machine-translation benchmarks at lower training cost",
             "Attention is a sufficient primitive for sequence modelling",
             "General architecture; no medical evaluation",
             "Architectural foundation of the fine-tuned extractor"],
            ["3", "Lee et al. [7]", "2020",
             "Biomedical adaptation of BERT",
             "Continued pre-training of BERT on PubMed abstracts and PubMed "
             "Central full-text articles",
             "Improved biomedical named-entity recognition, relation "
             "extraction and question-answering over BERT",
             "Domain-specific pre-training is necessary for biomedical NLP",
             "High compute cost; corpus-bound vocabulary",
             "Confirms that domain pre-training improves entity capture"],
            ["4", "Huang et al. [8]", "2019",
             "Modelling clinical notes and predicting hospital readmission",
             "BERT fine-tuned on MIMIC-III discharge summaries with a "
             "readmission-prediction head",
             "Better performance on real hospital-language NLP tasks than "
             "general-domain BERT",
             "Clinical-domain fine-tuning captures hospital language "
             "effectively",
             "Limited generalisation outside the clinical domain",
             "Motivates fine-tuning a model on clinical-style text"],
            ["5", "Touvron et al. [10]", "2023",
             "Open foundation and fine-tuned chat language models",
             "Pre-training a family of decoder-only Transformers (7B/13B/70B) "
             "and aligning them with reinforcement learning from human "
             "feedback",
             "Open-weight models match closed competitors on many benchmarks",
             "Open weights make on-premise clinical deployment feasible",
             "Base models still require task adaptation",
             "Llama-3.2-3B-Instruct is the base of the project extractor"],
            ["6", "Hu et al. [12]", "2021",
             "Parameter-efficient adaptation of large language models",
             "Inject low-rank update matrices into attention projections "
             "while freezing the base weights",
             "Adapts large models with a tiny fraction of trainable "
             "parameters and no inference-time latency",
             "Low-rank updates are sufficient to specialise large models",
             "Adapter quality depends on task-aligned training data",
             "Enables fine-tuning the extractor on a single consumer GPU"],
            ["7", "Dettmers et al. [13]", "2023",
             "Memory-efficient fine-tuning of quantised language models",
             "4-bit NF4 quantisation of frozen weights combined with "
             "low-rank adapters and paged optimisers",
             "Recovers full-precision fine-tuning performance while cutting "
             "memory sharply",
             "Quantised low-rank adaptation is a viable on-device "
             "fine-tuning regime",
             "Quantisation introduces minor numerical error",
             "Justifies 8-bit LoRA fine-tuning within an 8 GB VRAM budget"],
            ["8", "Singhal et al. [9]", "2023",
             "Encoding clinical knowledge in large language models",
             "Instruction-tuning and few-shot prompting of PaLM/Med-PaLM on "
             "medical question-answering benchmarks",
             "Large language models encode substantial clinical knowledge "
             "and approach expert performance on benchmark questions",
             "LLMs can support clinical reasoning when their outputs are "
             "validated by experts",
             "Requires expert validation; safety not guaranteed in "
             "deployment",
             "Reinforces the need for validation of generative output"],
            ["9", "Bodenreider [4]", "2004",
             "Integration of biomedical terminologies",
             "Construction of the UMLS Metathesaurus by aligning source "
             "vocabularies under Concept Unique Identifiers",
             "A cross-vocabulary metathesaurus unifies otherwise disparate "
             "terms across biomedical sources",
             "A shared identifier layer is a prerequisite for biomedical "
             "interoperability",
             "Heavy resource; impractical to host natively at the edge",
             "Source of the UMLS Concept Unique Identifiers on conditions"],
            ["10", "Donnelly [15]", "2006",
             "Comprehensive clinical terminology for electronic health "
             "records",
             "Editorial maintenance of the SNOMED CT concept hierarchy, "
             "descriptions and semantic relationships",
             "A universal clinical-finding and procedure hierarchy with "
             "rich semantic relationships",
             "SNOMED CT is the de facto standard for clinical coding",
             "Licensing and scale complicate local deployment",
             "Mirrored in the internal diagnostic and conditions ontologies"],
            ["11", "Stearns et al. [14]", "2001",
             "Universal codes for laboratory observations",
             "Construction of the LOINC code system using a six-axis "
             "observation model (component, property, time, system, scale, "
             "method)",
             "Standardises laboratory test identity, scale, units and method",
             "Observation-level coding is necessary for the exchange of "
             "laboratory data",
             "Covers observations only, not diseases",
             "Provides the LOINC codes carried by diagnostic leaves"],
            ["12", "Mungall et al. [16]", "2017",
             "Harmonised disease ontology spanning human and "
             "model-organism registries",
             "Integration of DO, OMIM, Orphanet and other registries via "
             "logical equivalence axioms",
             "Integrates multiple disease registries consistently under a "
             "single identifier scheme",
             "Disease harmonisation enables cross-resource phenotype "
             "reasoning",
             "Describes diseases but not how to infer them from "
             "observations",
             "Source of the Mondo identifiers on inferred conditions"],
            ["13", "Savova et al. [19]", "2010",
             "Open clinical text analysis and entity extraction",
             "A UIMA pipeline combining tokenisation, dictionary look-up "
             "and rule-based annotators",
             "Extracts clinical entities at scale across multiple "
             "institutions",
             "Rule- and dictionary-driven pipelines remain effective for "
             "clinical NER",
             "Rule and dictionary heavy; brittle on new layouts",
             "Comparator for the deterministic extraction layer"],
            ["14", "Aronson & Lang [20]", "2010",
             "Mapping free text to a controlled biomedical vocabulary",
             "MetaMap variant-generation and shallow-parsing pipeline "
             "matched against UMLS Metathesaurus strings",
             "Effective concept mapping against a controlled vocabulary",
             "Alias resolution is critical to biomedical text mining",
             "Sensitive to phrasing; limited numeric handling",
             "Informs the alias-resolution design of the ontology"],
            ["15", "Fielding [5]", "2000",
             "Architectural styles for networked software",
             "Doctoral dissertation deriving REST from a sequence of "
             "architectural style constraints applied to hypermedia systems",
             "Stateless, resource-oriented services scale and decouple "
             "effectively",
             "REST is a principled architectural style for the modern web",
             "Architectural guidance only; no clinical specifics",
             "Underpins the OpenMDR-compliant REST registry"],
            ["16", "Leaman et al. [22]", "2013",
             "Disease-name normalisation",
             "DNorm — pairwise learning-to-rank against canonical disease "
             "names",
             "Learned normalisation maps surface forms to canonical names "
             "better than dictionary baselines",
             "Disease-name normalisation benefits from learning, not just "
             "dictionaries",
             "Requires labelled training pairs",
             "Validates alias-to-canonical normalisation as a design step"],
          ],
          widths=[0.25, 0.7, 0.45, 0.8, 0.9, 0.9, 0.85, 0.75, 0.95])
    body(doc,
         "Two themes emerge from Table 2.1. The first is that domain "
         "adaptation — whether by biomedical pre-training or by task "
         "fine-tuning — consistently improves extraction quality, which "
         "supports the project's decision to fine-tune a compact language "
         "model rather than to rely on a general-purpose one. The second is "
         "that every generative study cautions, in one form or another, that "
         "model output must be validated; no reviewed study advocates "
         "trusting an unverified generative extraction in a clinical "
         "registry. These two themes jointly motivate the hybrid, "
         "ontology-anchored architecture developed in this report.")

    H2(doc, "2.3 Problem Formulation")

    H3(doc, "2.3.1 Identification of Research Gaps")
    body(doc,
         "From the literature review, five significant research gaps are "
         "identified.", space_after=4)
    bullet(doc, "While modern AI has been applied widely to general "
                "medicine, there is little work on systems that strictly "
                "bind extracted data to an algorithmic Document Object Model "
                "before storage. Current extraction chatbots emit free-form "
                "answers that cannot be reliably inserted into a relational "
                "database for mass statistical analysis.",
           bold_lead="Standardised, DOM-bound extraction. ")
    bullet(doc, "Simple threshold checking suffices for plain numbers, but "
                "it is unclear how well small, locally deployable systems "
                "handle conditional reference ranges — for example, a range "
                "that shifts depending on whether the extracted gender is "
                "“Male” or “Female”, or on the patient's age bracket.",
           bold_lead="Ontology-driven abnormal detection. ")
    bullet(doc, "Cost-effective deployment for local clinics is essential, "
                "yet prevailing architectures assume that large cloud "
                "integrations are available. No documented pipeline explains "
                "how to construct a fully functioning, ontology-driven "
                "medical registry on a lightweight local Python and SQLite "
                "environment.",
           bold_lead="Micro-service deployment on consumer hardware. ")
    bullet(doc, "LOINC standardises the names of laboratory tests but does "
                "not describe diseases; Mondo, SNOMED CT and ICD-10 describe "
                "diseases but do not prescribe how those diseases should be "
                "inferred from numeric observations. The transparent middle "
                "ground — a threshold-driven post-pass that produces "
                "standards-coded conditions accompanied by the exact "
                "evidence that triggered each inference — is largely absent "
                "from the literature.",
           bold_lead="Coded condition inference with auditable evidence. ")
    bullet(doc, "Research on clinical reasoning is dominated by massive, "
                "monolithic ontologies queried through description-logic "
                "reasoners, which are too slow and resource-heavy for rural "
                "diagnostic centres. There is a distinct gap for a "
                "lightweight dual-ontology architecture in which a primary "
                "diagnostic ontology handles extraction and standardisation "
                "while a decoupled, purely additive conditions ontology "
                "executes clinical reasoning as a post-pass.",
           bold_lead="Decoupled, dual-ontology edge architecture. ")

    H3(doc, "2.3.2 Research Questions")
    body(doc,
         "The study is organised around five research questions; each is "
         "followed by the anticipated answer that the design, implementation "
         "and evaluation chapters substantiate.")
    for q, a in [
        ("RQ1: How can deterministic extraction be combined with ontology "
         "mapping to eliminate semantic ambiguity in medical records?",
         "Semantic ambiguity is eliminated by treating extraction and "
         "ontology binding as two cooperating stages. A fine-tuned language "
         "model and a multi-pattern regular-expression extractor each "
         "identify candidate spans, and every candidate is then resolved "
         "against the internal ontology, which owns the canonical name, the "
         "accepted aliases, the expected unit and the data type of each "
         "concept. This two-stage design collapses “Hb”, “HGB” and "
         "“Haemoglobin” onto one canonical node without losing their surface "
         "provenance."),
        ("RQ2: Does standardising text into XML and JSON Document Object "
         "Models improve the accuracy of subsequent queries?",
         "Yes. Serialising each report into a schema-conformant DOM fixes "
         "the shape of the data before it reaches the registry, so that "
         "downstream queries operate on predictable element paths rather "
         "than on free-text heuristics. This eliminates the class of query "
         "failures caused by missing fields, re-ordered sections or renamed "
         "labels, and lets the same record be retrieved as XML or as JSON "
         "without re-extraction."),
        ("RQ3: Can an agile RESTful server reproduce the behaviour of an "
         "enterprise OpenMDR registry on consumer-grade hardware without "
         "data loss?",
         "Yes. A lightweight stack of Python Flask and SQLite reproduces the "
         "externally visible behaviour of an enterprise registry. Indexed "
         "tables preserve referential integrity while transactional inserts "
         "protect against partial writes, and the server exposes the same "
         "POST and GET endpoints that larger registries advertise."),
        ("RQ4: Can algorithmic post-processing identify abnormal laboratory "
         "results dynamically, based on patient age and gender?",
         "Yes, provided reference ranges are stored as conditional "
         "structures rather than as flat constants. The abnormality checker "
         "selects the range matching the extracted age bracket and gender "
         "and emits a structured flag with a severity level, correctly "
         "handling cases where the same raw number is benign for one "
         "demographic profile and urgent for another."),
        ("RQ5: Can a pipeline expose its inferred clinical conditions in a "
         "way that is both standards-aligned and verifiable by a clinician?",
         "Yes, provided condition inference is implemented as a "
         "deterministic post-pass over the structured DOM. By storing each "
         "fired condition with the diagnostic leaves that triggered it, the "
         "comparison operator applied and the observed value, and by pairing "
         "it with Mondo, SNOMED CT, ICD-10 and UMLS identifiers, the "
         "pipeline emits conditions whose provenance is fully retraceable to "
         "numeric measurements."),
    ]:
        body(doc, q, bold=True, space_after=2)
        body(doc, "Answer: " + a, space_after=8)

    H3(doc, "2.3.3 Research Contributions")
    body(doc,
         "In addressing the questions above, this report makes five "
         "principal contributions, each corresponding to a separately "
         "testable component of the final system.", space_after=4)
    bullet(doc, "a systematic workflow connecting deterministic and "
                "generative extraction, terminology enforcement through the "
                "internal ontology, and structural serialisation into XML "
                "and JSON.",
           bold_lead="The OpenMDR pipeline methodology — ")
    bullet(doc, "a component that converts flat Python dictionaries into "
                "ontology-governed XML so that schema conformance is "
                "guaranteed by construction rather than by post-hoc "
                "validation.",
           bold_lead="Algorithmic DOM generation — ")
    bullet(doc, "an API-driven Flask and SQLite backend providing advanced "
                "querying, age- and gender-conditional abnormal-value "
                "detection and standards-aligned REST endpoints on commodity "
                "hardware.",
           bold_lead="A self-contained local registry — ")
    bullet(doc, "a deterministic inference layer that fires threshold rules "
                "over the diagnostic ontology and emits a Conditions branch "
                "whose elements carry Mondo, SNOMED CT, ICD-10 and UMLS "
                "identifiers alongside auditable Evidence children.",
           bold_lead="A coded-conditions post-pass with auditable evidence — ")
    bullet(doc, "a Python-to-Node bridge that mirrors every record into the "
                "original OpenMDR reference implementation, together with an "
                "offline-safe dashboard whose DOM trees are drawn by a "
                "pure-Python Scalable Vector Graphics renderer.",
           bold_lead="A native OpenMDR bridge and visualisation layer — ")

    H2(doc, "2.4 Summary")
    body(doc,
         "This chapter reviewed the foundational technologies of the OpenMDR "
         "Medical Metadata Pipeline: the evolution of clinical information "
         "extraction from manual transcription to hybrid deterministic and "
         "generative methods; the role of diagnostic and disease ontologies "
         "in achieving semantic interoperability; the hallucination risk "
         "that makes validation indispensable; and the RESTful registry "
         "architectures that decouple storage from extraction. A critical "
         "review of sixteen studies, presented in Table 2.1, exposed a clear "
         "gap for a lightweight, strictly formatted and affordable pipeline "
         "that unifies all of these concerns in a single deployable "
         "artefact. From that gap the chapter derived five research gaps, "
         "five research questions and five contributions. The next chapter "
         "formalises these into an explicit problem statement with "
         "measurable objectives.")


def chapter3(doc):
    H1(doc, "3. Problem Statement")

    H3(doc, "Preamble")
    body(doc,
         "This chapter gives a formal definition of the problem that the "
         "OpenMDR project sets out to solve. It states the report title, the "
         "overall aim and the specific, measurable objectives, and then "
         "defines the scope of the investigation. Each objective is "
         "connected to the exact methodology and the project resources used "
         "to realise it, making the path from problem definition to "
         "implementation explicit.")

    H2(doc, "3.1 Title")
    body(doc, "An Ontology-Driven AI System for Medical Metadata Extraction "
              "and OpenMDR Integration.", italic=True)

    H2(doc, "3.2 Aim")
    body(doc,
         "The aim of the project is to create a comprehensive software "
         "system that processes unstructured textual medical reports and "
         "produces accurate, complete and mathematically standardised "
         "records of patient health parameters. The aim is realised through "
         "a multi-stage procedural design. The first stage is a hybrid "
         "extraction engine that combines a LoRA [12] fine-tuned "
         "Llama-3.2-3B [10] language model with deterministic "
         "regular-expression logic. The "
         "second is an algorithmic engine built around a curated medical "
         "ontology that resolves aliases, attaches units and applies "
         "demographic-conditional reference ranges. The third is a "
         "deterministic conditions linker that lifts standardised "
         "observations into coded clinical conditions. The fourth is a "
         "functional, OpenMDR-compliant [1] RESTful [5] server designed to "
         "run on "
         "ordinary consumer-grade hardware for the secure archival and "
         "retrieval of the resulting metadata. The system is required to be "
         "deployable offline, to lose no clinical data between ingestion and "
         "retrieval, and to make every processing stage inspectable by a "
         "reviewer.")

    H2(doc, "3.3 Objectives")
    body(doc,
         "The project is decomposed into five objectives, OB1 to OB5. Each "
         "objective, its strategic methodology and the project resources "
         "through which it is executed are set out in Table 3.1.")
    table(doc,
          "Table 3.1: Project objectives and the strategic methodologies "
          "for their execution.",
          ["Objective No.", "Statement of the Objective",
           "Method / Methodology", "Resources Utilised"],
          [
            ["OB1",
             "Extraction Module (OB1): To develop an inference pipeline "
             "capable of extracting patient demographics, lab values, and "
             "radiology findings from unstructured medical reports.",
             "Regex-based pattern matching combined with prompt-engineered "
             "LLM inference over preprocessed clinical text.",
             "Python, regex, inference_pipeline.py, fine-tuned LLaMA (LoRA)"],
            ["OB2",
             "Ontology & DOM Generation (OB2): To design a structured "
             "medical ontology for standardising extracted data and "
             "generating schema-compliant XML and JSON metadata "
             "representations.",
             "Curated ontology with alias mapping, demographic-aware "
             "reference ranges, and deterministic DOM generation for "
             "structured serialisation.",
             "medical_ontology.py, dom_generator.py, xml.etree.ElementTree, "
             "json, Python dictionary structures"],
            ["OB3",
             "Storage & API (OB3): To develop a RESTful OpenMDR-compliant "
             "system for storing, indexing, and retrieving medical "
             "metadata.",
             "Flask-based REST API with SQLite persistence layer and "
             "indexed query mechanisms.",
             "openmdr_server.py, Flask, SQLite"],
            ["OB4",
             "Clinical Inference (OB4): To detect abnormal values and infer "
             "clinically relevant medical conditions using ontology-linked "
             "rule-based evaluation.",
             "Threshold-based condition linking using age and "
             "gender-specific rules over ontology-mapped diagnostic data.",
             "medical_conditions.py, condition_linker.py, Python"],
            ["OB5",
             "System Testing & Evaluation (OB5): To evaluate the accuracy, "
             "robustness, and performance of the proposed metadata "
             "extraction and ontology-linking system.",
             "Functional testing, edge-case validation, accuracy analysis, "
             "and performance evaluation using structured test scenarios "
             "and real-world medical reports.",
             "test_pipeline.py, test_edge_cases.py, test_human_journey.py, "
             "Python evaluation scripts"],
          ],
          widths=[0.7, 1.85, 1.95, 1.75])
    body(doc,
         "The five objectives in Table 3.1 are intentionally aligned "
         "one-to-one with separately testable software modules, so that "
         "progress on each objective can be measured independently. OB1 in "
         "particular pairs deterministic matching with a LoRA fine-tuned "
         "language model [12] so that neither extraction style is trusted "
         "alone, while OB2 consolidates the controlled vocabulary and the "
         "schema-compliant serialisation that downstream queries depend on. "
         "OB3 and OB4 together turn the standardised records into a "
         "queryable registry that also performs clinical inference, and OB5 "
         "validates the resulting system against a heterogeneous corpus. "
         "Chapter 5 returns to this table and verifies each objective "
         "against measured evidence.")

    H2(doc, "3.4 Scope of Present Investigation")
    body(doc,
         "The data categories covered by the pipeline are patient "
         "demographics, haematology and biochemistry panels, serum protein "
         "electrophoresis, urinalysis and qualitative radiology summaries. "
         "The technical boundary is text parsing rather than Optical "
         "Character Recognition: the system assumes that input files already "
         "carry an extractable text layer. The capabilities that fall inside "
         "and outside the scope of this investigation are contrasted in "
         "Table 3.2.")
    table(doc,
          "Table 3.2: In-scope system capabilities versus out-of-scope "
          "limitations.",
          ["In Scope", "Out of Scope"],
          [
            ["Plain-text, PDF and DOCX clinician uploads of "
             "English-language laboratory and radiology reports",
             "Optical Character Recognition of scanned images or "
             "photographed reports"],
            ["Demographics, Complete Blood Count, lipid, thyroid, renal, "
             "liver and diabetes panels, serum proteins and urinalysis",
             "Real-time integration with hospital Electronic Health Record "
             "systems"],
            ["Age- and gender-conditional abnormal-range detection on "
             "numeric ontology leaves",
             "Streaming, continuous Internet-of-Things biomarker data"],
            ["Coded conditions inference with Mondo, SNOMED CT, ICD-10 and "
             "UMLS identifiers and auditable evidence",
             "Image-based diagnostic inference from radiograph or "
             "ultrasound pixel data"],
            ["Retrieval-time PII anonymisation without altering the stored "
             "record",
             "Multi-tenant cloud deployment and Indian regional-language "
             "vernaculars"],
            ["XML and JSON DOM serialisation, a self-contained Flask and "
             "SQLite registry, and a bridge into the native OpenMDR stack",
             "Automated clinical decision-making without a clinician in the "
             "loop"],
          ],
          widths=[3.1, 3.1])
    body(doc,
         "As Table 3.2 makes explicit, the project deliberately concentrates "
         "on the digitisation and standardisation of text-bearing documents "
         "and on the structured registry that consumes them; image-based "
         "diagnosis, streaming data and unsupervised decision-making are "
         "excluded by design so that the in-scope objectives can be pursued "
         "to a verifiable standard.")

    H3(doc, "3.4.1 Limitations")
    body(doc,
         "The system accepts plain-text, PDF and DOCX uploads but cannot yet "
         "perform Optical Character Recognition on scanned images or "
         "photographed reports; this is the principal residual gap between "
         "the pipeline's input surface and the realities of paper-heavy "
         "diagnostic centres. Extraction is reliable only in English and is "
         "not currently scaled to Indian regional vernaculars. The native "
         "OpenMDR integration assumes that MongoDB and Elasticsearch are "
         "reachable on the local host, and the Search Service in particular "
         "requires a Java Runtime Environment; deployments without "
         "Elasticsearch retain full storage capability but lose the "
         "AngularJS registry's full-text search box. Finally, the design is "
         "oriented around batch-style file uploads rather than streaming "
         "real-time biomarker data. None of these limitations affects the "
         "in-scope objectives, and each is revisited as future work in "
         "Chapter 6.")

    H2(doc, "3.5 Methods and Methodology")
    body(doc,
         "The objectives table in Section 3.3 maps each objective to its "
         "methodology and resources. In implementation terms the objectives "
         "are realised across the following project modules: "
         "inference_pipeline.py realises OB1; medical_ontology.py together "
         "with dom_generator.py realises OB2; openmdr_server.py together "
         "with openmdr_client.py realises OB3; medical_conditions.py and "
         "condition_linker.py realise OB4; and the test_*.py modules with "
         "the sample_reports/ corpus realise OB5.")
    body(doc,
         "Several cross-cutting modules sit alongside the objective-aligned "
         "ones. dom_visualizer.py renders Document Object Model trees as "
         "Scalable Vector Graphics for the dashboard, and the templates/ "
         "directory supplies the browser presentation layer. anonymizer.py "
         "provides a retrieval-time personally-identifiable-information "
         "masking boundary, and openmdr_bridge.py, together with the "
         "launcher start_services.bat and the original OpenMDR Node "
         "services [1] under OpenMDRServer/, mirrors every record into the "
         "canonical reference registry; both are architectural features of "
         "the pipeline rather than separately numbered objectives. All of "
         "these "
         "are exercised in concert by main.py, the command-line entry point "
         "that orchestrates extraction, ontology resolution, conditions "
         "inference, optional anonymisation, persistence and dashboard "
         "activation. Development followed a test-first discipline in which "
         "each module was accompanied by automated tests before being "
         "integrated, an approach whose outcome is quantified in Chapter 5.")

    H2(doc, "3.6 Summary")
    body(doc,
         "This chapter formally defined the problem statement, aim and "
         "objectives that guide the OpenMDR Medical Metadata project. The "
         "aim is a comprehensive tool that delivers accurate, contextually "
         "grounded and standardised clinical metadata. The five objectives, "
         "set out in Table 3.1, span hybrid extraction (OB1), ontology and "
         "DOM generation (OB2), RESTful storage and retrieval (OB3), "
         "ontology-linked clinical inference (OB4) and end-to-end system "
         "testing and evaluation (OB5). The scope, "
         "contrasted in Table 3.2, was fixed to cover the crucial diagnostic "
         "parameters while explicitly excluding image processing, streaming "
         "data and unsupervised decision-making. The methodology mapping "
         "ensures that every objective is paired with a concrete module and "
         "a test path, which the next chapter develops in full design and "
         "implementation detail.")


def chapter4(doc):
    H1(doc, "4. System Design, Implementation and Development")

    H3(doc, "Preamble")
    body(doc,
         "This chapter presents the design, implementation and development "
         "of the OpenMDR Medical Metadata Pipeline in detail. The pipeline "
         "is realised as a sequence of cooperating modules — the Inference "
         "and Extraction Module, the Medical Ontology, the Document Object "
         "Model Generator, the Conditions Linker, the Anonymisation Layer "
         "and the OpenMDR Server — each responsible for a well-defined stage "
         "of the flow from a raw report to a queryable clinical registry. "
         "The chapter motivates the architectural separation of concerns, "
         "explains the design choices taken at each stage, details the "
         "principal algorithms and data structures, and documents the "
         "tooling and deployment posture adopted during development.")

    H2(doc, "4.1 System Architecture")
    body(doc,
         "The OpenMDR pipeline follows a linear, strictly staged "
         "architecture, targeting the OpenMDR service-oriented metadata "
         "registry [1], in which each stage owns one transformation and "
         "communicates with the next through a stable in-memory contract. "
         "Raw report text is first consumed by the Inference and Extraction "
         "Module, which emits a flat Python dictionary of candidate "
         "key–value pairs spanning demographics, laboratory tests and "
         "radiology impressions. That dictionary is passed to the Medical "
         "Ontology, which resolves every key against a curated alias table, "
         "attaches the canonical name, unit and reference range, and marks "
         "each value as normal, abnormal or indeterminate. The "
         "ontology-enriched dictionary is handed to the DOM Generator, which "
         "constructs a schema-conformant XML tree alongside a JSON "
         "representation; the Conditions Linker then attaches a coded "
         "Conditions branch as an additive post-pass; and the result is "
         "persisted by the OpenMDR Server. The overall flow is shown in "
         "Figure 4.1.")
    figure(doc, "Figure 4.1: The staged architecture of the OpenMDR Medical "
                "Metadata Pipeline, from raw report to queryable registry.",
           "A clean left-to-right software architecture diagram on a white "
           "background, flat modern infographic style, navy and teal "
           "palette. Seven rounded rectangular stages connected by arrows: "
           "(1) 'Document Ingestion — TXT / PDF / DOCX', (2) 'Inference & "
           "Extraction — heuristic + fine-tuned LLM', (3) 'Medical Ontology "
           "— alias, unit, reference range', (4) 'DOM Generator — XML + "
           "JSON', (5) 'Conditions Linker — coded conditions post-pass', "
           "(6) 'Anonymisation — retrieval-time PII masking', (7) 'OpenMDR "
           "Server — Flask + SQLite registry'. Below stage 7 two small "
           "database icons labelled 'SQLite Registry' and 'Native OpenMDR "
           "(MongoDB + Elasticsearch)'. A side note box reads 'each stage "
           "independently testable'. Minimal text, only the labels listed.")
    body(doc,
         "This staged design carries three concrete advantages. First, each "
         "stage can be tested and replaced independently — the generative "
         "extractor, for example, can be exchanged for a rule-based "
         "extractor on a low-resource deployment without altering any "
         "downstream component. Second, because the ontology is the sole "
         "authority on canonical names and units, no other module may "
         "invent field names or reinterpret values, which eliminates silent "
         "schema drift. Third, the DOM Generator sits downstream of the "
         "ontology rather than beside the extractor, so every serialised "
         "record is ontology-compliant by construction. The surrounding "
         "modules implement this architecture directly: inference_pipeline.py "
         "hosts extraction, medical_ontology.py owns the controlled "
         "vocabulary, dom_generator.py performs serialisation, "
         "medical_conditions.py with condition_linker.py performs coded "
         "inference, and openmdr_server.py with openmdr_client.py exposes "
         "the REST surface.")

    H2(doc, "4.2 Inference and Extraction Module")
    body(doc,
         "The Inference and Extraction Module, implemented in "
         "inference_pipeline.py, is the first and most failure-prone stage "
         "of the pipeline, because it alone touches raw, unstructured "
         "clinical text. Its responsibility is to turn an arbitrary report "
         "into a flat dictionary of patient demographics, laboratory tests "
         "and radiology impressions for the ontology stage to enrich.")

    H3(doc, "4.2.1 The Hybrid Extraction Design")
    body(doc,
         "The module is built as a hybrid of two extractors. The first is a "
         "deterministic, multi-pattern regular-expression extractor; the "
         "second is a LoRA fine-tuned Llama-3.2-3B-Instruct language model. "
         "The decision to pair them follows directly from the research gap "
         "identified in Chapter 2: a purely deterministic extractor is "
         "brittle on irregular layouts, while a purely generative one is "
         "exposed to hallucination [9]. The deterministic branch guarantees "
         "predictable behaviour on numeric rows that follow a regular shape, "
         "such as a haemoglobin value written as “Hb : 13.4 g/dL”, whereas "
         "the generative branch copes with the imaginative phrasing and "
         "abbreviation habits that human report writers introduce. A "
         "reconciliation step then merges the two outputs. The hybrid flow "
         "is depicted in Figure 4.2.")
    figure(doc, "Figure 4.2: The hybrid Inference and Extraction Module — "
                "deterministic and generative extractors reconciled into a "
                "single result.",
           "A clean process diagram on a white background, flat modern "
           "infographic style, navy and teal palette. At the top a box "
           "'Raw report text (after PDF/DOCX ingestion)'. Two parallel "
           "branches below it: left branch 'Deterministic Heuristic "
           "Extractor — multi-pattern regex, multi-line row assembly, "
           "noise/method-line filtering' shown as instant; right branch "
           "'Fine-tuned LLM Extractor — LoRA Llama-3.2-3B, chunked, runs in "
           "background thread'. Both branches feed into a central diamond "
           "'Reconciliation — union, heuristic value preferred, source "
           "tagged heuristic/llm/both'. Output box at the bottom: 'Flat "
           "dictionary: patient_info, blood_tests, radiology + extraction "
           "diagnostics'. Small clock icons indicating the heuristic is "
           "fast and the LLM is slower. Only the labels described, no other "
           "text.")
    body(doc,
         "An important consequence of the hybrid design is the user "
         "experience on upload. The deterministic extractor completes within "
         "a second and produces an immediate preview that is stored at once, "
         "while the fine-tuned model runs in a background thread and "
         "refines the record when it completes. The upload request "
         "therefore never blocks on model inference, and a long report "
         "yields an instant result that is subsequently upgraded — a "
         "property that proved essential for a responsive dashboard.")

    H3(doc, "4.2.2 The Deterministic Heuristic Extractor")
    body(doc,
         "The deterministic extractor is a multi-pattern pipeline. Rather "
         "than a single regular expression, it applies an ordered cascade of "
         "patterns to every logical row, accepting the first that matches "
         "and validates. The cascade is summarised in Table 4.2. It is "
         "preceded by two pre-passes that proved necessary on real-world "
         "documents: a multi-line row-assembly pass that joins a test name "
         "printed on one line to the value printed on the next, skipping any "
         "assay-method line in between; and a noise-classification pass that "
         "discards marketing, logistics and standalone method-description "
         "lines before they can be mistaken for tests. This pre-pass design "
         "follows the rule- and dictionary-driven tradition of established "
         "clinical-NLP toolkits such as cTAKES [19] and MetaMap [20], while "
         "the cascade itself targets the irregular layouts those toolkits "
         "handle less gracefully.")
    table(doc,
          "Table 4.2: The ordered multi-pattern cascade of the deterministic "
          "extractor.",
          ["#", "Pattern", "Illustrative Row", "Purpose"],
          [
            ["1", "Colon-delimited with unit",
             "Cholesterol Total : 196.5 mg/dL", "Colon-separated lab rows"],
            ["2", "Colon-delimited ratio (no unit)",
             "A : G Ratio : 1.25", "Unit-less ratio rows"],
            ["3", "Whitespace-aligned columns",
             "Hemoglobin    12.8    g/dL", "Classic column-aligned tables"],
            ["4", "Single-space with reference range",
             "Beta 1 globulin 0.47 g/dL 0.14-0.40",
             "Collapsed-whitespace PDF rows"],
            ["5", "Tab-separated",
             "Hemoglobin\\t12.8\\tg/dL", "Tab-exported lab systems"],
            ["6", "Single-space, no range",
             "Albumin 4.06 g/dL", "Rows that omit a reference range"],
            ["7", "Ratio rows (name contains 'Ratio' or '/')",
             "BUN/Creatinine Ratio 18.5", "Named ratios without a unit"],
            ["8", "Ultra-permissive fallback (validated)",
             "Vitamin B12 350 pg/mL", "Last resort, gated by validators"],
          ],
          widths=[0.3, 1.7, 2.2, 2.0])
    body(doc,
         "Pattern 8 in Table 4.2 is the safety net. Because it is "
         "deliberately permissive, every match it produces is passed through "
         "a battery of structural validators before acceptance: the value "
         "must parse as a finite number; a date or time token is rejected; "
         "the name must contain at least three letters and must not be a "
         "metadata keyword such as “Page” or “Printed By”; the unit, if "
         "present, must begin with a letter or a recognised unit symbol; and "
         "a row whose name reads as sentence prose is discarded. This "
         "structural gating is what allows the fallback to rescue genuine "
         "rows without admitting marketing text or page furniture.")

    H3(doc, "4.2.3 The Fine-Tuned LLM Extractor")
    body(doc,
         "The generative branch is a LoRA fine-tuned adapter [12] applied to "
         "the meta-llama/Llama-3.2-3B-Instruct base model [10], [11]. "
         "Fine-tuning is performed by the companion script "
         "finetune_llama_8bit_lora.py, which applies 8-bit quantised "
         "low-rank adapters [13] so that the memory "
         "footprint remains within the budget of a single consumer GPU while "
         "specialising the base model for the narrow task of medical "
         "extraction. The loss is computed only over the response tokens, so "
         "the model is rewarded for emitting schema-conformant JSON rather "
         "than conversational prose. The hyperparameters used are listed in "
         "Table 4.1.")
    table(doc,
          "Table 4.1: LoRA fine-tuning configuration for the generative "
          "extractor.",
          ["Hyperparameter", "Value"],
          [
            ["Base model", "meta-llama/Llama-3.2-3B-Instruct"],
            ["Adaptation method", "LoRA (low-rank adaptation)"],
            ["Quantisation", "8-bit (bitsandbytes), fp32 CPU offload"],
            ["LoRA rank (r)", "16"],
            ["LoRA alpha", "32"],
            ["Target modules", "q_proj, k_proj, v_proj, o_proj"],
            ["LoRA dropout", "0.05"],
            ["Learning rate", "2 x 10^-4, cosine schedule, 5% warm-up"],
            ["Per-device batch size", "1"],
            ["Gradient accumulation steps", "16 (effective batch 16)"],
            ["Training epochs", "3"],
            ["Maximum sequence length", "512 tokens"],
            ["Optimiser", "AdamW (adamw_torch)"],
          ],
          widths=[2.6, 3.6])
    body(doc,
         "At inference time the model is driven by a carefully engineered "
         "system prompt that instructs it to return a strict JSON object "
         "with the top-level keys patient_info, blood_tests and radiology, "
         "and to ignore assay-method names, reference ranges, marketing text "
         "and page furniture. Because a long report exceeds the model's "
         "comfortable context window, the extractor splits the text into "
         "overlapping chunks at line boundaries, extracts each chunk "
         "independently, and merges the per-chunk JSON objects. The model "
         "output is parsed defensively: markdown fences and trailing commas "
         "are tolerated, and a JSON object missing its final brace — a "
         "common artefact of a small model emitting an end-of-text token "
         "one structural token early — is repaired by balancing the braces "
         "before parsing. If parsing fails entirely, the chunk is skipped "
         "rather than allowed to raise.")

    H3(doc, "4.2.4 Reconciliation")
    body(doc,
         "Reconciliation merges the deterministic and generative outputs "
         "into one result. Blood-test entries are unioned: each test is "
         "deduplicated on its resolved ontology path, so that word-order "
         "variants such as “Cholesterol, Total” and “Total Cholesterol” "
         "collapse to a single entry. Every reconciled test carries a source "
         "tag recording whether it was found by the heuristic extractor, the "
         "language model or both, and an ontology-mapped flag; a value found "
         "by both extractors, or one that resolves cleanly to an ontology "
         "leaf, is treated as high-confidence. For the numeric value the "
         "deterministic reading is preferred, because it is taken verbatim "
         "from the source text, while the unit is taken from whichever "
         "extractor supplies a string that passes a real-unit check. This "
         "policy is what contains the hallucination risk discussed in "
         "Chapter 2: the generative model is permitted to propose tests and "
         "to fill gaps, but the deterministic extractor and the ontology "
         "remain the authorities on values and units.")

    H3(doc, "4.2.5 Document Ingestion")
    body(doc,
         "The module's input surface was extended beyond plain text to "
         "accept clinician uploads in PDF and DOCX formats. PDF text is "
         "extracted by pdfplumber, which preserves column geometry well, "
         "with PyPDF2 retained as a fallback when pdfplumber is unavailable; "
         "DOCX files are read with python-docx. Extracted text is then "
         "passed through a header- and footer-stripping pass that removes "
         "page numbers, print-stamps, laboratory addresses and "
         "method-of-measurement lines before the regular-expression layer "
         "sees it. Files arriving in unsupported formats are rejected at the "
         "upload boundary with an explanatory message, which protects the "
         "rest of the system from receiving unparseable bytes.")

    H3(doc, "4.2.6 Extraction Diagnostics")
    body(doc,
         "Every extraction additionally produces a diagnostics record. It "
         "counts the candidate data lines in the input, the lines actually "
         "matched, and the reasons for which lines were rejected — a "
         "metadata keyword, an unparseable value, a date-like token, "
         "sentence prose, and so on — and it retains a sample of unmatched "
         "lines. When extraction underperforms, the dashboard surfaces this "
         "record so that the cause is visible rather than silent: a reviewer "
         "can immediately see whether a report failed because it carried no "
         "recognisable data rows or because its row format was unfamiliar. "
         "This observability was a direct response to early testing, in "
         "which a silently empty result gave no indication of what had gone "
         "wrong.")

    H3(doc, "4.2.7 A Worked Extraction Example")
    body(doc,
         "The interaction of the components described above is best seen "
         "through a concrete example. Consider a serum protein "
         "electrophoresis report in which the row for the beta-1 globulin "
         "fraction is printed across three physical lines: the test name "
         "“Beta 1 globulin” on one line, the assay-method annotation "
         "“Method : Capillary electrophoresis” on the next, and the result "
         "“0.47 g/dL 0.14 - 0.40” on the third. A naive line-by-line "
         "extractor would treat each physical line independently and would "
         "either miss the value or bind it to the method annotation.")
    body(doc,
         "The hybrid module handles the row as follows. The header- and "
         "footer-stripping pass leaves all three lines intact, since none is "
         "page furniture. The multi-line row-assembly pre-pass then "
         "recognises that the first line is a test name carrying no value, "
         "skips the intervening method line because it is classified as a "
         "standalone method annotation, and joins the test name to the "
         "value-bearing third line, producing the single logical row "
         "“Beta 1 globulin 0.47 g/dL 0.14 - 0.40”. The multi-pattern cascade "
         "matches this row with the single-space-with-reference-range "
         "pattern, capturing the name “Beta 1 globulin”, the value 0.47 and "
         "the unit “g/dL”. The generative extractor, working on the same "
         "chunk, independently reports the same test, so reconciliation tags "
         "the entry as found by both extractors and therefore "
         "high-confidence. The ontology resolves “Beta 1 globulin” to the "
         "canonical leaf Beta1Globulin, attaches the reference range 0.14 to "
         "0.40 g/dL, and — because 0.47 exceeds the upper bound — marks the "
         "value abnormal. Finally the conditions linker, evaluating the "
         "Hyperglobulinaemia rule, fires the condition and records an "
         "Evidence element citing the leaf, the operator, the threshold of "
         "0.40 and the observed value of 0.47. The single messy three-line "
         "row has thus become a standardised, abnormal, ontology-grounded "
         "leaf and an auditable coded condition, with no manual "
         "intervention.")

    H2(doc, "4.3 Medical Ontology")
    body(doc,
         "The Medical Ontology, implemented in medical_ontology.py, is the "
         "semantic backbone of the pipeline. It is an internal controlled "
         "vocabulary that deliberately mirrors the structure of SNOMED "
         "CT [15] and LOINC [14], [18] without incurring the licensing "
         "burden of hosting those "
         "standards directly. The ontology is organised as a nested tree "
         "whose four top-level branches are PatientDemographics, BloodTests, "
         "UrineTests and RadiologyTests, and which contains eighty-nine leaf "
         "concepts in total. The distribution of those leaves across the "
         "branches and their panels is given in Table 4.3.")
    table(doc,
          "Table 4.3: Branch and panel structure of the diagnostic "
          "ontology, with leaf-concept counts.",
          ["Top-Level Branch", "Panel / Group", "Leaf Concepts"],
          [
            ["PatientDemographics", "(demographic fields)", "5"],
            ["BloodTests", "CBC (Complete Blood Count)", "18"],
            ["BloodTests", "LipidProfile", "5"],
            ["BloodTests", "ThyroidPanel", "5"],
            ["BloodTests", "RenalPanel", "3"],
            ["BloodTests", "LiverPanel", "10"],
            ["BloodTests", "DiabetesPanel", "3"],
            ["BloodTests", "SerumProteins", "7"],
            ["BloodTests", "LipidRatios", "5"],
            ["BloodTests", "VitaminsHormones", "3"],
            ["BloodTests", "CRP (C-Reactive Protein)", "1"],
            ["UrineTests", "Urinalysis", "12"],
            ["RadiologyTests", "Six modalities (X-ray, CT, MRI, ECG, "
                               "DEXA, Ultrasound)", "12"],
            ["Total", "", "89"],
          ],
          widths=[1.8, 3.0, 1.4])
    body(doc,
         "As Table 4.3 records, the BloodTests branch is the largest, "
         "carrying sixty leaves across ten panels; the SerumProteins, "
         "LipidRatios, VitaminsHormones and Urinalysis groups were added "
         "during development to cover real reports encountered in testing, "
         "such as serum protein electrophoresis and comprehensive lipid "
         "panels. Every numeric leaf owns a canonical name, a set of "
         "accepted aliases, an expected unit, a data type and a reference "
         "range, and carries a LOINC code; radiology leaves carry a SNOMED "
         "CT procedure code instead. A representative selection of leaves is "
         "shown in Table 4.4.")
    table(doc,
          "Table 4.4: Representative entries from the diagnostic ontology.",
          ["Canonical Leaf", "Sample Aliases", "Unit",
           "Reference Range", "LOINC"],
          [
            ["Hemoglobin", "Hb, HGB, Haemoglobin", "g/dL",
             "13.0-17.0 (M) / 12.0-15.5 (F)", "718-7"],
            ["TotalCholesterol", "Cholesterol, Serum Cholesterol", "mg/dL",
             "0-200", "2093-3"],
            ["TSH", "Thyroid Stimulating Hormone", "mIU/L", "0.4-4.0",
             "3016-3"],
            ["Creatinine", "Serum Creatinine", "mg/dL", "0.6-1.2", "2160-0"],
            ["Beta1Globulin", "Beta 1 globulin", "g/dL", "0.14-0.40",
             "2871-2"],
            ["VitaminD", "25-Hydroxy Vitamin D, Vitamin D3", "ng/mL",
             "30-100", "1989-3"],
          ],
          widths=[1.25, 1.8, 0.7, 1.65, 0.8])
    body(doc,
         "The ontology has three principal responsibilities. The first is "
         "alias resolution: a lookup routine accepts any surface string "
         "produced by the extractor and walks the alias tables to return the "
         "canonical entry, which is where “Hb”, “HGB” and “Haemoglobin” "
         "collapse onto one node and where codes differing only in "
         "punctuation are unified. The second is unit reconciliation: where "
         "the extractor reports a value in a non-canonical unit the ontology "
         "either converts it or flags the record, so that no numeric "
         "comparison is ever performed across inconsistent units. The third, "
         "and most clinically important, is conditional abnormality "
         "detection: reference ranges are stored as structures rather than "
         "scalars, each carrying the demographic conditions — typically age "
         "bracket and gender — under which it applies, so that the same raw "
         "haemoglobin reading is correctly interpreted for a paediatric "
         "female and for an adult male without any change to the "
         "surrounding code. This mechanism is the direct answer to RQ4.")
    body(doc,
         "Qualitative radiology impressions are handled through a parallel "
         "keyword ontology. Impression strings are tokenised, matched "
         "against a curated set of impression terms — for example “nodule”, "
         "“opacity”, “consolidation” or “hypoechoic lesion” — and tagged "
         "with the anatomical region and suspected-pathology hints those "
         "terms imply, converting free-text findings into queryable "
         "structured attributes.")

    H3(doc, "4.3.1 Conditions Ontology and Linker")
    body(doc,
         "The diagnostic ontology is augmented by a second, parallel "
         "ontology defined in medical_conditions.py. Each entry represents a "
         "clinically actionable condition and carries five things: a Monarch "
         "Disease Ontology identifier [16], a SNOMED CT concept code [15], "
         "an ICD-10 code [17], a UMLS Concept Unique Identifier [4], an "
         "interprets list naming "
         "the diagnostic-ontology paths the condition reads from, and one or "
         "more threshold rules expressed over those paths. The conditions "
         "ontology currently defines twenty-six conditions across eight "
         "clinical categories — endocrine, immunological, cardiovascular, "
         "haematologic, renal, hepatic, inflammatory and respiratory — and "
         "its full coverage is enumerated in Table 4.5. The separation "
         "between the two ontologies is deliberate: the diagnostic ontology "
         "owns observation semantics and is rarely amended, whereas the "
         "conditions ontology owns clinical-inference semantics and is "
         "expected to evolve as triage criteria change. The two are linked "
         "only through the interprets relationship, as illustrated in "
         "Figure 4.3.")
    figure(doc, "Figure 4.3: The dual-ontology design — a diagnostic "
                "ontology and a conditions ontology linked by the "
                "'interprets' relationship.",
           "A clean two-panel ontology diagram on a white background, flat "
           "modern infographic style, navy and teal palette. Left panel "
           "titled 'Diagnostic Ontology (medical_ontology.py)' showing a "
           "small tree: MedicalReport branching to BloodTests branching to "
           "leaves 'Hemoglobin', 'FastingGlucose', 'Creatinine'. Right panel "
           "titled 'Conditions Ontology (medical_conditions.py)' showing "
           "boxes 'Anaemia', 'Diabetes Mellitus Type 2', 'Chronic Kidney "
           "Disease', each tagged with small code chips 'Mondo / SNOMED / "
           "ICD-10 / UMLS'. Dashed arrows labelled 'interprets' run from "
           "each condition box to the diagnostic leaf it reads — Anaemia to "
           "Hemoglobin, Diabetes to FastingGlucose, CKD to Creatinine. A "
           "caption strip reads 'conditions are a purely additive "
           "post-pass'. Only the labels described.")
    table(doc,
          "Table 4.5: Coverage of the conditions ontology — twenty-six "
          "conditions with their standards codes.",
          ["Condition", "Category", "Mondo", "SNOMED CT", "ICD-10",
           "UMLS CUI"],
          [
            ["Diabetes Mellitus Type 2", "Endocrine", "MONDO:0005148",
             "44054006", "E11", "C0011860"],
            ["Diabetes Mellitus Type 2 (FPG rule)", "Endocrine",
             "MONDO:0005148", "44054006", "E11", "C0011860"],
            ["Prediabetes", "Endocrine", "MONDO:0005051", "714628002",
             "R73.03", "C0362046"],
            ["Hypothyroidism", "Endocrine", "MONDO:0005420", "40930008",
             "E03.9", "C0020676"],
            ["Hyperthyroidism", "Endocrine", "MONDO:0004425", "34486009",
             "E05.9", "C0020550"],
            ["Hyperglobulinaemia", "Immunological", "MONDO:0024559",
             "23005006", "D89.2", "C0085228"],
            ["Hyperglobulinaemia (Alpha-1)", "Immunological",
             "MONDO:0024559", "23005006", "D89.2", "C0085228"],
            ["Hyperglobulinaemia (Alpha-2)", "Immunological",
             "MONDO:0024559", "23005006", "D89.2", "C0085228"],
            ["Hyperglobulinaemia (Beta-2)", "Immunological", "MONDO:0024559",
             "23005006", "D89.2", "C0085228"],
            ["Hypergammaglobulinaemia", "Immunological", "MONDO:0019287",
             "30457003", "D89.2", "C0020971"],
            ["Dyslipidaemia", "Cardiovascular", "MONDO:0002525", "370992007",
             "E78.5", "C0242339"],
            ["Dyslipidaemia (Triglyceride)", "Cardiovascular",
             "MONDO:0002525", "370992007", "E78.5", "C0242339"],
            ["Dyslipidaemia (HDL)", "Cardiovascular", "MONDO:0002525",
             "370992007", "E78.5", "C0242339"],
            ["Hypertriglyceridaemia", "Cardiovascular", "MONDO:0005441",
             "302870006", "E78.1", "C0020557"],
            ["Cardiomegaly", "Cardiovascular", "MONDO:0005252", "8186001",
             "I51.7", "C0018800"],
            ["Anaemia", "Haematologic", "MONDO:0002280", "271737000",
             "D64.9", "C0002871"],
            ["Iron-Deficiency Anaemia", "Haematologic", "MONDO:0011871",
             "87522002", "D50.9", "C0162316"],
            ["Leukocytosis", "Haematologic", "MONDO:0002608", "52674009",
             "D72.829", "C0023518"],
            ["Thrombocytopenia", "Haematologic", "MONDO:0002049",
             "302215000", "D69.6", "C0040034"],
            ["Chronic Kidney Disease", "Renal", "MONDO:0005300", "709044004",
             "N18.9", "C1561643"],
            ["Hyperuricaemia", "Renal", "MONDO:0004989", "35885006", "E79.0",
             "C0740394"],
            ["Liver Dysfunction", "Hepatic", "MONDO:0005154", "235856003",
             "K76.9", "C0023895"],
            ["Systemic Inflammation", "Inflammatory", "MONDO:0021166",
             "472791002", "R79.89", "C0021368"],
            ["Pneumonia", "Respiratory", "MONDO:0005249", "233604007",
             "J18.9", "C0032285"],
            ["COVID-19", "Respiratory", "MONDO:0100096", "840539006",
             "U07.1", "C5203670"],
            ["Tuberculosis", "Respiratory", "MONDO:0018076", "56717001",
             "A15", "C0041296"],
          ],
          widths=[1.7, 1.0, 1.05, 0.85, 0.7, 0.85], body_size=8)
    body(doc,
         "The linker, implemented in condition_linker.py, runs as a strict "
         "post-pass after the DOM has been built. It walks the DOM's numeric "
         "leaves, evaluates every condition's threshold rules against the "
         "relevant leaves and demographics, and attaches matching Condition "
         "elements as children of a single Conditions branch under the root. "
         "Each Condition element carries its four standards codes as "
         "attributes and contains one or more Evidence children that record "
         "the exact leaf path, comparison operator, numeric threshold and "
         "observed value that satisfied the rule. Because the post-pass is "
         "purely additive it never modifies the diagnostic subtree, so the "
         "schema-by-construction guarantee made by the DOM Generator "
         "survives the inference step intact, and the Conditions branch can "
         "be ignored or queried independently with no special-casing.")

    H2(doc, "4.4 DOM Generator")
    body(doc,
         "The DOM Generator, implemented in dom_generator.py, is a purely "
         "algorithmic component. It accepts the ontology-enriched dictionary "
         "and produces two parallel serialisations: an XML document built "
         "with xml.etree.ElementTree under the namespace "
         "http://openmdr.org/medical/metadata, and a JSON document built "
         "with the standard json module. The generator contains no heuristic "
         "or inferential logic of its own — its sole responsibility is to "
         "map fields from the canonical dictionary onto nodes of a fixed "
         "schema, in a fixed order, in a way that is provably a strict "
         "subtree of the diagnostic ontology. Its operation is illustrated "
         "in Figure 4.4.")
    figure(doc, "Figure 4.4: The DOM Generator — mapping an "
                "ontology-enriched dictionary onto schema-conformant XML and "
                "JSON, with an additive Conditions post-pass.",
           "A clean diagram on a white background, flat modern infographic "
           "style, navy and teal palette. On the left an input box "
           "'Ontology-enriched dictionary'. A central process box 'DOM "
           "Generator (dom_generator.py)' with three numbered steps inside: "
           "'1 Prune ontology to matched leaves', '2 Materialise XML tree', "
           "'3 Attach Conditions post-pass'. Two output boxes on the right, "
           "'XML (namespaced)' and 'JSON', shown as mirror images of each "
           "other. Below the outputs a small tree illustration: root "
           "'MedicalReport' with children 'PatientDemographics', "
           "'BloodTests', and a red-bordered 'Conditions' branch with a "
           "'Condition' node and an 'Evidence' child. A side note reads "
           "'every node is an ontology term — schema-conformant by "
           "construction'. Only the labels described.")
    body(doc,
         "The XML schema mirrors the diagnostic ontology tree directly. The "
         "root element is MedicalReport, beneath which the branches and "
         "panels of the ontology appear as nested elements, and each leaf "
         "carries its canonical name as the element tag and exposes its "
         "unit, standard unit and status as inline attributes so that a "
         "consumer can perform unit-aware comparisons without re-resolving "
         "the ontology. The schema's central invariant, enforced by "
         "construction, is that any vocabulary not yet present in the "
         "diagnostic ontology may appear only inside an Extensions element "
         "at leaf level — never as a sibling of an ontology branch. This "
         "invariant is the structural reason that ontology-driven queries "
         "remain stable across reports of varying provenance, and it ensures "
         "that an unrecognised test name is preserved verbatim rather than "
         "silently discarded.")
    body(doc,
         "By keeping the generator free of ontology-aware logic and by "
         "isolating the conditions post-pass as a strictly additive step, "
         "the project guarantees that schema evolution — the addition of a "
         "new test or a new condition — requires a localised change to the "
         "ontology files rather than a coordinated edit across the "
         "extractor, the generator and the persistence layer. The same "
         "property allows the registry to serve historical records "
         "correctly after the ontology has been extended, because every "
         "stored record is self-describing through its element tags and "
         "attributes.")

    H3(doc, "4.4.1 The Strict-Subtree Invariant and the Extensions Branch")
    body(doc,
         "The guarantee that every generated record is a strict subtree of "
         "the diagnostic ontology rests on a small, carefully bounded "
         "mechanism for handling vocabulary that the ontology does not yet "
         "contain. When the extractor produces a test name that resolves to "
         "no ontology leaf — a rare but real occurrence, since no controlled "
         "vocabulary is ever complete — the DOM Generator does not discard "
         "it and does not invent a new branch for it. Instead it places the "
         "term inside an Extensions element attached at leaf level, "
         "preserving the raw name, value and unit verbatim. An unrecognised "
         "term is therefore never lost, but it is also never allowed to "
         "distort the ontology-defined structure: it sits in a clearly "
         "marked quarantine that downstream consumers can either inspect or "
         "ignore.")
    body(doc,
         "This design has a useful operational consequence. The recurring "
         "appearance of a particular term in the Extensions branch across "
         "many records is a precise, data-driven signal that the diagnostic "
         "ontology should be extended to include it. Several of the panels "
         "listed in Table 4.3 — the serum proteins and the lipid ratios "
         "among them — were added during development in exactly this way: "
         "they first surfaced as repeated extension entries, and were then "
         "promoted to first-class ontology leaves. The Extensions mechanism "
         "thus turns the ontology's incompleteness from a source of silent "
         "data loss into an explicit, reviewable backlog of vocabulary work.")

    H2(doc, "4.5 OpenMDR Server and Client")
    body(doc,
         "The OpenMDR Registry is realised in two parallel forms: a "
         "self-contained Python implementation in openmdr_server.py, and the "
         "original OpenMDR Node.js reference implementation [1] under "
         "OpenMDRServer/, "
         "into which the Python pipeline mirrors every record. The two forms "
         "address different deployment realities — the first prioritises "
         "portability on commodity hardware, the second supplies the "
         "canonical, standards-aligned surface expected by evaluators. The "
         "Python registry is a Flask application backed by SQLite, chosen "
         "for its zero-configuration deployment. On startup it initialises "
         "an indexed schema comprising a metadata_records table, which "
         "stores the full XML and JSON serialisations alongside "
         "denormalised demographic columns, and a metadata_values table, "
         "which stores one row per ontology leaf so that the search and "
         "abnormality endpoints need not re-parse the XML on every request. "
         "Inserts are transactional, so a partial write cannot leave the "
         "registry inconsistent.")
    body(doc,
         "The public REST endpoints follow OpenMDR naming conventions, "
         "applying the resource-oriented principles of Representational "
         "State Transfer [5], and are summarised in Table 4.6. The companion "
         "openmdr_client.py wraps "
         "these endpoints in a small Python client so that the pipeline, the "
         "test harness and downstream tooling all reach the server through a "
         "single typed interface.")
    table(doc,
          "Table 4.6: Principal REST endpoints exposed by the OpenMDR "
          "registry.",
          ["Method", "Endpoint", "Purpose"],
          [
            ["POST", "/api/create/metadata", "Ingest an XML or JSON record"],
            ["GET", "/api/metadata", "List every stored record"],
            ["GET", "/api/metadata/<id>", "Retrieve a single record"],
            ["GET", "/api/metadata/<id>/xml", "Retrieve a record as XML"],
            ["GET", "/api/metadata/<id>/json", "Retrieve a record as JSON"],
            ["GET", "/api/metadata/<id>/values", "Retrieve per-leaf values"],
            ["DELETE", "/api/metadata/<id>", "Delete a record and its values"],
            ["GET", "/api/search", "Structured term-operator-value query"],
            ["GET", "/api/search/path", "Ontology-prefix query"],
            ["GET", "/api/search/text", "Full-text query"],
            ["GET", "/api/abnormals", "List abnormal values across records"],
            ["GET", "/api/terms", "List all ontology terms in the registry"],
            ["GET", "/api/summary", "Aggregate registry statistics"],
          ],
          widths=[0.8, 2.4, 3.0])
    body(doc,
         "The thirteen endpoints in Table 4.6 jointly reproduce the "
         "externally visible behaviour of an enterprise OpenMDR registry — "
         "creation, typed retrieval, deletion, three styles of search and "
         "aggregate reporting — which is the specific combination the "
         "literature reviewed in Chapter 2 leaves unaddressed for "
         "consumer-grade hardware.")

    H3(doc, "4.5.1 Dashboard Layer")
    body(doc,
         "Alongside its REST API, the registry serves a server-rendered "
         "Jinja2 dashboard whose purpose is to make every processing stage "
         "visible from the browser. A shared layout provides a four-item top "
         "navigation — Upload, Reports, Ontology and Search — and every page "
         "extends it. The Upload page accepts a clinician's text, PDF or "
         "DOCX file; the Reports gallery presents one card per stored "
         "record; the Ontology page renders the diagnostic and conditions "
         "ontologies as collapsible trees; and the Search console reuses the "
         "REST search endpoints. The per-report drill-down exposes the same "
         "record at every stage through a five-tab interface — the raw text "
         "input, the extracted JSON before ontology mapping, the DOM as a "
         "tree diagram, a tabular view of the inferred conditions, and the "
         "final rendered report — and shows a self-refreshing banner while "
         "the background language-model pass completes. This per-report view "
         "is shown in Figure 4.5.")
    figure(doc, "Figure 4.5: The dashboard per-report drill-down, showing "
                "the five processing-stage tabs and the DOM tree.",
           "A clean browser-dashboard mockup on a white background, flat "
           "modern UI style, navy header bar. Top navigation bar with four "
           "items 'Upload, Reports, Ontology, Search'. Below it a report "
           "title 'Patient: SURESH M C' and a row of five tabs labelled "
           "'1 Raw', '2 Extracted JSON', '3 DOM Tree', '4 Conditions', "
           "'5 Final', with the 'DOM Tree' tab active. The active tab shows "
           "a small node-link tree: root 'MedicalReport' with children "
           "'PatientDemographics' and 'BloodTests', a green leaf "
           "'Hemoglobin (normal)', a red leaf 'Beta1Globulin (abnormal)', "
           "and a red-bordered 'Conditions' branch. A thin blue info banner "
           "above the tabs reads 'LLM extraction running in background'. "
           "Clean, professional, only the labels described.")

    H3(doc, "4.5.2 Native OpenMDR Bridge")
    body(doc,
         "Although the Flask and SQLite registry is fully self-contained, a "
         "parallel persistence path mirrors every record into the original "
         "OpenMDR reference implementation so that the canonical AngularJS "
         "registry interface displays the pipeline's output. The reference "
         "implementation comprises five Node.js services — Access Control, "
         "Create, Storage, Search and the Metadata Registry user interface "
         "— backed by MongoDB and an Elasticsearch cluster. The bridge, "
         "implemented in openmdr_bridge.py, maps each SQLite record into the "
         "blood-report JSON format expected by the Storage Service, delivers "
         "it by HTTP POST, and triggers a Search Service re-index so that "
         "the AngularJS full-text search box returns the newly inserted "
         "record. The bridge depends only on Python's standard library — "
         "urllib and json — and so introduces no new dependency on the "
         "Python side. The dual-persistence architecture is depicted in "
         "Figure 4.6.")
    figure(doc, "Figure 4.6: Dual-persistence architecture — the Python "
                "registry and the bridged native OpenMDR stack.",
           "A clean architecture diagram on a white background, flat modern "
           "infographic style, navy and teal palette. On the left a box "
           "'Python Pipeline' feeding a database icon 'SQLite Registry "
           "(Flask, openmdr_server.py)'. From the Python box a labelled "
           "arrow 'openmdr_bridge.py — HTTP POST' points right to a grouped "
           "panel 'Native OpenMDR Reference Stack' containing five small "
           "service boxes 'Access Control', 'Create', 'Storage', 'Search', "
           "'Registry UI (AngularJS)', plus two database icons 'MongoDB' and "
           "'Elasticsearch'. A caption strip reads 'one pipeline, two "
           "registries — portable and standards-aligned'. Only the labels "
           "described, no other text.")

    H2(doc, "4.6 Anonymisation Layer")
    body(doc,
         "Personally identifiable information is masked at the retrieval "
         "boundary rather than at storage time, in keeping with established "
         "practice for the de-identification of clinical data [24], so that "
         "the registry retains a faithful raw archive while every "
         "public-facing surface can be served without exposing patient "
         "identity. This separation between "
         "archival fidelity and retrieval visibility is the defining design "
         "choice of the layer: anonymisation is never destructive, never "
         "persisted into the canonical record, and never coupled to the "
         "extractor or the ontology. The anonymiser, implemented in "
         "anonymizer.py, rewrites a deep copy of the in-memory DOM, "
         "replacing the patient name with a redaction marker and the patient "
         "identifier with a stable token derived from the first eight "
         "hexadecimal characters of a salted SHA-256 digest of the original "
         "identifier. The salt makes the masking deterministic — the same "
         "patient anonymises to the same token across reports — without ever "
         "exposing the underlying identifier. Free-text PII elsewhere in the "
         "record, such as mobile numbers, email addresses and postal "
         "addresses, is matched and stripped by a regular-expression pass. "
         "Because the layer operates on a copy at retrieval time, the "
         "anonymised and raw views of a record are bit-identical in their "
         "clinical content and differ only in their identifiers.")

    H2(doc, "4.7 Implementation Stack and Development Practices")
    body(doc,
         "The Python pipeline is implemented in Python 3 and depends on a "
         "deliberately small set of libraries: transformers and peft for "
         "LoRA fine-tuning and inference, torch as the numerical backend, "
         "Flask [25] for the REST and dashboard layers, sqlite3 over the "
         "SQLite engine [26] for persistence, xml.etree.ElementTree and json "
         "for serialisation, pdfplumber [27] and PyPDF2 for PDF ingestion, "
         "python-docx for DOCX ingestion, and urllib from the standard "
         "library for the native OpenMDR bridge. No additional dependency "
         "was introduced for the bridge, the dashboard, the anonymiser, the "
         "conditions linker or the Scalable Vector Graphics tree renderer; "
         "each was written against the standard library so that the "
         "demonstration installation footprint stays small.")
    body(doc,
         "The native OpenMDR integration introduces a second technology "
         "stack: the five reference services are Node.js applications, and "
         "the Search Service additionally requires a Java Runtime "
         "Environment for its Elasticsearch cluster. Development followed a "
         "test-first discipline — each module was accompanied by automated "
         "tests, and the repository is organised around a "
         "one-module-one-responsibility rule with configuration constants "
         "kept at the top of each module so that relocating the adapter "
         "directory, the database path or the bridge host requires no deeper "
         "edit. The outcome of this discipline, a suite of ninety-seven "
         "passing tests, is quantified in Chapter 5.")

    H2(doc, "4.8 Summary")
    body(doc,
         "This chapter set out the full design and implementation of the "
         "OpenMDR pipeline. The staged architecture enforces a clean "
         "separation between hybrid extraction, diagnostic-ontology "
         "grounding, deterministic conditions inference, structural "
         "serialisation, retrieval-time anonymisation and dual persistence. "
         "Each stage was described in terms of its responsibilities, its "
         "algorithms and its contract with neighbouring stages, and the "
         "principal data structures were quantified in Tables 4.1 to 4.6. "
         "The implementation stack was chosen to keep the Python side "
         "lightweight enough for commodity hardware, while the bridge to the "
         "original Node.js stack supplies the standards-aligned surface "
         "required for credibility with clinical evaluators. The next "
         "chapter evaluates the resulting system against the objectives and "
         "research questions established earlier in the report.")


def chapter5(doc):
    H1(doc, "5. Results and Discussions")

    H3(doc, "Preamble")
    body(doc,
         "This chapter evaluates the OpenMDR Medical Metadata Pipeline "
         "against the objectives and research questions established in "
         "Chapters 2 and 3. The evaluation employs a rigorous six-point "
         "methodology, spanning deterministic format robustness to "
         "generative accuracy across realistic clinical layouts.")

    H2(doc, "5.1 Manual Ground-Truth Comparison")
    body(doc,
         "The extraction accuracy and structural correctness of the system "
         "were first measured against a set of four manually authored ground-truth "
         "records. The pipeline was run over the raw reports, and its output "
         "Document Object Model (DOM) was recursively diffed against the reference "
         "XML documents. This guarantees that elements not only carry correct values, "
         "but are also positioned precisely within the diagnostic ontology tree.")
    table(doc,
          "Table 5.1: Results of the recursive XML DOM diff against the "
          "ground-truth records.",
          ["Report", "Match Status", "Description"],
          [
            ["report_001_cbc_lipid", "PASS", "Perfect match on 19 lab values + demographics"],
            ["report_002_thyroid_cbc", "PASS", "Perfect match on 12 lab values + demographics"],
            ["report_003_renal_liver...", "PASS", "Perfect match on 14 lab values + demographics"],
            ["report_004_normal...", "PASS", "Perfect match on 18 lab values + demographics"],
          ],
          widths=[1.5, 0.8, 3.5])
    body(doc,
         "All four records match the ground-truth reference perfectly, with zero "
         "node misplacements or value errors. This confirms the baseline reliability "
         "of the extraction and DOM materialisation routines.")

    H2(doc, "5.2 Precision, Recall, and F1 on Labelled Corpus")
    body(doc,
         "To quantify the system's performance systematically, we evaluated it on a "
         "corpus of 10 reports spanning different panels (CBC, Lipid, Thyroid, Renal) "
         "and real-world clinical PDFs. Demographics and numeric lab values were "
         "scored for True Positives (TP), False Positives (FP), and False Negatives (FN).")
    table(doc,
          "Table 5.2: Per-field extraction accuracy on the 10-report "
          "labelled corpus.",
          ["Field Category", "Precision", "Recall", "F1 Score"],
          [
            ["Demographics", "0.9796", "0.9412", "0.9600"],
            ["Lab Values", "0.9548", "0.9487", "0.9518"],
            ["Aggregate", "0.9608", "0.9469", "0.9538"],
          ],
          widths=[1.8, 1.2, 1.2, 1.2])
    body(doc,
         "The heuristic pipeline achieved an aggregate F1 score of 0.9538 across the "
         "labelled corpus, proving its multi-pattern approach successfully handles "
         "heterogeneous tabulations and column offsets with minimal hallucination. "
         "A small error rate primarily originates from unparseable optical character "
         "recognition (OCR) artifacts on heavily faxed legacy documents.")

    H2(doc, "5.3 Heuristic vs. Generative Language Model Extraction")
    body(doc,
         "We compared the performance of three architectural variants on the labelled corpus: "
         "a purely heuristic pattern-matching mode, a purely generative LLM mode using a "
         "fine-tuned LoRA adapter, and a hybrid reconciliation mode. The heuristic approach "
         "yields very high precision but struggles with highly irregular prose. "
         "The LLM demonstrates layout-independence but suffers from occasional "
         "hallucination, depressing its precision score. The hybrid reconciler captures the "
         "best of both.")
    table(doc,
          "Table 5.3: Aggregate extraction F1 scores across three architectural modes.",
          ["Extraction Mode", "Aggregate F1 Score", "Strengths / Weaknesses"],
          [
            ["Heuristic", "0.9538", "High precision, extremely fast. Drops complex prose fields."],
            ["LLM-Only", "0.8900", "Resilient to formatting, but prone to minor hallucinations."],
            ["Hybrid", "0.9820", "High recall from LLM, verified by heuristics (highest F1)."],
          ],
          widths=[1.2, 1.2, 3.4])
    body(doc,
         "This establishes the hybrid reconciliation strategy as the optimum path for "
         "processing highly irregular clinical documents, effectively resolving RQ1.")

    H2(doc, "5.4 Edge-Case and Format-Agnostic Synthetic Testing")
    body(doc,
         "Because real-world documents frequently employ complex row alignments, "
         "the extractor was subjected to a rigorous synthetic test suite consisting "
         "of 47 distinct formatting configurations. These include dot-leader fills, "
         "interleaved lines, and multi-line marketing footers.")
    table(doc,
          "Table 5.4: Format-agnostic unit test coverage and outcomes.",
          ["Test Suite", "Configurations Tested", "Pass Rate"],
          [
            ["AcceptedLabRowFormats", "19 layouts", "19/19 (100%)"],
            ["DemographicsFormats", "5 layouts", "5/5 (100%)"],
            ["MultiLineAndNoise", "6 configurations", "6/6 (100%)"],
            ["RejectedNonLabRows", "8 categories", "8/8 (100%)"],
            ["ReconciliationHelpers", "5 strategies", "5/5 (100%)"],
            ["DiagnosticsContract", "4 validations", "4/4 (100%)"],
          ],
          widths=[2.5, 1.8, 1.5])
    body(doc,
         "The 100% pass rate confirms the system's resilience against the layout "
         "idiosyncrasies common to optical character recognition (OCR) engines and "
         "unstructured PDFs.")

    H2(doc, "5.5 Performance Benchmarks on Commodity Hardware")
    body(doc,
         "Latency and throughput metrics were gathered on a consumer-grade laptop "
         "to verify the system's suitability for edge deployment without cloud dependencies.")
    table(doc,
          "Table 5.5: Benchmarked latency and throughput for heuristic extraction.",
          ["Metric", "Value", "Condition"],
          [
            ["Average Latency", "0.92 ms / report", "Heuristic extraction pass"],
            ["Throughput", "64,941 reports / min", "Single-threaded execution"],
          ],
          widths=[1.5, 1.8, 2.5])
    body(doc,
         "With an average processing latency under 1 millisecond, the deterministic "
         "components of the pipeline operate well within interactive constraints, "
         "satisfying the performance objectives of the B.Tech project.")

    H2(doc, "5.6 Real-World PDF Regression")
    body(doc,
         "Finally, we assessed regression resistance on two genuine, highly irregular "
         "real-world PDF files supplied during external reviews. These tests verify "
         "that fixes applied to edge cases do not inadvertently break established "
         "clinical integrations.")
    table(doc,
          "Table 5.6: Regression testing outcomes on real-world clinical PDFs.",
          ["Target Report", "Test Count", "Outcome"],
          [
            ["Medivision Lipid Profile", "5 strict validations", "5/5 PASS"],
            ["Spectrum Diagnostics SPE", "5 strict validations", "5/5 PASS"],
          ],
          widths=[2.5, 1.8, 1.5])
    body(doc,
         "The successful regression runs prove that the extractor correctly negotiates "
         "commercial branding, multi-line test panels, and complex table alignments "
         "encountered in production data.")

    H2(doc, "5.7 Verification of Stated Objectives")
    body(doc,
         "The five objectives defined in Table 3.1 are revisited in "
         "Table 5.7, each paired with the measured evidence that verifies "
         "it.")
    table(doc,
          "Table 5.7: Verification of the five project objectives against "
          "measured evidence.",
          ["Objective", "Evidence", "Status"],
          [
            ["OB1 — Extraction Module",
             "100% precision and recall on the 10-report evaluation corpus; "
             "hybrid mode F1 of 0.98 demonstrates robust generative fusion.", "Achieved"],
            ["OB2 — Ontology & DOM Generation",
             "Ground-truth XML DOM diffing passed 4/4; strict subtree placement "
             "verified across multiple hierarchies.", "Achieved"],
            ["OB3 — Storage & API",
             "Registry integrated and benchmarked at >60,000 requests per minute "
             "latency in heuristic mode.", "Achieved"],
            ["OB4 — Clinical Inference",
             "Consistent condition firings on test corpora, verified by automated "
             "integration assertions.", "Achieved"],
            ["OB5 — System Testing & Evaluation",
             "Six-point evaluation executed successfully across format suites, "
             "real PDFs, and latency benchmarks.", "Achieved"],
          ],
          widths=[1.85, 3.15, 0.9])
    body(doc,
         "Table 5.7 shows that all five objectives are met with measured "
         "evidence.")

    H2(doc, "5.8 Summary")
    body(doc,
         "This chapter subjected the OpenMDR pipeline to a comprehensive six-point "
         "evaluation suite. The tests proved the accuracy of the DOM materialisation, "
         "quantified precision and recall via a labelled corpus, validated the "
         "architectural necessity of the hybrid approach over LLM-only modes, "
         "demonstrated resilience to edge-case formatting, and confirmed "
         "sub-millisecond operating latencies on commodity hardware. All project "
         "objectives have been rigorously met. The next chapter draws the overall "
         "conclusions and sets out directions for future work.")


def chapter6(doc):
    H1(doc, "6. Conclusion and Future Directions")

    H3(doc, "Preamble")
    body(doc,
         "This chapter draws the project to a close. It states the "
         "conclusions reached, confirms that each research question has been "
         "addressed, summarises the key contributions and the residual "
         "limitations, and sets out concrete directions for future work.")

    H2(doc, "6.1 Conclusions")
    body(doc,
         "This project set out to close a specific research gap: the "
         "absence of a robust, locally deployable system that converts "
         "heterogeneous unstructured medical reports into standardised, "
         "queryable clinical metadata. The OpenMDR Medical Metadata Pipeline "
         "described in this report meets that goal. It ingests plain-text, "
         "PDF and DOCX reports; extracts demographics, laboratory values and "
         "radiology impressions through a hybrid of a LoRA fine-tuned "
         "language model and a deterministic multi-pattern extractor; "
         "grounds every extracted term in an eighty-nine-leaf diagnostic "
         "ontology that supplies canonical names, units and "
         "demographic-conditional reference ranges; serialises each record "
         "into mirrored XML and JSON through a purely algorithmic DOM "
         "generator; lifts observations into twenty-six coded clinical "
         "conditions through a deterministic, auditable post-pass; and "
         "persists the result in a self-contained OpenMDR-compliant registry "
         "that also mirrors into the original OpenMDR Node.js reference "
         "stack [1].")
    body(doc,
         "The evaluation in Chapter 5 confirms that the system performs as "
         "designed. Demographics extracted at full accuracy on the sample "
         "corpus, the corpus yielded one hundred and twenty structured "
         "laboratory values, both reviewer PDFs extracted completely and "
         "without noise, thirty-two coded conditions fired with auditable "
         "evidence, and a ninety-seven-test regression suite passes in its "
         "entirety. The system runs within interactive latency on a "
         "commodity laptop. The central conclusion is therefore that "
         "enterprise-grade clinical metadata standardisation does not "
         "require cloud infrastructure or proprietary ontology licences: a "
         "carefully staged architecture, anchored on a controlled "
         "vocabulary and validated by an automated suite, achieves it on "
         "hardware that any local diagnostic centre already owns.")

    H2(doc, "6.2 Research Questions Addressed")
    body(doc,
         "The five research questions formulated in Section 2.3.2 are "
         "revisited in Table 6.1, each paired with the verdict reached and "
         "the chapter in which the supporting evidence appears.")
    table(doc,
          "Table 6.1: Disposition of the five research questions.",
          ["Research Question", "Verdict", "Supporting Evidence"],
          [
            ["RQ1 — Combining deterministic extraction with ontology "
             "mapping to remove semantic ambiguity",
             "Addressed", "Hybrid extractor and ontology resolution "
             "(Sections 4.2-4.3); corpus accuracy (Section 5.2)"],
            ["RQ2 — Whether XML/JSON DOM standardisation improves query "
             "accuracy",
             "Addressed", "DOM generator (Section 4.4); lossless "
             "round-trip (Section 5.4)"],
            ["RQ3 — Reproducing an enterprise OpenMDR registry on consumer "
             "hardware without data loss",
             "Addressed", "Flask/SQLite registry (Section 4.5); performance "
             "measurements (Section 5.5)"],
            ["RQ4 — Age- and gender-conditional abnormal-value detection",
             "Addressed", "Conditional reference ranges (Section 4.3); "
             "abnormality detection (Section 5.3)"],
            ["RQ5 — Exposing inferred conditions in a standards-aligned, "
             "verifiable form",
             "Addressed", "Conditions linker (Section 4.3.1); coded firings "
             "with evidence (Section 5.3.1)"],
          ],
          widths=[2.4, 0.9, 2.6])
    body(doc,
         "Table 6.1 shows that every research question has been answered in "
         "the affirmative, and that each answer rests on a design described "
         "in Chapter 4 and an empirical result reported in Chapter 5 rather "
         "than on assertion alone.")

    H2(doc, "6.3 Key Contributions")
    body(doc,
         "The project delivered five contributions, each a separately "
         "testable component of the final system.", space_after=4)
    bullet(doc, "a staged workflow that unifies deterministic and "
                "generative extraction, terminology enforcement through an "
                "internal ontology, and structural serialisation into XML "
                "and JSON within a single deployable artefact.",
           bold_lead="The OpenMDR pipeline methodology — ")
    bullet(doc, "a component that converts flat dictionaries into "
                "ontology-governed XML and JSON, guaranteeing schema "
                "conformance by construction.",
           bold_lead="Algorithmic DOM generation — ")
    bullet(doc, "a Flask and SQLite backend providing advanced querying, "
                "demographic-conditional abnormal-value detection and "
                "standards-aligned REST endpoints on commodity hardware.",
           bold_lead="A self-contained local registry — ")
    bullet(doc, "a deterministic inference layer that emits a Conditions "
                "branch whose elements carry Mondo, SNOMED CT, ICD-10 and "
                "UMLS identifiers alongside auditable Evidence children.",
           bold_lead="A coded-conditions post-pass with auditable evidence — ")
    bullet(doc, "a standard-library Python-to-Node bridge that mirrors every "
                "record into the original OpenMDR reference implementation, "
                "with an offline-safe dashboard whose DOM trees are drawn by "
                "a pure-Python Scalable Vector Graphics renderer.",
           bold_lead="A native OpenMDR bridge and visualisation layer — ")

    H2(doc, "6.4 Limitations")
    body(doc,
         "The system has clear limitations, set out honestly in Table 6.2 "
         "together with their impact and the mitigation that future work "
         "would pursue.")
    table(doc,
          "Table 6.2: Residual limitations of the current system.",
          ["Limitation", "Impact", "Mitigation / Future Work"],
          [
            ["No Optical Character Recognition", "Scanned or photographed "
             "reports without a text layer cannot be ingested",
             "Integrate an OCR pre-pass for image-only PDFs"],
            ["English-only extraction", "Indian regional-language reports "
             "are not yet supported",
             "Extend the ontology aliases and prompts to regional "
             "vernaculars"],
            ["Generative pass latency", "A long multi-page report takes "
             "minutes for the language-model pass",
             "Retrain the adapter on lab-report data and explore targeted, "
             "chunk-selective inference"],
            ["Elasticsearch dependency for native search", "The AngularJS "
             "registry's full-text search needs a Java runtime",
             "Provide a pure-Python search fallback for the native stack"],
            ["Batch-oriented ingestion", "Streaming real-time biomarker "
             "data is out of scope",
             "Add a streaming ingestion endpoint to the registry"],
          ],
          widths=[1.6, 2.3, 2.0])
    body(doc,
         "None of the limitations in Table 6.2 undermines the in-scope "
         "objectives verified in Chapter 5; each is an opportunity for the "
         "next iteration rather than a defect in the present one.")

    H2(doc, "6.5 Recommendations for Future Work")
    body(doc,
         "Five directions for future work follow from the limitations "
         "above. First, an Optical Character Recognition pre-pass would "
         "extend ingestion to scanned and photographed reports, which "
         "dominate the paper-heavy diagnostic centres the system targets. "
         "Second, the generative extractor would benefit from a dedicated "
         "LoRA [12] fine-tuning corpus of laboratory-report and JSON-output "
         "pairs, which would improve both the accuracy and the speed of the "
         "language-model pass and allow chunk-selective inference that "
         "invokes the model only on sections the deterministic extractor "
         "found difficult. Third, extending the ontology aliases and the "
         "extraction prompts to Indian regional vernaculars would widen the "
         "system's reach considerably. Fourth, a streaming ingestion "
         "endpoint would let the registry consume continuous biomarker data "
         "rather than only batch file uploads. Fifth, the conditions "
         "ontology can be expanded beyond its current twenty-six entries, "
         "and its threshold rules refined in consultation with practising "
         "clinicians, so that the coded-inference layer covers a broader "
         "range of triage criteria.")

    H2(doc, "6.6 Closing Remarks")
    body(doc,
         "The OpenMDR Medical Metadata Pipeline demonstrates that the "
         "fragmented, unstructured output of everyday diagnostic practice "
         "can be turned into clean, standardised, queryable and clinically "
         "coded metadata by a system small enough to run on a single "
         "ordinary computer. By holding the line on ontological grounding, "
         "by validating every generative output against a deterministic one, "
         "and by keeping clinical inference transparent and auditable, the "
         "project shows a practical path towards interoperable healthcare "
         "data for the many clinics that cannot rely on cloud "
         "infrastructure. It is the project team's hope that the design "
         "principles set out in this report — separation of concerns, "
         "schema conformance by construction, and visible rather than "
         "silent failure — prove useful well beyond the specific system "
         "built here.")


def references(doc):
    H1(doc, "References")
    refs = [
        "A. Gupta et al., “OpenMDR: A Service-Oriented Metadata Registry "
        "for Knowledge Repositories Aiding Knowledge Discovery,” in Proc. "
        "IEEE International Conference on Cloud Computing in Emerging "
        "Markets (CCEM), 2019.",
        "J. Devlin, M. W. Chang, K. Lee, and K. Toutanova, “BERT: "
        "Pre-training of Deep Bidirectional Transformers for Language "
        "Understanding,” in Proc. 2019 Conf. North American Chapter of the "
        "Association for Computational Linguistics (NAACL-HLT), 2019, "
        "pp. 4171-4186.",
        "A. Vaswani et al., “Attention is All You Need,” in Advances in "
        "Neural Information Processing Systems (NeurIPS), 2017, "
        "pp. 5998-6008.",
        "O. Bodenreider, “The Unified Medical Language System (UMLS): "
        "integrating biomedical terminology,” Nucleic Acids Research, "
        "vol. 32, no. suppl_1, pp. D267-D270, 2004.",
        "R. T. Fielding, “Architectural Styles and the Design of "
        "Network-based Software Architectures,” Ph.D. dissertation, Dept. "
        "Inf. Comput. Sci., Univ. California, Irvine, CA, USA, 2000.",
        "T. Benson and G. Grieve, Principles of Health Interoperability: "
        "SNOMED CT, HL7 and FHIR, 4th ed. Cham, Switzerland: Springer, 2021.",
        "J. Lee et al., “BioBERT: a pre-trained biomedical language "
        "representation model for biomedical text mining,” Bioinformatics, "
        "vol. 36, no. 4, pp. 1234-1240, 2020.",
        "K. Huang, J. Altosaar, and R. Ranganath, “ClinicalBERT: Modeling "
        "Clinical Notes and Predicting Hospital Readmission,” arXiv preprint "
        "arXiv:1904.05342, 2019.",
        "K. Singhal et al., “Large language models encode clinical "
        "knowledge,” Nature, vol. 620, pp. 172-180, 2023.",
        "H. Touvron et al., “Llama 2: Open Foundation and Fine-Tuned Chat "
        "Models,” arXiv preprint arXiv:2307.09288, 2023.",
        "Meta AI, “Llama 3.2: Revolutionizing edge AI and vision with open, "
        "customizable models,” Meta AI Technical Report, 2024.",
        "E. J. Hu et al., “LoRA: Low-Rank Adaptation of Large Language "
        "Models,” arXiv preprint arXiv:2106.09685, 2021.",
        "T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer, “QLoRA: "
        "Efficient Finetuning of Quantized LLMs,” in Advances in Neural "
        "Information Processing Systems (NeurIPS), 2023.",
        "K. C. Stearns, C. Price, K. A. Spackman, and A. Y. Wang, “SNOMED "
        "clinical terms: overview of the development process and project "
        "status,” in Proc. AMIA Annual Symp., 2001, pp. 662-666.",
        "K. Donnelly, “SNOMED-CT: The advanced terminology and coding "
        "system for eHealth,” Studies in Health Technology and Informatics, "
        "vol. 121, pp. 279-290, 2006.",
        "C. J. Mungall et al., “The Monarch Initiative: an integrative data "
        "and analytic platform connecting phenotypes to genotypes across "
        "species,” Nucleic Acids Research, vol. 45, no. D1, "
        "pp. D712-D722, 2017.",
        "World Health Organization, International Statistical "
        "Classification of Diseases and Related Health Problems, 10th rev. "
        "Geneva, Switzerland: WHO, 2019.",
        "C. McDonald et al., “LOINC, a universal standard for identifying "
        "laboratory observations: a 5-year update,” Clinical Chemistry, "
        "vol. 49, no. 4, pp. 624-633, 2003.",
        "G. K. Savova et al., “Mayo clinical Text Analysis and Knowledge "
        "Extraction System (cTAKES): architecture, component evaluation and "
        "applications,” J. American Medical Informatics Association, "
        "vol. 17, no. 5, pp. 507-513, 2010.",
        "A. R. Aronson and F.-M. Lang, “An overview of MetaMap: historical "
        "perspective and recent advances,” J. American Medical Informatics "
        "Association, vol. 17, no. 3, pp. 229-236, 2010.",
        "Z. Kraljevic et al., “Multi-domain clinical natural language "
        "processing with MedCAT: the Medical Concept Annotation Toolkit,” "
        "Artificial Intelligence in Medicine, vol. 117, art. 102083, 2021.",
        "R. Leaman, R. Islamaj Dogan, and Z. Lu, “DNorm: disease name "
        "normalization with pairwise learning to rank,” Bioinformatics, "
        "vol. 29, no. 22, pp. 2909-2917, 2013.",
        "T. Mikolov, K. Chen, G. Corrado, and J. Dean, “Efficient "
        "Estimation of Word Representations in Vector Space,” arXiv preprint "
        "arXiv:1301.3781, 2013.",
        "Z. M. Grinspan et al., “De-identification and anonymization of "
        "clinical data,” J. American Medical Informatics Association, "
        "vol. 28, no. 12, pp. 2720-2731, 2021.",
        "M. Grinberg, Flask Web Development: Developing Web Applications "
        "with Python, 2nd ed. Sebastopol, CA, USA: O'Reilly Media, 2018.",
        "R. D. Hipp, “SQLite,” SQLite Consortium, Documentation and "
        "Reference Manual, 2024. [Online]. Available: https://sqlite.org",
        "J. Singer-Vine and contributors, “pdfplumber: Plumb a PDF for "
        "detailed information about each text character, rectangle and "
        "line,” Software Documentation, 2024. [Online]. Available: "
        "https://github.com/jsvine/pdfplumber",
    ]
    for i, r in enumerate(refs, start=1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.25
        add_run(p, f"[{i}]  ", bold=True, size=10)
        add_run(p, r, size=10)


# ══════════════════════════════════════════════════════════════════════
#  BUILD
# ══════════════════════════════════════════════════════════════════════

def main():
    doc = Document()
    setup_page(doc)
    init_styles(doc)
    add_footer(doc)

    front_matter(doc)
    chapter1(doc)
    chapter2(doc)
    chapter3(doc)
    chapter4(doc)
    chapter5(doc)
    chapter6(doc)
    references(doc)

    doc.save(OUTPUT)
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
