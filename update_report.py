"""
Apply the Part-A mechanical corrections to OpenMDR_Report_V2.docx and write
OpenMDR_Report_V3.docx. Only safe, unambiguous edits are made here:
placeholder text, wrong faculty/degree/year, footer, and stray template
markup tags. Section content (Parts B-G) is delivered as drop-in text.
"""
import copy
import docx

TITLE = ("An Ontology-Driven AI System for Medical Metadata Extraction "
         "and OpenMDR Integration")
SHORT_TITLE = "OpenMDR Medical Metadata Pipeline"

# (substring -> replacement) applied to every paragraph/cell/header/footer
REPLACE = [
    ("A Study on Impact of Buy back and Dividend Announcement on Share price in India", TITLE),
    ("A Study on Impact of fibres in Concrete", TITLE),
    ("Management and Commerce", "Engineering & Technology"),
    ("(FMC)", "(FET)"),
    ("<Dissertation Title>", SHORT_TITLE),
    ("B.B.A. Degree", "B.Tech. Degree"),
    ("B.B.A.", "B.Tech."),
    ("August – 2024", "August – 2026"),
    ("XX August 2024", "August 2026"),
    ("HOD of Civil Department", "Head of the Department of Computer Science & Engineering"),
    ("final images of this work", "final form of this work"),
    ("4. Problem Solving", "4. System Design, Implementation and Development"),
    ("<Heading-1: Calibri, 16>", ""),
    ("<Font: Calibri, 16>", ""),
    ("<Font: Calibri, 12>", ""),
    ("<Project Title>", SHORT_TITLE),
    ("(Title this Chapter as applicable to your work)", ""),
    ("(To be filled in alphabetical order)", ""),
    ("   Length: Not to exceed one page", ""),
    ("Length: Not to exceed one page", ""),
]

# whole paragraphs (matched by stripped text) to delete — pure template noise
DELETE = {
    "Complete the Abstract in 3 paragraphs each paragraph not exceeding 80 words (1 page)",
    "You need to bring in", "Paragraph-1:", "Paragraph-2:", "Paragraph-3:",
    "The work you have chosen to do", "Motivation for selecting this work",
    "Scope of the chosen work",
    "Methods and Methodology used for solving the chosen problem",
    "Main results and conclusions drawn", "Length: Not to exceed one page",
    "Acknowledge your academic and industry supervisor",
    "Acknowledge all those who have helped you directly or indirectly for the "
    "successful completion of your dissertation",
    "Acknowledge HoD and Faculty Dean, PVC,VC, Chancellor",
    "Remember it is an opportunity to express your gratitude to whomever deemed fit",
}


def fix_paragraph(p):
    """Apply substring replacements run-by-run, falling back to a paragraph
    rebuild when a target spans runs."""
    full = p.text
    if not any(s in full for s, _ in REPLACE):
        return 0
    n = 0
    # try run-local replacement first (preserves formatting)
    for run in p.runs:
        for s, r in REPLACE:
            if s in run.text:
                run.text = run.text.replace(s, r)
                n += 1
    # anything spanning runs -> rebuild the paragraph text
    if any(s in p.text for s, _ in REPLACE):
        new = p.text
        for s, r in REPLACE:
            new = new.replace(s, r)
        for run in list(p.runs):
            run.text = ""
        if p.runs:
            p.runs[0].text = new
        else:
            p.add_run(new)
        n += 1
    return n


def walk_paragraphs(container):
    for p in container.paragraphs:
        yield p
    for t in getattr(container, "tables", []):
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield p


d = docx.Document("OpenMDR_Report_V2.docx")
changed = 0
deleted = 0

# body + body tables
for p in walk_paragraphs(d):
    changed += fix_paragraph(p)

# headers / footers (all three header/footer kinds per section)
for sec in d.sections:
    for hf in (sec.header, sec.first_page_header, sec.even_page_header,
               sec.footer, sec.first_page_footer, sec.even_page_footer):
        for p in walk_paragraphs(hf):
            changed += fix_paragraph(p)

# delete template-instruction paragraphs
for p in list(d.paragraphs):
    if p.text.strip() in DELETE:
        p._element.getparent().remove(p._element)
        deleted += 1

# raw-XML pass: catches text inside text boxes (e.g. the Certificate page),
# which python-docx's paragraph iterator does not reach
from docx.oxml.ns import qn
txbox = 0
for t in d.element.body.iter(qn('w:t')):
    if t.text:
        new = t.text
        for s, r in REPLACE:
            new = new.replace(s, r)
        if new != t.text:
            t.text = new
            txbox += 1

d.save("OpenMDR_Report_V3.docx")
print(f"replacements applied: {changed}")
print(f"template paragraphs deleted: {deleted}")
print(f"raw w:t (textbox) replacements: {txbox}")
print("saved: OpenMDR_Report_V3.docx")
