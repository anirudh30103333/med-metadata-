"""
One-shot patcher for Final_OpenMDR_Report_V7.docx.

The University's blank dissertation template carries placeholder content in
four front-matter sections that mention a different project entirely (image
segmentation / MATLAB / brain tumour / Women Safety App). This script
replaces that placeholder content with OpenMDR-specific text:

    1. Nomenclature
    2. Abbreviation and Acronyms
    3. Self-Assessment of the Project (POs 1-11 + PSOs 1-3)
    4. Sustainable Development Goals

Reads Final_OpenMDR_Report_V7.docx, writes Final_OpenMDR_Report_V7_1.docx
so the original stays untouched.
"""

from copy import deepcopy

from docx import Document
from docx.oxml.ns import qn


IN_PATH  = "Final_OpenMDR_Report_V7.docx"
OUT_PATH = "Final_OpenMDR_Report_V7_1.docx"


# ─────────────────────────────────────────────────────────────────────
#  CONTENT
# ─────────────────────────────────────────────────────────────────────

NOMENCLATURE_ENTRIES = [
    # (left column, right column) — tab-separated in the .docx body
    ("α",      "LoRA scaling factor (lora_alpha = 32)"),
    ("r",           "LoRA rank (= 16)"),
    ("η",      "Learning rate (= 2 × 10⁻⁴)"),
    ("P",           "Precision = TP / (TP + FP)"),
    ("R",           "Recall = TP / (TP + FN)"),
    ("F1",          "F1-score = 2PR / (P + R)"),
    ("TP",          "True Positives"),
    ("FP",          "False Positives"),
    ("FN",          "False Negatives"),
    ("n",           "Number of records in the evaluation corpus"),
    ("",            ""),  # spacer
    ("g/dL",        "grams per decilitre (haemoglobin, proteins)"),
    ("mg/dL",       "milligrams per decilitre (cholesterol, glucose, creatinine)"),
    ("mIU/L",       "milli-international units per litre (TSH)"),
    ("ng/mL",       "nanograms per millilitre (vitamin D)"),
    ("pg/mL",       "picograms per millilitre (vitamin B12)"),
    ("×10³/µL", "thousand cells per microlitre (WBC, platelets)"),
    ("×10⁶/µL", "million cells per microlitre (RBC)"),
    ("fL",          "femtolitres (MCV)"),
    ("%",           "per cent (HbA1c, haematocrit)"),
]

ABBREVIATIONS = [
    ("AI",       "Artificial Intelligence"),
    ("API",      "Application Programming Interface"),
    ("BERT",     "Bidirectional Encoder Representations from Transformers"),
    ("CBC",      "Complete Blood Count"),
    ("COVID-19", "Coronavirus Disease 2019"),
    ("CPU",      "Central Processing Unit"),
    ("CRP",      "C-Reactive Protein"),
    ("CT",       "Computed Tomography"),
    ("CUI",      "Concept Unique Identifier (UMLS)"),
    ("DOCX",     "Microsoft Word Open XML Document format"),
    ("DOM",      "Document Object Model"),
    ("F1",       "F1-score"),
    ("FN",       "False Negative"),
    ("FP",       "False Positive"),
    ("FPG",      "Fasting Plasma Glucose"),
    ("GPU",      "Graphics Processing Unit"),
    ("HbA1c",    "Glycated Haemoglobin"),
    ("HDL",      "High-Density Lipoprotein"),
    ("HTTP",     "Hypertext Transfer Protocol"),
    ("ICD-10",   "International Classification of Diseases, 10th Revision"),
    ("JRE",      "Java Runtime Environment"),
    ("JSON",     "JavaScript Object Notation"),
    ("LDL",      "Low-Density Lipoprotein"),
    ("LLM",      "Large Language Model"),
    ("LOINC",    "Logical Observation Identifiers Names and Codes"),
    ("LoRA",     "Low-Rank Adaptation"),
    ("MCV",      "Mean Corpuscular Volume"),
    ("Mondo",    "Monarch Disease Ontology"),
    ("MRI",      "Magnetic Resonance Imaging"),
    ("NER",      "Named Entity Recognition"),
    ("NLP",      "Natural Language Processing"),
    ("OB",       "Objective (OB1–OB5)"),
    ("OCR",      "Optical Character Recognition"),
    ("OpenMDR",  "Open Metadata Registry"),
    ("PDF",      "Portable Document Format"),
    ("PII",      "Personally Identifiable Information"),
    ("PO",       "Programme Outcome"),
    ("PSO",      "Programme Specific Outcome"),
    ("QA",       "Question Answering"),
    ("QLoRA",    "Quantised LoRA"),
    ("RBC",      "Red Blood Cell"),
    ("REST",     "Representational State Transfer"),
    ("RQ",       "Research Question (RQ1–RQ5)"),
    ("SDG",      "Sustainable Development Goal"),
    ("SHA",      "Secure Hash Algorithm"),
    ("SNOMED CT", "Systematized Nomenclature of Medicine – Clinical Terms"),
    ("SQL",      "Structured Query Language"),
    ("SVG",      "Scalable Vector Graphics"),
    ("TB",       "Tuberculosis"),
    ("TN",       "True Negative"),
    ("TP",       "True Positive"),
    ("TSH",      "Thyroid Stimulating Hormone"),
    ("UI",       "User Interface"),
    ("UMLS",     "Unified Medical Language System"),
    ("URL",      "Uniform Resource Locator"),
    ("VLDL",     "Very Low-Density Lipoprotein"),
    ("WBC",      "White Blood Cell"),
    ("WHO",      "World Health Organization"),
    ("XML",      "Extensible Markup Language"),
]

# Self-Assessment: rows 3..16 of Table 3.
# (contribution_text, level_text). The PO/PSO label column is left untouched.
SELF_ASSESSMENT_CONTRIBUTIONS = [
    # Row 3 — PO1 Engineering Knowledge
    ("Applied transformer-based language modelling, regular-expression theory, "
     "ontology engineering, deterministic rule systems and relational database "
     "design to formulate a multi-stage ontology-driven medical metadata "
     "extraction pipeline.",
     "3"),
    # Row 4 — PO2 Problem Analysis
    ("Identified the research gap of locally deployable, ontology-grounded "
     "clinical metadata extraction through a critical review of sixteen "
     "studies; formulated five research questions and verified each against "
     "measured evidence.",
     "3"),
    # Row 5 — PO3 Design / Development of Solutions
    ("Designed a four-stage pipeline — hybrid extraction, dual ontology "
     "grounding, deterministic condition inference and OpenMDR-compliant "
     "registry — with a retrieval-time anonymisation layer that "
     "safeguards patient privacy without altering stored data.",
     "3"),
    # Row 6 — PO4 Conduct Investigations
    ("Conducted a six-point evaluation — ground-truth DOM diffing, "
     "precision / recall / F1 on a labelled corpus, heuristic vs LLM vs hybrid "
     "comparison, format-agnostic synthetic testing, performance benchmarking "
     "and real-world PDF regression — leading to substantiated "
     "conclusions.",
     "3"),
    # Row 7 — PO5 Modern Tool Usage
    ("Used Python 3, PyTorch, Hugging Face transformers and PEFT, LoRA "
     "fine-tuning of Llama-3.2-3B, Flask, SQLite, pdfplumber, python-docx, "
     "Node.js, MongoDB and Elasticsearch in concert to realise the system.",
     "3"),
    # Row 8 — PO6 The Engineer and the World
    ("Targeted local diagnostic centres with constrained budgets, delivering "
     "an offline-capable solution that requires no cloud infrastructure and "
     "no proprietary ontology licences, thereby widening access to clinical "
     "data interoperability in under-resourced settings.",
     "3"),
    # Row 9 — PO7 Ethics
    ("Embedded retrieval-time PII anonymisation and adhered to ethical "
     "principles for handling patient data; the report has been passed "
     "through a plagiarism check and conforms to the University's honour code.",
     "3"),
    # Row 10 — PO8 Individual and Team Work
    ("Extraction, ontology, registry, conditions-linker and testing "
     "responsibilities were partitioned across the four team members with "
     "weekly integration meetings; every team member contributed code and "
     "report content in their assigned area.",
     "3"),
    # Row 11 — PO9 Communication
    ("Documented the project through this dissertation and through a "
     "self-refreshing browser dashboard whose five-tab per-report drill-down "
     "lets evaluators inspect the pipeline at every stage; presentation "
     "slides highlight novelty, design and result analysis.",
     "3"),
    # Row 12 — PO10 Project Management and Finance
    ("Adopted a test-first discipline with a one-module-one-responsibility "
     "code organisation; the schedule and plan of action were maintained "
     "weekly; the resulting ninety-seven automated tests guarantee regression "
     "safety on a zero-cost software stack.",
     "2"),
    # Row 13 — PO11 Life-long Learning
    ("Project required acquisition of new skills in LoRA fine-tuning, "
     "parameter-efficient transfer learning and clinical ontology design "
     "— none of which appeared in the prescribed curriculum — "
     "demonstrating active self-learning ability.",
     "3"),
    # Row 14 — PSO1
    ("Applied probability and statistics for F1-score evaluation, graph "
     "traversal for ontology pruning, regular-expression theory for "
     "deterministic extraction and deep-learning fine-tuning for the "
     "generative branch.",
     "3"),
    # Row 15 — PSO2
    ("Integrated NLP, ontology grounding and REST-based persistence into a "
     "single deployable artefact that addresses a real industrial problem "
     "(clinical data interoperability), measured by quantitative evaluation "
     "against ground-truth data.",
     "3"),
    # Row 16 — PSO3
    ("Delivered an offline-deployable, open-source codebase suited to "
     "resource-constrained settings; the repository is published on GitHub "
     "for community adoption, addressing a clear market gap for accessible "
     "healthcare-data infrastructure.",
     "3"),
]

# SDG: rows 3..7 of Table 4.
# (level, justification). The SDG name column is left untouched.
SDG_ROWS = [
    # Row 3 — Good Health and Well-being
    ("3 (Excellent)",
     "The pipeline digitises, standardises and infers coded clinical "
     "conditions from medical reports for under-resourced diagnostic "
     "centres, accelerating triage and producing structured metadata that "
     "supports preventative care."),
    # Row 4 — Quality Education
    ("2 (Good)",
     "The open-source codebase, the inspectable five-tab dashboard and the "
     "layered design serve as a teaching artefact for clinical NLP, ontology "
     "engineering and OpenMDR-compliant registry design."),
    # Row 5 — Decent Work and Economic Growth
    ("1 (Poor)",
     "Not a primary focus of the project."),
    # Row 6 — Industry, Innovation and Infrastructure
    ("3 (Excellent)",
     "Delivers innovative healthcare data infrastructure — a "
     "service-oriented, OpenMDR-compliant registry mirrored across a "
     "lightweight Python stack and the canonical Node.js reference "
     "implementation — that runs on commodity hardware."),
    # Row 7 — Climate Action
    ("1 (Poor)",
     "Not a primary focus of the project."),
]


# ─────────────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────────────

def _set_paragraph_text(p, text):
    """Replace the entire paragraph's text while keeping its style by
    rewriting the runs. Clears existing runs then adds one new run."""
    for run in list(p.runs):
        run.text = ""
    if p.runs:
        p.runs[0].text = text
    else:
        p.add_run(text)


def _set_cell_text(cell, text):
    """Replace a table cell's text, preserving the first paragraph's style.
    Removes any extra paragraphs the cell may contain."""
    paragraphs = list(cell.paragraphs)
    _set_paragraph_text(paragraphs[0], text)
    for extra in paragraphs[1:]:
        extra._element.getparent().remove(extra._element)


def _clone_paragraph_after(p, text):
    """Create a copy of paragraph ``p``'s XML element, place it directly
    after ``p`` in the document, and set its text. Returns the new
    paragraph object so callers can chain inserts."""
    new_el = deepcopy(p._element)
    # Strip existing runs from the clone
    for r in list(new_el.findall(qn("w:r"))):
        new_el.remove(r)
    p._element.addnext(new_el)
    # Wrap as a python-docx Paragraph by re-using p's parent's machinery
    from docx.text.paragraph import Paragraph
    new_p = Paragraph(new_el, p._parent)
    new_p.add_run(text)
    return new_p


def _find_para_index(doc, predicate):
    """Return the first paragraph index where predicate(text) is True."""
    for i, p in enumerate(doc.paragraphs):
        if predicate(p.text):
            return i
    raise ValueError("paragraph matching predicate not found")


# ─────────────────────────────────────────────────────────────────────
#  SECTION PATCHERS
# ─────────────────────────────────────────────────────────────────────

def patch_nomenclature(doc):
    """Find the Nomenclature placeholder body (the rows starting with
    'A\\tAcceleration (m/s2)') and replace them with our entries."""
    # The placeholder block in this docx is paragraphs 135..141 — locate
    # by content rather than fixed index so the script survives template
    # tweaks.
    start = _find_para_index(doc, lambda t: t.strip().startswith("A\tAcceleration"))
    # The block runs until the trailing '<Font: Calibri, 12>' marker.
    end = start
    while end < len(doc.paragraphs):
        text = doc.paragraphs[end].text.strip()
        if text.startswith("<Font"):
            break
        end += 1
    placeholder_paragraphs = doc.paragraphs[start:end]

    # Overwrite as many existing paragraphs as we have entries for, and
    # insert clones after the last placeholder for any extras.
    for i, (sym, desc) in enumerate(NOMENCLATURE_ENTRIES):
        line = f"{sym}\t{desc}" if sym or desc else ""
        if i < len(placeholder_paragraphs):
            _set_paragraph_text(placeholder_paragraphs[i], line)
        else:
            placeholder_paragraphs.append(
                _clone_paragraph_after(placeholder_paragraphs[-1], line)
            )

    # If our list is shorter than the placeholder block, blank the leftovers.
    for j in range(len(NOMENCLATURE_ENTRIES), len(placeholder_paragraphs)):
        _set_paragraph_text(placeholder_paragraphs[j], "")

    print(f"  [Nomenclature] wrote {len(NOMENCLATURE_ENTRIES)} entries "
          f"(placeholder slots: {end - start})")


def patch_abbreviations(doc):
    """Replace the DEA/DMU placeholder block under 'Abbreviation and
    Acronyms' with the full alphabetical list."""
    # Locate the 'DEA\tData Envelopment Analysis' placeholder line.
    start = _find_para_index(doc, lambda t: t.strip().startswith("DEA\tData Envelopment"))
    end = start
    while end < len(doc.paragraphs):
        text = doc.paragraphs[end].text.strip()
        if text.startswith("<Font"):
            break
        end += 1
    placeholder_paragraphs = doc.paragraphs[start:end]

    for i, (ac, desc) in enumerate(ABBREVIATIONS):
        line = f"{ac}\t{desc}"
        if i < len(placeholder_paragraphs):
            _set_paragraph_text(placeholder_paragraphs[i], line)
        else:
            placeholder_paragraphs.append(
                _clone_paragraph_after(placeholder_paragraphs[-1], line)
            )

    for j in range(len(ABBREVIATIONS), len(placeholder_paragraphs)):
        _set_paragraph_text(placeholder_paragraphs[j], "")

    print(f"  [Abbreviations] wrote {len(ABBREVIATIONS)} entries "
          f"(placeholder slots: {end - start})")


def patch_self_assessment(doc):
    """Update rows 3..16 of the Self-Assessment table (Table 3) with
    OpenMDR-specific contribution text and the levels we awarded."""
    # Locate the right table: 4 columns, first cell containing 'Levels: Poor-1'.
    target = None
    for tbl in doc.tables:
        if (len(tbl.columns) == 4
                and "Poor-1" in tbl.rows[0].cells[0].text):
            target = tbl
            break
    if target is None:
        raise ValueError("Self-Assessment table not found")

    for row_idx, (contribution, level) in enumerate(
        SELF_ASSESSMENT_CONTRIBUTIONS, start=3
    ):
        row = target.rows[row_idx]
        _set_cell_text(row.cells[2], contribution)
        _set_cell_text(row.cells[3], level)

    print(f"  [Self-Assessment] updated {len(SELF_ASSESSMENT_CONTRIBUTIONS)} "
          f"PO / PSO rows")


def patch_sdg(doc):
    """Update rows 3..7 of the SDG table (Table 4) with our Level and
    Justification for each goal."""
    target = None
    for tbl in doc.tables:
        if (len(tbl.columns) == 3
                and "Poor:1" in tbl.rows[0].cells[0].text):
            target = tbl
            break
    if target is None:
        raise ValueError("SDG table not found")

    for row_idx, (level, justification) in enumerate(SDG_ROWS, start=3):
        row = target.rows[row_idx]
        _set_cell_text(row.cells[1], level)
        _set_cell_text(row.cells[2], justification)

    print(f"  [SDG] updated {len(SDG_ROWS)} SDG rows")


# ─────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────

def main():
    print(f"Reading {IN_PATH}...")
    doc = Document(IN_PATH)

    patch_nomenclature(doc)
    patch_abbreviations(doc)
    patch_self_assessment(doc)
    patch_sdg(doc)

    doc.save(OUT_PATH)
    print(f"\nWrote {OUT_PATH}")


if __name__ == "__main__":
    main()
