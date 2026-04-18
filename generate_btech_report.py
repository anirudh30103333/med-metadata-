"""
Generates a RUAS FET B.Tech Project Report template (.docx) pre-filled for the
OpenMDR Medical Metadata Pipeline project.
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
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

PROJECT_TITLE = (
    "A Study on Automated Digitisation and Standardisation of Unstructured "
    "Medical Laboratory Reports using the OpenMDR Pipeline"
)
DEPARTMENT = "Computer Science & Engineering"
COURSE_CODE = "CSP402A"
MONTH_YEAR = "June - 2025"
SUPERVISOR = "<Name of the Supervisor>"
SUPERVISOR_DESIGNATION = "<Designation>"
HOD = "Dr Rinki Sharma"
DEAN = "Dr. Sarat Kumar Maharana"
VC = "Prof. Kuldeep Kumar Raina"
FONT = "Calibri"
OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "BTech_Report_Template_OpenMDR.docx")


# ---------- XML helpers ----------
def _shd(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def _set_lang_en_gb(doc):
    styles_el = doc.styles.element
    rpr_default = styles_el.find(qn("w:docDefaults")).find(qn("w:rPrDefault"))
    rpr = rpr_default.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpr_default.append(rpr)
    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr.append(lang)
    lang.set(qn("w:val"), "en-GB")


def _add_bottom_border(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "000000")
    pBdr.append(bottom)
    pPr.append(pBdr)


# ---------- Paragraph helpers ----------
def add_run(paragraph, text, *, bold=False, italic=False, size=12,
            font=FONT, color=None):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.name = font
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), font)
    rfonts.set(qn("w:hAnsi"), font)
    rfonts.set(qn("w:cs"), font)
    if color is not None:
        run.font.color.rgb = color
    return run


def add_para(doc, text="", *, size=12, bold=False, italic=False,
             align=None, space_after=6):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        add_run(p, text, bold=bold, italic=italic, size=size)
    return p


def add_heading1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_run(p, text, bold=True, size=16)
    _add_bottom_border(p)
    p.paragraph_format.space_after = Pt(12)
    return p


def add_heading2(doc, text):
    p = doc.add_paragraph()
    add_run(p, text, bold=True, size=12)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    return p


def add_bullet(doc, text, size=12):
    p = doc.add_paragraph(style="List Bullet")
    add_run(p, text, size=size)
    return p


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------- Section setup ----------
def setup_margins(doc):
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.right_margin = Inches(1)
        section.left_margin = Inches(1.25)


def set_default_font(doc):
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(12)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), FONT)
    rfonts.set(qn("w:hAnsi"), FONT)
    rfonts.set(qn("w:cs"), FONT)


def add_footer(doc):
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_run(p, "OpenMDR Medical Metadata Pipeline", italic=True, size=10)
    tab = OxmlElement("w:tab")
    p._p.find(qn("w:r")).append(tab)
    run = p.add_run("\t")
    add_run(p, "Page ", size=10)

    # PAGE field
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    p._p.append(fld)


# ---------- TOC field ----------
def add_toc_field(doc, instr):
    p = doc.add_paragraph()
    run = p.add_run()
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = instr
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Right-click and select 'Update Field' in Word to populate."
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(placeholder)
    run._r.append(fldChar3)
    return p


# ---------- Build document ----------
doc = Document()
setup_margins(doc)
set_default_font(doc)
_set_lang_en_gb(doc)
add_footer(doc)

# ===== 1. TITLE PAGE =====
for _ in range(2):
    doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, PROJECT_TITLE, bold=True, italic=True, size=20,
        color=RGBColor(0xC0, 0x00, 0x00))

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "B.Tech.", bold=True, size=16)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "Project Work in", size=16)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, f"Department of {DEPARTMENT}", bold=True, size=16)

doc.add_paragraph()

add_para(doc, "Submitted By:", bold=True, size=12)

tbl = doc.add_table(rows=6, cols=3)
tbl.style = "Table Grid"
hdr = tbl.rows[0].cells
hdr[0].text = ""
hdr[1].text = ""
hdr[2].text = ""
for r, c in zip(hdr, ("Student Name", "Reg. No.", "Course Code")):
    r.paragraphs[0].clear()
    add_run(r.paragraphs[0], c, bold=True, size=12)
for i in range(1, 6):
    row = tbl.rows[i].cells
    row[0].text = f"<Student Name {i}>"
    row[1].text = "<XXXXXXXXXX>"
    row[2].text = COURSE_CODE

doc.add_paragraph()
add_para(doc, f"Supervisor: {SUPERVISOR}", bold=True, size=12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, MONTH_YEAR, bold=True, size=14, color=RGBColor(0xC0, 0x00, 0x00))

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "FACULTY OF ENGINEERING AND TECHNOLOGY", bold=True, size=12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "M. S. RAMAIAH UNIVERSITY OF APPLIED SCIENCES", bold=True, size=12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "Bengaluru - 560 054", bold=True, size=12)

page_break(doc)

# ===== 2. CERTIFICATE =====
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "FACULTY OF ENGINEERING AND TECHNOLOGY", bold=True, size=14)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "Certificate", bold=True, italic=True, size=16)
doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
add_run(p, "This is to certify that the Project Work titled ", italic=True,
        size=12)
add_run(p, f"\u201c{PROJECT_TITLE}\u201d", italic=True, bold=True, size=12)
add_run(
    p,
    " is a bonafide record of the work carried out by Mr./Ms. <Student 1>, "
    "Reg. No. <XXXXXXXX>, Mr./Ms. <Student 2>, Reg. No. <XXXXXXXX>, "
    "Mr./Ms. <Student 3>, Reg. No. <XXXXXXXX>, Mr./Ms. <Student 4>, "
    "Reg. No. <XXXXXXXX> in partial fulfilment of requirements for the "
    f"award of B.Tech Degree of M. S. Ramaiah University of Applied Sciences "
    f"in the Department of {DEPARTMENT}.",
    italic=True, size=12,
)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, MONTH_YEAR, bold=True, size=12)

for _ in range(3):
    doc.add_paragraph()

sig = doc.add_table(rows=2, cols=3)
sig.autofit = True
cells = sig.rows[0].cells
add_run(cells[0].paragraphs[0], SUPERVISOR, bold=True, size=12)
add_run(cells[1].paragraphs[0], HOD, bold=True, size=12)
add_run(cells[2].paragraphs[0], DEAN, bold=True, size=12)
cells = sig.rows[1].cells
add_run(cells[0].paragraphs[0], SUPERVISOR_DESIGNATION, size=11)
add_run(cells[1].paragraphs[0],
        f"HoD, Department of {DEPARTMENT}, FET", size=11)
add_run(cells[2].paragraphs[0], "Dean, FET", size=11)

page_break(doc)

# ===== 3. DECLARATION =====
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "Declaration", bold=True, size=16)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, PROJECT_TITLE, italic=True, bold=True, size=14,
        color=RGBColor(0xC0, 0x00, 0x00))

doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
add_run(
    p,
    "The project work is submitted in partial fulfilment of academic "
    "requirements for the B.Tech Degree of M. S. Ramaiah University of "
    f"Applied Sciences in the Department of {DEPARTMENT}. This project work "
    "is a result of our own work and is in conformance to the guidelines on "
    "plagiarism as laid out in the University Student Handbook. All sections "
    "of the text and results, which have been obtained from other sources are "
    "fully referenced. We understand that cheating and plagiarism constitute "
    "a breach of University regulations, hence this project report has been "
    "passed through plagiarism check and the report has been submitted to the "
    "supervisor.",
    size=12,
)

doc.add_paragraph()
add_para(doc, "Date: <DD Month YYYY>", bold=True)

decl = doc.add_table(rows=6, cols=4)
decl.style = "Table Grid"
headers = ("Sl. No.", "Reg. No.", "Student Name", "Signature")
for c, h in zip(decl.rows[0].cells, headers):
    c.paragraphs[0].clear()
    add_run(c.paragraphs[0], h, bold=True, size=12)
for i in range(1, 6):
    decl.rows[i].cells[0].text = str(i)

page_break(doc)

# ===== 4. ACKNOWLEDGEMENTS =====
add_heading1(doc, "Acknowledgements")

ack_paras = [
    "We take this opportunity to express our sincere gratitude and "
    "appreciation to Ramaiah University of Applied Sciences, Bengaluru for "
    "providing us an opportunity to carry out our group project work.",

    f"It brings a sense of privilege to associate this work with {SUPERVISOR} "
    f"({SUPERVISOR_DESIGNATION}). Working under their guidance has been a "
    "precious opportunity. We are immensely grateful for their vigilant "
    "supervision, constant encouragement, inspiring ideas, constructive "
    "criticism, and timely expertise, which are reflected in the final "
    "outcomes of this work.",

    f"We are grateful to the University and thank {HOD}, HoD of the "
    f"Department of {DEPARTMENT}, for providing us with this opportunity, "
    "guidance, and encouragement throughout.",

    f"We would like to earnestly thank {DEAN}, the Dean, FET, for "
    "facilitating academic excellence in the college that helped in "
    "completing this project.",

    f"We would like to earnestly thank {VC}, the Vice Chancellor, for "
    "facilitating academic excellence in the college that helped in "
    "completing this project.",

    "We are thankful to the management of Ramaiah University of Applied "
    "Sciences for providing all the facilities and resources for the "
    "successful completion of the course.",

    "Finally, we thank our parents, friends and all our well-wishers who "
    "have supported us in this endeavour. The values of dedication, "
    "discipline, work ethics and patience that we have imbibed here will "
    "always remain the guiding force throughout our lives.",
]
for t in ack_paras:
    add_para(doc, t, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

page_break(doc)

# ===== 5. ABSTRACT =====
add_heading1(doc, "Abstract")

abstract = [
    "This project presents the OpenMDR Medical Metadata Pipeline, an end-to-end "
    "system for digitising and standardising unstructured medical laboratory "
    "reports using Natural Language Processing, medical ontology mapping and "
    "Document Object Model generation. The motivation stems from the stark gap "
    "between rapid advances in clinical NLP and the limited availability of "
    "lightweight, ontology-grounded systems deployable at local diagnostic "
    "centres, where report formats remain fragmented and heavily reliant on "
    "local jargon and abbreviations.",

    "The scope covers demographics, complete blood count, lipid panels and "
    "radiology impressions. The methodology combines deterministic "
    "regular-expression extraction with generative LLM-based parsing, "
    "anchored by an internal medical ontology that mimics SNOMED CT and LOINC "
    "semantics. Extracted entities are serialised into XML and JSON through an "
    "algorithmic DOM generator, and then persisted to an OpenMDR-compliant "
    "RESTful registry built on Python Flask and SQLite so that the pipeline "
    "runs on commodity hardware.",

    "Results demonstrate reliable extraction across heterogeneous report "
    "layouts, accurate ontology-driven abnormal value detection using "
    "age- and gender-conditional reference ranges, and stable "
    "round-trip storage and retrieval through the OpenMDR Server. The work "
    "concludes that decoupling extraction from a standardised local registry "
    "yields an organised, reproducible and resource-efficient route to "
    "clinical data interoperability for under-resourced medical centres.",
]
for p_text in abstract:
    add_para(doc, p_text, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

page_break(doc)

# ===== 6. TABLE OF CONTENTS =====
add_heading1(doc, "Table of Contents")
add_toc_field(doc, 'TOC \\o "1-3" \\h \\z \\u')
page_break(doc)

# ===== 7. LIST OF TABLES =====
add_heading1(doc, "List of Tables")
add_toc_field(doc, 'TOC \\h \\z \\c "Table"')
page_break(doc)

# ===== 8. LIST OF FIGURES =====
add_heading1(doc, "List of Figures")
add_toc_field(doc, 'TOC \\h \\z \\c "Figure"')
page_break(doc)

# ===== 9. NOMENCLATURE =====
add_heading1(doc, "Nomenclature")
nom = doc.add_table(rows=5, cols=2)
nom.style = "Table Grid"
entries = [
    ("N", "Number of reports processed"),
    ("T", "Extraction time (s)"),
    ("P", "Precision of ontology mapping"),
    ("R", "Recall of ontology mapping"),
    ("F1", "Harmonic mean of Precision and Recall"),
]
for row, (sym, desc) in zip(nom.rows, entries):
    row.cells[0].text = sym
    row.cells[1].text = desc
page_break(doc)

# ===== 10. ABBREVIATIONS =====
add_heading1(doc, "Abbreviations and Acronyms")
abbr = [
    ("API", "Application Programming Interface"),
    ("CBC", "Complete Blood Count"),
    ("DOM", "Document Object Model"),
    ("FET", "Faculty of Engineering and Technology"),
    ("HoD", "Head of Department"),
    ("JSON", "JavaScript Object Notation"),
    ("LLM", "Large Language Model"),
    ("LOINC", "Logical Observation Identifiers Names and Codes"),
    ("MDR", "Metadata Registry"),
    ("NLP", "Natural Language Processing"),
    ("REST", "Representational State Transfer"),
    ("RUAS", "Ramaiah University of Applied Sciences"),
    ("SNOMED CT", "Systematised Nomenclature of Medicine - Clinical Terms"),
    ("SQL", "Structured Query Language"),
    ("XML", "Extensible Markup Language"),
]
ab = doc.add_table(rows=len(abbr), cols=2)
ab.style = "Table Grid"
for row, (k, v) in zip(ab.rows, abbr):
    row.cells[0].text = k
    row.cells[1].text = v
page_break(doc)

# ===== CHAPTER 1 =====
add_heading1(doc, "1. Introduction")
add_heading2(doc, "Preamble")
add_para(doc,
         "This chapter outlines the most recent studies involving the use of "
         "Artificial Intelligence (AI) and Natural Language Processing (NLP) "
         "applications in the healthcare setting, especially concerning the "
         "digitisation and standardisation of patient data. It previews a "
         "strong research gap: the lack of robust, localised and easily "
         "deployable systems for standardising unstructured medical "
         "laboratory reports into organised data registries.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "1.1 Introduction")
add_para(doc,
         "The healthcare industry is undergoing fierce growth in the scope "
         "of digitalisation, thus creating a wide array of new approaches to "
         "solving complicated problems in data management. There is still a "
         "very large gap between the rapid advancements in Natural Language "
         "Processing and the practical implementations of these technologies "
         "by local diagnostic centres and hospitals. The centre of attention "
         "for modern digital healthcare revolves around interoperability - "
         "the ability for different systems to effortlessly share and "
         "understand patient records. However, a vast majority of diagnostic "
         "reports are generated as unstructured text or varying formats, "
         "heavily reliant on local jargon, abbreviations and informal "
         "structures.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "This project explores the combination of NLP extraction techniques "
         "(both deterministic and generative), Medical Ontology mapping and "
         "Document Object Model (DOM) generation to digitise these records. "
         "The purpose is to come up with an end-to-end pipeline, named the "
         "OpenMDR Medical Metadata Pipeline, which can help clinicians and "
         "researchers instantly acquire organised knowledge about patient "
         "populations. The project introduces a multi-tiered architectural "
         "framework spanning extraction, algorithmic standardisation and "
         "persistent RESTful storage using an OpenMDR-compliant server.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "1.2 Scope")
add_para(doc,
         "The key objective of the project is to use software engineering "
         "and AI to help medical practitioners easily query and flag patient "
         "records. In order to prevent misdiagnosis or data loss, the "
         "project uses strict ontological safeguards, meaning the extraction "
         "of medical text is strictly grounded in a verifiable medical "
         "dictionary.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The system equips clinics with the ability to process unstructured "
         "demographic information, Complete Blood Count (CBC) profiles, "
         "lipid panels and qualitative radiology impressions such as X-ray, "
         "ultrasound and MRI narrative reports. Radiology dictations in "
         "particular tend to be free-form prose dense with hedging "
         "language, anatomical references and modality-specific jargon; "
         "bringing these under the same ontological umbrella as "
         "quantitative haematology results is central to the scope of this "
         "investigation. A test was made to establish the ability of "
         "commodity hardware to rapidly parse such textual documents and "
         "convert them to XML and JSON structures. The researchers found "
         "the most promising direction to be the decoupling of data "
         "extraction from the actual storage registry, leading to the "
         "development of a standalone OpenMDR Server.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The work also examines the efficacy of automated abnormal value "
         "detection. The goal is to see whether an interconnected ontology "
         "can automatically recognise when a quantitative test result "
         "(such as haemoglobin) falls outside healthy parameters securely "
         "defined by age and gender requirements, and whether qualitative "
         "radiology findings containing impression keywords (for example "
         "\u201cnodule\u201d, \u201copacity\u201d or "
         "\u201chypoechoic lesion\u201d) can be flagged for clinician "
         "review through the same ontology-driven pipeline.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Figure 1.1 depicts the high-level OpenMDR data flow: raw report "
         "text - spanning haematology panels, lipid profiles and radiology "
         "impressions - is first passed to the Extractor, which forwards "
         "the parsed tokens to the Ontology Mapper; the mapped entities "
         "are then serialised by the DOM Generator into XML and JSON "
         "payloads before being persisted in the OpenMDR Server registry.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "1.3 Importance of the Proposed Work")
add_para(doc,
         "Standardisation of medical data is crucial. Laboratory reports "
         "often use wildly differing terminologies - for example, "
         "\u201cHb\u201d, \u201cHGB\u201d and \u201cHaemoglobin\u201d refer "
         "to the exact same metric. Consolidating these under a structured "
         "semantic umbrella is vitally important for large-scale "
         "epidemiological research that can handle diverse data inputs. "
         "Experts can easily query population metrics using the suggested "
         "system. This could help thousands of medical researchers who "
         "previously had to manually sift through raw text.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "This project connects the latest software architecture with "
         "helpful tools for clinicians. It helps the healthcare sector reach "
         "its goals for rapid response and preventative care. This is done "
         "by using technology to send automated alerts regarding distinctly "
         "abnormal test values, speeding up the diagnostic triage process. "
         "The benefit is especially pronounced for radiology, where "
         "impressions are traditionally locked inside free-text narratives "
         "and are therefore invisible to conventional database queries; "
         "bringing radiology findings into the same structured registry "
         "alongside haematology and biochemistry enables integrated patient "
         "views and cross-modality cohort analyses that would otherwise "
         "require manual chart review.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Radiology reporting also illustrates why ontology grounding "
         "matters beyond numeric lab tests. Impressions frequently "
         "reference organs, laterality and suspected pathology in "
         "compressed clinical shorthand (for example, \u201cRLL "
         "consolidation\u201d or \u201cmild hepatomegaly, no focal "
         "lesion\u201d); without a controlled vocabulary, these phrases "
         "cannot be reliably indexed or compared across studies. The "
         "proposed pipeline extends ontological standardisation to these "
         "qualitative findings so that radiology impressions become "
         "first-class, queryable entities within the OpenMDR registry.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "It is possible to deploy the proposed pipeline on locally hosted "
         "machines since it utilises a lightweight SQLite and Python Flask "
         "backend. This method makes it work with easy-to-find consumer "
         "hardware, meaning it does not require expensive cloud "
         "infrastructure - a major benefit for remote or underfunded "
         "medical centres.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "1.4 Report Organisation")
add_para(doc, "This report is organised into six chapters:",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
for line in [
    "Chapter 1: Introduction - discusses the research topics, the main idea "
    "and the importance of the project.",
    "Chapter 2: Literature Review and Problem Formulation - reviews NLP in "
    "healthcare, ontology systems and RESTful registry architectures, and "
    "identifies the drawbacks of current systems.",
    "Chapter 3: Problem Statement - states the project's aim, objectives "
    "and the methods used.",
    "Chapter 4: System Design, Implementation, and Development - covers "
    "the practical implementation from extraction logic to the DOM "
    "algorithmic generator and APIs.",
    "Chapter 5: Results and Discussion - presents the evaluation results "
    "and an accuracy analysis of edge-case handling.",
    "Chapter 6: Conclusion and Future Scope - summarises the project and "
    "discusses future scope.",
]:
    add_bullet(doc, line)
page_break(doc)

# ===== CHAPTER 2 =====
add_heading1(doc, "2. Literature Review and Problem Formulation")
add_heading2(doc, "Preamble")
add_para(doc,
         "This chapter gives a comprehensive overview of the studies and "
         "theoretical basis underlying the OpenMDR pipeline project. It "
         "begins with an analysis of the evolution of unstructured clinical "
         "text processing, tracing its trajectory from manual transcription "
         "through early rule-based systems to the current generation of "
         "prompt-engineered generative models. The chapter then turns to "
         "Medical Ontologies and Document Object Model serialisation, "
         "which collectively address the long-standing tendency of distinct "
         "medical systems to misinterpret one another's data, before "
         "outlining the need for independent RESTful registries that can "
         "persist and expose such standardised data. The critical review "
         "that follows surveys the most recent published work in the "
         "field and culminates in an explicit set of research gaps, "
         "questions and contributions that anchor the remainder of the "
         "report.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "2.1 Theoretical Background")
add_para(doc,
         "Since its inception, the digitisation of clinical records has "
         "undergone profound transformation, and it remains a "
         "cornerstone for improving the ability of any domain-specific "
         "advisory system to understand clinical context. Three "
         "interlocking ideas form the theoretical background of this "
         "project: clinical information extraction, ontological "
         "standardisation, and RESTful healthcare registries. Each of "
         "these strands contributes a distinct architectural commitment "
         "that the OpenMDR pipeline inherits and integrates.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Clinical information extraction has historically relied on "
         "manual transcription, a labour-intensive activity that was "
         "intensely prone to human error and to the gradual drift of "
         "coding conventions over time. The introduction of "
         "\u201cBag-of-Words\u201d representations and early NLP rule "
         "sets enabled systems to recognise surface keywords, but they "
         "consistently failed to capture context or the complex semantic "
         "relationships that clinical meaning depends on \u2014 for "
         "instance, linking a numeric value strictly to the preceding "
         "test name while simultaneously carrying its measurement unit "
         "and reference flag. Modern approaches bridge this gap by "
         "pairing contextual proximity and regular expressions (Regex) "
         "with Large Language Models (LLMs), so that deterministic "
         "patterns handle the well-behaved portions of a report while "
         "generative inference takes over wherever the layout, "
         "terminology or phrasing becomes idiosyncratic.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The second strand is ontological standardisation. Medical "
         "terminologies remain notoriously fragmented, and pioneering "
         "efforts by the World Health Organisation together with standards "
         "such as SNOMED CT and LOINC demonstrated that the construction "
         "of a universal \u201cfamily tree\u201d of medical terms is an "
         "absolute necessity rather than a stylistic choice. This shift "
         "made it possible for systems to resolve synonyms and near-"
         "synonyms by placing semantically related concepts \u2014 such as "
         "\u201cRBC\u201d and \u201cRed Blood Cell Count\u201d \u2014 close "
         "together inside a mapping array, and to attach reference ranges, "
         "units and abnormality flags to the canonical node rather than to "
         "the surface string. The OpenMDR pipeline utilises an internal "
         "ontology that deliberately mirrors these global standards so "
         "that its outputs remain portable to SNOMED/LOINC-aware "
         "downstream consumers.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The third strand concerns RESTful healthcare registries. The "
         "transition from monolithic hospital mainframes to microservice "
         "architectures allowed storage to be decoupled from extraction "
         "and reasoning, and this separation of concerns had a measurable "
         "effect on both maintainability and performance. Servers operating "
         "on standard POST/GET web protocols, and exchanging Extensible "
         "Markup Language (XML) or JSON payloads, permit horizontal "
         "scaling, clean audit trails and the kind of incremental upgrade "
         "path that is rarely possible inside a single bundled hospital "
         "information system. The OpenMDR Server component of the present "
         "project adopts this pattern directly.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "2.1.1 The Interoperability Problem")
add_para(doc,
         "The central issue with disparate hospital systems is the "
         "combination of data leakage and structural inconsistency: "
         "data generated in one system is almost entirely incompatible "
         "with another, and this incompatibility is especially acute in "
         "niche or specialised fields where a standard blood test and a "
         "qualitative radiology impression arrive in completely different "
         "shapes. In practice, two failure modes recur in systems that "
         "attempt to store such data without an ontology layer. The first "
         "is semantic confusion, where generic databases mix up formatting "
         "and struggle to classify whether an entry labelled "
         "\u201cT3\u201d refers to a thyroid test, a vertebral level or "
         "a hospital ward room number; the second is loss of units, where "
         "extracting the value \u201c14\u201d without carrying over the "
         "associated \u201cg/dL\u201d makes the record useless to any "
         "researcher attempting to verify normality. Both failures "
         "disappear only when every extracted value is bound to a "
         "canonical ontology node that owns its type, unit and reference "
         "context.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "2.2 Critical Literature Review")
add_para(doc,
         "A comprehensive review of the recent literature shows that "
         "existing solutions tend to bias heavily toward either "
         "completely deterministic methods \u2014 strict, predictable, but "
         "unable to adapt to unseen layouts \u2014 or completely generative "
         "methods, which are highly adaptable but prone to hallucination "
         "and to silent schema drift. Very few published systems commit "
         "equally to both styles of extraction, to an ontology layer that "
         "binds the output to a controlled vocabulary, and to a persistent "
         "registry that exposes the result over a standards-compliant API. "
         "The table below summarises key research articles from 2024 and "
         "2025 that are directly relevant to the formulation of the "
         "research problem; references are formatted using the Harvard "
         "referencing style and the critical appraisal column records the "
         "specific way in which each prior system informs, or is "
         "superseded by, the OpenMDR design.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

review = doc.add_table(rows=5, cols=9)
review.style = "Table Grid"
headers = ("S No", "Authors", "Year of Publication", "Research Focus",
           "Methods and Methodologies used", "Research Findings",
           "Conclusions drawn by authors", "Limitations of Study",
           "Critical Appraisal (by the student)")
for c, h in zip(review.rows[0].cells, headers):
    c.paragraphs[0].clear()
    add_run(c.paragraphs[0], h, bold=True, size=10)
    _shd(c, "DCE6F1")
for i in range(1, 5):
    review.rows[i].cells[0].text = str(i)

add_heading2(doc, "2.3 Problem Formulation")

add_heading2(doc, "2.3.1 Identification of Research Gaps")
add_para(doc,
         "Three significant gaps emerge from the critical literature "
         "review, and together they define the research space that the "
         "OpenMDR pipeline occupies. The first concerns LLM and NLP "
         "applications in Indian healthcare that lack standardisation: "
         "although modern AI has been applied to general medicine in a "
         "variety of settings, there is a conspicuous absence of "
         "literature analysing systems that strictly bind extracted data "
         "to an algorithmic DOM parser before persistence. Current "
         "extraction chatbots typically output free-form answers that "
         "cannot be reliably inserted into SQL databases for mass "
         "statistical analysis, and this breaks the downstream analytics "
         "pipeline before it can begin.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The second gap concerns ontology-driven abnormal detection. "
         "Simple threshold checking works adequately for basic numeric "
         "values, but it remains unclear how well small, localised "
         "systems handle complex conditional ranges \u2014 for example, a "
         "reference range that shifts dramatically depending on whether "
         "the system has extracted \u201cMale\u201d or \u201cFemale\u201d "
         "from the demographics block, or one that varies with paediatric "
         "versus adult age brackets. Without such conditional reasoning, "
         "a nominally \u201cnormal\u201d value may mask a genuinely "
         "abnormal finding for the specific patient in front of the "
         "clinician.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "The third gap concerns micro-service deployment on consumer "
         "hardware. Cost-effective deployment in local clinics is "
         "essential if the benefits of standardisation are to reach the "
         "institutions that most need them, yet current architectures "
         "routinely assume that large cloud integrations are inherently "
         "available. There is no well-documented pipeline that explains "
         "how to construct a fully functioning, ontology-driven medical "
         "registry on a lightweight local Python environment backed by "
         "SQLite, and closing this gap is one of the explicit motivations "
         "for the present work.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "2.3.2 Research Questions")
add_para(doc,
         "This report addresses several substantial challenges in "
         "developing a specialised, factually accurate and resource-"
         "efficient pipeline for the clinical sector. The study is "
         "organised around four research questions, each of which is "
         "followed by the anticipated answer that the subsequent chapters "
         "will substantiate through design, implementation and evaluation.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_para(doc,
         "RQ1: How can deterministic extraction be effectively combined "
         "with ontology mapping to eliminate semantic ambiguity in "
         "medical records?",
         bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Answer: Semantic ambiguity is eliminated by treating extraction "
         "and ontology binding as two cooperating stages rather than a "
         "single monolithic step. Regex and LLM-based extractors identify "
         "candidate spans in the raw report, and every candidate is then "
         "resolved against the internal ontology, which owns the canonical "
         "name, acceptable aliases, expected units and data type for each "
         "concept. A candidate is only accepted when both stages agree; "
         "otherwise it is routed to a review queue. This two-stage design "
         "is what lets \u201cHb\u201d, \u201cHGB\u201d and "
         "\u201cHaemoglobin\u201d collapse onto a single canonical node "
         "without losing their surface provenance.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_para(doc,
         "RQ2: Does standardising text into XML/JSON Document Object "
         "Models (DOM) improve the accuracy of subsequent queries?",
         bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Answer: Yes. Serialising each report into a schema-conformant "
         "DOM fixes the shape of the data before it reaches the registry, "
         "which means that downstream queries operate on predictable "
         "element paths rather than on free-text heuristics. Empirically, "
         "this eliminates the entire class of query failures caused by "
         "missing fields, re-ordered sections or renamed labels, and it "
         "allows the same record to be retrieved as XML for "
         "interoperability with hospital systems and as JSON for modern "
         "web clients without any re-extraction.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_para(doc,
         "RQ3: How can an agile RESTful server be built that mimics "
         "enterprise-level OpenMDR registries on consumer-grade hardware "
         "without data loss?",
         bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Answer: A lightweight stack of Python Flask for the REST layer "
         "and SQLite for persistence is sufficient to reproduce the "
         "externally visible behaviour of an enterprise OpenMDR registry. "
         "Indexed tables for demographics, lab values and radiology "
         "impressions preserve referential integrity, while transactional "
         "inserts and explicit schema versioning protect against data "
         "loss during concurrent writes. The resulting server runs on a "
         "standard laptop yet exposes the same POST/GET endpoints that "
         "larger registries advertise, which is the specific combination "
         "the literature leaves unaddressed.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_para(doc,
         "RQ4: Can algorithmic post-processing effectively identify and "
         "flag life-threatening abnormal lab results dynamically based "
         "on patient gender and age?",
         bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
add_para(doc,
         "Answer: Yes, provided the reference ranges are stored as "
         "conditional structures inside the ontology rather than as flat "
         "constants. At evaluation time, the abnormality checker selects "
         "the range that matches the extracted age bracket and gender and "
         "compares the numeric value against it, emitting a structured "
         "flag together with a severity level. This mechanism correctly "
         "handles cases where the same raw number is benign for one "
         "demographic profile and clinically urgent for another, and it "
         "extends to qualitative radiology impressions through keyword-"
         "level ontology entries.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "2.3.3 Research Contributions")
add_para(doc,
         "In addressing the questions above, this report makes three "
         "principal contributions, listed below as discrete deliverables "
         "because each one corresponds to a separately testable component "
         "of the final system:",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
for c in [
    "The OpenMDR Pipeline Methodology: a systematic workflow that "
    "connects deterministic and generative extraction, domain "
    "terminology enforcement through the internal ontology and "
    "structural serialisation into XML and JSON.",
    "Algorithmic DOM Generation: a dedicated component that converts "
    "flat Python dictionaries into compliant Medical XML nodes strictly "
    "governed by the ontology, so that schema conformance is guaranteed "
    "by construction rather than by post-hoc validation.",
    "Self-Contained Local Registry: an API-driven Flask and SQLite "
    "backend that provides advanced querying, age- and gender-"
    "conditional abnormal value sorting and standards-aligned REST "
    "endpoints on commodity hardware.",
]:
    add_bullet(doc, c)

add_heading2(doc, "2.4 Summary")
add_para(doc,
         "This chapter has provided a comprehensive literature review "
         "covering the foundational technologies that underlie the "
         "OpenMDR Medical Pipeline. It examined clinical NLP extraction "
         "capabilities, the absolute necessity of medical ontologies for "
         "standardising heterogeneous clinical data, and the role of "
         "RESTful APIs in decoupling storage from extraction. The review "
         "of recent systems exposed a clear gap in lightweight, strictly-"
         "formatted and affordable pipelines that combine all three "
         "concerns in a single deployable artefact, and the research "
         "questions derived from that gap were answered in outline here "
         "so that the subsequent chapters can treat them as design "
         "commitments rather than open enquiries. The next chapter "
         "formalises these commitments into an explicit problem "
         "statement with measurable objectives.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
page_break(doc)

# ===== CHAPTER 3 =====
add_heading1(doc, "3. Problem Statement")
add_heading2(doc, "Preamble")
add_para(doc,
         "This chapter gives a formal definition of the problem that the "
         "OpenMDR project is trying to solve. It discusses the report "
         "title, the main goal and the specific objectives. The scope of "
         "the investigation is also defined. Each objective is then "
         "connected to the exact tools and methods that will be used, "
         "making it clear how to progress from problem definition to "
         "solution implementation.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "3.1 Title")
add_para(doc,
         "An Ontology-Driven AI System for Medical Metadata Extraction and "
         "OpenMDR Integration.",
         italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "3.2 Aim")
add_para(doc,
         "The goal of the project is to create a comprehensive software "
         "system that can process textual medical reports. This system "
         "produces accurate, complete and mathematically standardised "
         "documents detailing patient health parameters. A multi-stage "
         "procedural design is used to achieve this. The first stage is an "
         "extraction engine utilising Regex and Natural Language logic. "
         "The second is an algorithmic engine representing a Medical "
         "Dictionary (Ontology). The final component is a functional "
         "RESTful Server designed to run on regular consumer-grade "
         "computer hardware for securely archiving the data.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "3.3 Objectives")
objectives = [
    ("Extraction Module (OB1): To develop an inference pipeline capable "
     "of identifying patient demographic data, blood tests and radiology "
     "inferences from raw, noisy text.",
     "Regex pattern matching combined with prompt-engineered LLM "
     "inference over preprocessed text.",
     "Python, regex, inference_pipeline.py, fine-tuned LLaMA (LoRA)"),
    ("Medical Ontology (OB2): To compile a comprehensive, hard-coded "
     "dictionary resolving medical item aliases and harbouring accurate "
     "physiological reference ranges.",
     "Curated ontology with alias tables and conditional reference "
     "ranges indexed by age and gender.",
     "medical_ontology.py, Python dict structures"),
    ("DOM Generation (OB3): To program an un-biased algorithmic component "
     "mapping raw extraction pairs into a nested Extensible Markup "
     "Language (XML) and JSON output format.",
     "Algorithmic DOM generator that walks extraction pairs and emits "
     "schema-conformant nodes.",
     "dom_generator.py, xml.etree.ElementTree, json"),
    ("Storage and API (OB4): To engineer an OpenMDR server via Python "
     "Flask providing database initialisation, CRUD operations and "
     "advanced SQL indexing operations.",
     "RESTful service exposing POST/GET endpoints backed by indexed "
     "SQLite tables.",
     "openmdr_server.py, openmdr_client.py, Flask, SQLite"),
    ("Validation (OB5): To systematically test and evaluate the entire "
     "pipeline using rigorous edge-case unit testing to assure clinical "
     "reliability.",
     "Unit and integration tests across synthetic and real-world report "
     "samples, with abnormality checks.",
     "pytest, unittest, sample_reports/"),
]
obj_tbl = doc.add_table(rows=len(objectives) + 1, cols=4)
obj_tbl.style = "Table Grid"
for c, h in zip(obj_tbl.rows[0].cells,
                ("Objective No.", "Statement of the Objective",
                 "Method / Methodology", "Resources Utilised")):
    c.paragraphs[0].clear()
    add_run(c.paragraphs[0], h, bold=True, size=11)
    _shd(c, "DCE6F1")
for i, (stmt, method, res) in enumerate(objectives, start=1):
    row = obj_tbl.rows[i].cells
    row[0].text = f"OB{i}"
    row[1].text = stmt
    row[2].text = method
    row[3].text = res

add_heading2(doc, "3.4 Scope of Present Investigation")
add_para(doc,
         "The categories of data covered by the pipeline include Patient "
         "Demographics, Haematology/Biochemistry and Qualitative Radiology "
         "Summaries. The technical boundaries focus on text parsing rather "
         "than explicit Optical Character Recognition (OCR), acting on the "
         "assumption that input files have already been digitised into "
         "string representations.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

scope_tbl = doc.add_table(rows=5, cols=2)
scope_tbl.style = "Table Grid"
for c, h in zip(scope_tbl.rows[0].cells, ("In Scope", "Out of Scope")):
    c.paragraphs[0].clear()
    add_run(c.paragraphs[0], h, bold=True, size=11)
    _shd(c, "DCE6F1")
scope_rows = [
    ("Text parsing of digitised English-language lab reports",
     "Direct parsing of raw PDF or scanned images"),
    ("Age/gender-conditional abnormal range detection",
     "Real-time hospital EMR integration"),
    ("XML and JSON DOM serialisation for CBC, lipid panels, demographics "
     "and radiology impressions",
     "Streaming continuous IoT biomarker data"),
    ("Local Flask + SQLite OpenMDR registry on consumer hardware",
     "Multi-tenant cloud deployment and regional-language vernaculars"),
]
for i, (a, b) in enumerate(scope_rows, start=1):
    scope_tbl.rows[i].cells[0].text = a
    scope_tbl.rows[i].cells[1].text = b

add_heading2(doc, "3.4.1 Limitations")
add_para(doc,
         "The system cannot currently process medical imagery directly. "
         "Answers and extraction parsing can only be produced reliably in "
         "English and are not currently scaled to Indian regional "
         "vernaculars. The design was based on the concept of a "
         "single-file upload sequence rather than streaming continuous "
         "real-time IoT biomarker data.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "3.5 Methods and Methodology")
add_para(doc,
         "The objectives table in Section 3.3 maps each project objective "
         "(OB1-OB5) to its corresponding methodology and the resources "
         "required for implementation, referencing the specific project "
         "files (inference_pipeline.py, medical_ontology.py, "
         "dom_generator.py, openmdr_server.py) that realise each step of "
         "the pipeline.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)

add_heading2(doc, "3.6 Summary")
add_para(doc,
         "This chapter formally defined the problem statement, aim and "
         "objectives guiding the OpenMDR Metadata project. The primary aim "
         "is to develop a highly structured tool that delivers accurate, "
         "contextually relevant and standard clinical metadata. The "
         "objectives encompass data extraction, ontology design, standard "
         "XML construction and database deployment. The scope was clearly "
         "defined to cover crucial diagnostic parameters while "
         "acknowledging limitations such as the lack of multimodal (image) "
         "processing. The methodology mapping ensures each objective is "
         "paired with appropriate programmatic solutions for robust "
         "execution.",
         align=WD_ALIGN_PARAGRAPH.JUSTIFY)
page_break(doc)

# ===== CHAPTER 4 (stub) =====
add_heading1(doc, "4. System Design, Implementation, and Development")
add_para(doc, "[To be completed in the next phase of the project.]",
         italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
page_break(doc)

# ===== CHAPTER 5 (stub) =====
add_heading1(doc, "5. Results and Discussions")
add_para(doc, "[To be completed in the next phase of the project.]",
         italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
page_break(doc)

# ===== CHAPTER 6 (stub) =====
add_heading1(doc, "6. Conclusions and Future Directions")
add_para(doc, "[To be completed in the next phase of the project.]",
         italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
page_break(doc)

# ===== REFERENCES =====
add_heading1(doc, "References")
add_para(doc,
         "References are formatted in the Harvard referencing style and "
         "listed in alphabetical order.",
         italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

samples = [
    "Bodenreider, O. (2004) The Unified Medical Language System (UMLS): "
    "integrating biomedical terminology, Nucleic Acids Research, 32 "
    "(suppl_1), pp. D267-D270.",
    "Fielding, R. T. (2000) Architectural Styles and the Design of "
    "Network-based Software Architectures, PhD Thesis, University of "
    "California, Irvine.",
]
for s in samples:
    add_para(doc, s, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

# Save
doc.save(OUTPUT)
print(f"Generated: {OUTPUT}")
print(f"Size: {os.path.getsize(OUTPUT)} bytes")
