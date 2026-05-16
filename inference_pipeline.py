"""
Inference Pipeline — Medical Report Metadata Extraction
========================================================
Uses the fine-tuned Llama LoRA adapter to understand medical report text
and extract structured tags + values.

The LLM is used ONLY for NLP understanding (extracting key-value pairs).
DOM generation is handled separately by dom_generator.py (algorithmic logic).

Includes a MOCK MODE that uses regex-based extraction so the rest of the
pipeline can run without GPU access.
"""

import os
import re
import json
import sys

# ──────────────────────────────────────────────────────────────────────
#  CONFIGURATION
# ──────────────────────────────────────────────────────────────────────
MODEL_ID = "meta-llama/Llama-3.2-3B-Instruct"
ADAPTER_DIR = os.path.join(os.path.dirname(__file__), "llama3-medical-lora")

# Auto-detect GPU. Callers (main.py, CLI) can still force via use_llm=True/False.
def _gpu_available():
    try:
        import torch
        return torch.cuda.is_available()
    except Exception:
        return False

USE_GPU = _gpu_available()

SYSTEM_PROMPT = (
    "You are a medical laboratory report extraction engine. "
    "Given raw text from a medical document, extract ALL medical values, "
    "lab results, clinical measurements, and patient demographic information. "
    "Return the output strictly as a JSON object. "
    "The JSON should have these top-level keys where applicable: "
    "'patient_info' (dict with name, id, age, gender, date), "
    "'blood_tests' (dict of test_name: {value, unit}), "
    "'radiology' (dict of modality: {findings, impression}). "
    "Use standard medical term names. Include numeric values as numbers, not strings. "
    "Do NOT add commentary or explanations. Return ONLY valid JSON."
)


# ──────────────────────────────────────────────────────────────────────
#  GPU-BASED LLM INFERENCE
# ──────────────────────────────────────────────────────────────────────

_model = None
_tokenizer = None


def load_model():
    """Load the base model + LoRA adapter. Only call if USE_GPU is True."""
    global _model, _tokenizer
    if _model is not None:
        return _model, _tokenizer

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel

    print("Loading tokenizer...")
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
    if _tokenizer.pad_token is None:
        _tokenizer.pad_token = _tokenizer.eos_token

    print("Loading base model in 8-bit...")
    bnb_config = BitsAndBytesConfig(
        load_in_8bit=True,
        llm_int8_enable_fp32_cpu_offload=True,
    )
    base_model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        quantization_config=bnb_config,
        device_map="auto",
        torch_dtype=torch.float16,
        trust_remote_code=True,
        low_cpu_mem_usage=True,
    )

    print(f"Loading LoRA adapter from {ADAPTER_DIR}...")
    _model = PeftModel.from_pretrained(base_model, ADAPTER_DIR)
    _model.eval()
    print("Model loaded successfully.")
    return _model, _tokenizer


def extract_with_llm(report_text):
    """
    Use the fine-tuned LLM to extract structured data from report text.
    Returns a dict with extracted information.
    """
    import torch

    model, tokenizer = load_model()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": report_text},
    ]

    input_ids = tokenizer.apply_chat_template(
        messages, return_tensors="pt"
    ).to(model.device)

    with torch.no_grad():
        output = model.generate(
            input_ids,
            max_new_tokens=1024,
            temperature=0.1,       # low temp for deterministic extraction
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )

    # Decode only the generated tokens (skip the prompt)
    generated = output[0][input_ids.shape[1]:]
    response = tokenizer.decode(generated, skip_special_tokens=True)

    # Try to parse JSON from the response
    try:
        # Find JSON in the response (model might add extra text)
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except json.JSONDecodeError:
        pass

    print(f"WARNING: Could not parse LLM output as JSON. Raw output:\n{response[:500]}")
    return {"raw_output": response, "parse_error": True}


# ──────────────────────────────────────────────────────────────────────
#  MOCK MODE — Regex-based extraction (no GPU needed)
# ──────────────────────────────────────────────────────────────────────

_FOOTER_NOISE_RE = re.compile(
    r'^\s*(?:'
    r'Page\s+\d+\s+of\s+\d+'
    r'|Printed?\s+(?:By|On)\s*[:\-]'
    r'|Print\s*Dt\s*\/'
    r'|Note\s*[:\-]\s*L\/H'
    r'|\*+\s*END\s+OF\s+(?:THE\s+)?REPORT\s*\*+'
    r'|Tejas\s+Arcade'
    r'|Medivision\s+House'
    r'|Head\s+Office'
    r'|CIN\s*[:\-]'
    r'|Phone\s*[:\-]\s*04'
    r'|Dr\.\s*[A-Z][a-z]+\s+[A-Z]'              # signing pathologist line
    r'|Test\s+Name\s+Result\s+Unit'             # tabular header
    r'|Test\s+Result\s+Unit\s+Reference'        # tabular header (Medivision)
    r'|BIOCHEMISTRY\s*-\s*ROUTINE'
    r'|LIPID\s+PROFILE\s*$'
    r'|LABORATORY\s+TEST\s+REPORT'
    r'|TEST\s+REPORT\s*$'
    r'|Sample\s+Type\s*:'
    r'|Method\s*:'                               # method-of-measurement lines
    r'|Comments?\s*:'
    r'|Interpretation\s*:'
    r'|Reg\.?\s*No\.?\s*[:\-]'
    r'|UHID\s*[:\-]'
    r'|Sample\s+ID\s*[:\-]'
    r'|Reff?\.?\s*By\s*Dr\.?\s*[:\-]'
    r'|Ref\.?\s*By\s*Dr\.?\s*[:\-]'
    r'|Bill\s+Date\s*[:\-]'
    r'|Sample\s+Col\.?\s+Date\s*[:\-]'
    r'|Result\s+Date\s*[:\-]'
    r'|Reg\.?\s*Date\s*[:\-]'
    r'|Collection\s*[:\-]'
    r'|Collected\s+At\s*[:\-]'
    r'|Accepted\s*[:\-]'
    r'|Reported\s*[:\-]'
    r'|Status\s*[:\-]'
    r'|Processed\s+At\s*[:\-]'
    r'|Client\s+Name\s*[:\-]'
    r'|Passport\s+No\s*[:\-]'
    r'|Nationality\s*[:\-]'
    r'|IP\/OP\s+No\s*[:\-]'
    r'|Report\s+Status\s*[:\-]'
    r'|C\/o\s*[:\-]'
    r'|These\s+examinations?\s+had\s+been\s+done'
    r'|MD\s+Pathology'
    r'|Consultant\s+Pathologist'
    r')',
    re.IGNORECASE,
)


def _strip_footer_noise(text):
    """Remove header/footer/method lines that pollute regex extraction."""
    cleaned = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if _FOOTER_NOISE_RE.match(stripped):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def extract_pdf_text(file_bytes):
    """Extract text from a PDF byte string. Prefers pdfplumber (preserves
    column layout); falls back to PyPDF2 when pdfplumber is unavailable.

    Returns plain text with header/footer noise stripped.
    """
    import io
    raw_text = ""
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            raw_text = "\n".join((p.extract_text() or "") for p in pdf.pages)
    except ImportError:
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            raw_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        except Exception as e:
            print(f"PDF extraction failed (PyPDF2 fallback): {e}")
            return ""
    except Exception as e:
        print(f"pdfplumber failed, trying PyPDF2: {e}")
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            raw_text = "\n".join(p.extract_text() or "" for p in reader.pages)
        except Exception as e2:
            print(f"PyPDF2 fallback also failed: {e2}")
            return ""
    
    # Strip null bytes that PDF parsers sometimes emit for checkboxes/fonts
    raw_text = raw_text.replace('\x00', ' ').replace('\u0000', ' ')
    
    return _strip_footer_noise(raw_text)


# Lab-row patterns — tried in order; first match wins per line. The patterns
# accept commas, colons, parentheses, slashes and digits inside test names so
# real-world rows like "Protein, Total", "Alpha 1 globulin", "A : G Ratio" and
# "Cholesterol : HDL Ratio" all parse. Names may optionally start with a
# digit-hyphen prefix to support "25-Hydroxy Vitamin D", "5-HIAA",
# "1,25-Dihydroxyvitamin D" etc. Patterns 1-6 are deterministic; Pattern 7 is
# an ultra-permissive last-resort gated behind structural validators that
# reject dates, phone numbers, address rows, and other non-lab tokens.
_LAB_NAME = r'((?:\d[\d,]*\-)?[A-Za-z][A-Za-z0-9 .,\(\)\/\-α-ωΑ-Ω][A-Za-z0-9 .,:\(\)\/\-α-ωΑ-Ω]*?)'
_LAB_VAL  = r'([\d][\d,]*\.?\d*)'
# Unit must start with a letter (or a unit symbol like %, µ, μ); never a digit.
# This rejects "0" being mis-captured as the unit on ratio rows like
# "Triglyceride/HDL Ratio 3.62 0 - 3.75". Periods inside the unit are allowed
# so compound units like "mL/min/1.73m2" (eGFR), "kU.IgG/L" survive intact.
_LAB_UNIT = r'([A-Za-z%µμ][\w\^\/\%µμ\-\.]*(?:\s*\/\s*[A-Za-z\d][\w\.\-\/]*)?)'

_LAB_PATTERNS = [
    # 1. Colon-delimited: "Cholesterol Total : 196.54 mg/dL < 200 Desirable"
    re.compile(rf'^\s*{_LAB_NAME}\s*:\s*{_LAB_VAL}\s+{_LAB_UNIT}\b(?:\s+.*)?$'),
    # 2. Colon-delimited ratio (no unit): "A : G Ratio : 1.25 0.90 - 2.00"
    re.compile(rf'^\s*{_LAB_NAME}\s*:\s*{_LAB_VAL}(?:\s+[\d<>=].*)?$'),
    # 3. Whitespace-aligned: "Hemoglobin    12.8    g/dL    13.0 - 17.0"
    re.compile(rf'^\s*{_LAB_NAME}[ \t]{{2,}}{_LAB_VAL}[ \t]+{_LAB_UNIT}\b(?:[ \t]+.*)?$'),
    # 4. Single-space WITH explicit ref-range tail: "Alpha 1 globulin 0.23 g/dL 0.20 - 0.40"
    # The trailing digit-anchor forces the regex to greedily extend the name
    # past embedded digits (the "1" in "Alpha 1 globulin"), so the actual
    # value-unit pair is correctly the one immediately before the ref range.
    re.compile(rf'^\s*{_LAB_NAME}\s+{_LAB_VAL}\s+{_LAB_UNIT}\s+\d[\d.\-\s<>=]*$'),
    # 5. Tab-separated: "Hemoglobin\t12.8\tg/dL\t13.0-17.0"
    re.compile(rf'^\s*{_LAB_NAME}\t+{_LAB_VAL}\t+{_LAB_UNIT}(?:\t+.*)?$'),
    # 6. Single-space with unit, NO ref-range tail: "Hemoglobin 12.8 g/dL"
    # Tried after the strict-ref-range Pattern 4 so rows where the ref range
    # is present are anchored correctly by Pattern 4; rows that omit it fall
    # through to here and are still captured.
    re.compile(rf'^\s*{_LAB_NAME}\s+{_LAB_VAL}\s+{_LAB_UNIT}(?:\b.*)?$'),
    # 7. Single-space ratio rows — only if the name contains "Ratio" or "/"
    # so generic "Page 1" / "Visit 5" don't false-match.
    re.compile(rf'^\s*((?:[A-Za-z][^\n\t]*?(?:Ratio|\/)[^\n\t]*?))\s+{_LAB_VAL}(?:\s+.*)?$',
               re.IGNORECASE),
]

# Pattern 7 — last-resort ultra-permissive fallback. Caught matches go through
# the full structural validator gauntlet in _validate_fallback_match() before
# being accepted, so the false-positive surface stays small. Allows an optional
# digit-hyphen prefix like "25-Hydroxy" or "5-HIAA".
_LAB_FALLBACK = re.compile(
    r'^\s*((?:\d[\d,]*\-)?[A-Za-z][A-Za-z0-9 ,.\-/()α-ωΑ-Ω\']{1,60}?)'   # name
    r'\s+'
    r'([\d][\d,]*\.?\d*)'                                  # value
    r'(?:\s+([A-Za-z%µμ][\w\^\/\%µμ\-]{0,15}))?'           # optional unit
    r'(?:\s+.*)?$'
)

# Header-keyword set — used as a structural validator. Reject the row when the
# FIRST whitespace-delimited word of the captured name is one of these. Real
# lab tests effectively never begin with one of these words ("Liver Function
# Test", "Vitamin B12", "C-Reactive Protein" all start with non-keyword words),
# so this catches header rows like "Name : ...", "Bill Date : ...",
# "Sample ID : ..." without sacrificing legitimate test names.
_NAME_HEADER_KEYWORDS = {
    "name", "method", "print", "printed", "page", "date", "sample", "bill",
    "reg", "uhid", "reff", "client", "reported", "processed", "collected",
    "accepted", "interpretation", "nationality", "passport", "age", "gender",
    "sex", "patient", "ipop", "ref", "final", "approval", "address", "phone",
    "mobile", "email", "pin", "zip", "mrn", "visit", "encounter", "hospital",
    "city", "state", "country", "doctor", "dr", "tel", "fax", "branch",
    "department", "lab", "laboratory", "received", "registered",
    "comments", "comment", "note",
    # NOTE: "fasting", "status", "specimen" are NOT keywords — they begin
    # legitimate test names like "Fasting Glucose", "Iron Status", "Specimen
    # Quality". A row containing only these words with a value (e.g.
    # "Specimen: Serum") falls through to the value-parse check which rejects
    # non-numeric values anyway.
}

# Date / time detector — used by Pattern 7's validator to drop rows like
# "Date 17-Apr-2026" where the matched value is part of a date, not a lab number.
_DATE_LIKE = re.compile(
    r'\d{1,2}[-/.][A-Za-z\d]+[-/.]\d{2,4}'          # 17-Apr-2026, 17/04/2026
    r'|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}'                # 2026-04-17
    r'|\d{1,2}:\d{2}(?::\d{2})?'                     # 06:29 or 06:29:00
)


def _name_looks_like_header(name):
    """True if the captured name *starts* with a metadata keyword like 'Page',
    'Bill', 'Date', 'Name', etc. Real lab tests do not begin with these words,
    so a row whose first token is a header keyword is treated as metadata.
    Test names containing a keyword later in the name — 'Liver Function Test',
    'C-Reactive Protein Status' — pass through because the FIRST word is the
    distinguishing biochemistry word, not a metadata word."""
    if not name:
        return True
    words = [w for w in re.split(r'[\s:./\-]+', name.lower()) if w]
    if not words:
        return True
    return words[0] in _NAME_HEADER_KEYWORDS


def _validate_fallback_match(name, value, unit, raw_line):
    """Structural validators for Pattern 7. Returns the rejection reason as a
    string, or None if the match is acceptable."""
    # 1. Value plausibility — lab numbers rarely exceed 10^6 even in absolute
    # cell counts; phone numbers and IDs typically exceed this.
    try:
        v = float(value.replace(',', '')) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        return "value_unparseable"
    if abs(v) > 1e7:
        return "value_too_large"
    # 2. Date / time presence in the raw line → the "value" is part of a date.
    if _DATE_LIKE.search(raw_line):
        return "looks_like_date"
    # 3. Name sanity — at least 3 letters, not entirely uppercase if > 12 chars
    # (long ALL-CAPS spans are usually section headers like "BIOCHEMISTRY").
    letter_count = sum(1 for c in name if c.isalpha())
    if letter_count < 3:
        return "short_name"
    if len(name) > 12 and name.isupper():
        return "all_caps_header"
    if _name_looks_like_prose(name):
        return "looks_like_prose"
    # 4. Unit sanity — if provided, must start with letter or a unit symbol.
    if unit and unit[0] not in "%µμ" and not unit[0].isalpha():
        return "bad_unit"
    # 5. Whole-word keyword check — single-keyword names like "Page" reject.
    if _name_looks_like_header(name):
        return "header_keyword"
    # 6. If no unit AND value is suspicious (large integer ≥ 5 digits with no
    # decimal point), it's likely a phone / ID / PIN, not a lab measurement.
    if not unit and isinstance(value, str):
        digits_only = value.replace(',', '').replace('.', '')
        if digits_only.isdigit() and len(digits_only) >= 6 and '.' not in value:
            return "looks_like_id"
    return None


def _name_looks_like_prose(name):
    """True if the captured name looks like sentence prose rather than a lab
    test name. Real test names are short (≤ 8 words), start with a capital
    letter / digit / Greek letter / lowercase-then-uppercase abbreviation
    (eGFR, iCa, pH), and don't contain English connectives like 'and'/'the'/
    'of' which signal mid-sentence prose.

    Used by the loose-fit patterns (Pattern 6 onwards) to drop interpretation
    paragraphs that contain "<words> <number> <unit>" deep in a sentence.
    """
    if not name:
        return True
    # Length cap — real test names rarely exceed 60 chars / 8 words.
    if len(name) > 60:
        return True
    words = name.split()
    if len(words) > 8:
        return True
    # First word must be uppercase / digit / Greek / abbreviation. An
    # abbreviation is a short first-word that contains at least one uppercase
    # letter (eGFR has 'G', 'F', 'R' uppercase). A lowercase-only first word
    # ("monitoring", "increase", "the") means we're mid-sentence prose.
    first_word = words[0]
    fc = first_word[0]
    if fc.isupper() or fc.isdigit() or 'Α' <= fc <= 'ω':
        pass  # acceptable
    elif fc.isalpha() and any(c.isupper() for c in first_word) and len(first_word) <= 10:
        pass  # acceptable abbreviation like "eGFR", "pH", "iCa"
    else:
        return True
    # Common sentence connectives appearing INSIDE the name are a strong
    # sentence-prose signal. Real test names don't contain "and the of by to".
    lowered = ' ' + name.lower() + ' '
    for connective in (' and ', ' the ', ' of ', ' by ', ' to ', ' with ',
                       ' from ', ' for ', ' considered ', ' increase ',
                       ' decrease ', ' include ', ' detect ', ' in ', ' on ', 
                       ' at ', ' is ', ' are ', ' was ', ' were ', ' within ', 
                       ' available ', ' after ', ' taken '):
        if connective in lowered:
            return True
    return False


# Pattern indices for which the prose-validator is applied. Patterns 1-5 are
# anchored to structural cues (colons, 2+ spaces, tabs, ref-range tails) that
# make sentence-prose false-matches very unlikely; Pattern 6 onwards are
# permissive enough that they need the prose check.
_PROSE_VALIDATED_PATTERNS = {6, 7}


def _try_lab_patterns(line, diagnostics=None):
    """Try each lab pattern (1-7 deterministic with structural validators,
    then Pattern 8 fallback). Returns (name, value, unit, pattern_index) or None.

    If `diagnostics` is supplied, rejection reasons are counted into
    diagnostics["rejected"][reason] and the first 5 rejected lines are recorded
    into diagnostics["sample_rejections"] for dashboard surfacing.
    """
    # ── Patterns 1-7: deterministic, but loose ones get the prose validator ──
    for idx, pat in enumerate(_LAB_PATTERNS, start=1):
        m = pat.match(line)
        if not m:
            continue
        name = m.group(1).strip().rstrip(':').strip()
        if _name_looks_like_header(name):
            if diagnostics is not None:
                diagnostics["rejected"]["header_keyword"] += 1
            continue
        if len(name) < 2 or not re.search(r'[A-Za-z]', name):
            if diagnostics is not None:
                diagnostics["rejected"]["short_name"] += 1
            continue
        if idx in _PROSE_VALIDATED_PATTERNS and _name_looks_like_prose(name):
            if diagnostics is not None:
                diagnostics["rejected"]["looks_like_prose"] = \
                    diagnostics["rejected"].get("looks_like_prose", 0) + 1
            continue
        try:
            value = float(m.group(2).replace(',', ''))
            if value == int(value):
                value = int(value)
        except (ValueError, IndexError):
            if diagnostics is not None:
                diagnostics["rejected"]["value_unparseable"] += 1
            continue
        unit = m.group(3).strip() if m.lastindex and m.lastindex >= 3 else ""
        return name, value, unit, idx

    # ── Pattern 7: ultra-permissive fallback with structural validators ──
    m = _LAB_FALLBACK.match(line)
    if m:
        name = m.group(1).strip().rstrip(':').strip()
        raw_value = m.group(2)
        unit = (m.group(3) or "").strip()
        reason = _validate_fallback_match(name, raw_value, unit, line)
        if reason is None:
            try:
                value = float(raw_value.replace(',', ''))
                if value == int(value):
                    value = int(value)
            except ValueError:
                if diagnostics is not None:
                    diagnostics["rejected"]["value_unparseable"] += 1
                return None
            return name, value, unit, 7
        if diagnostics is not None:
            diagnostics["rejected"][reason] = diagnostics["rejected"].get(reason, 0) + 1

    if diagnostics is not None:
        diagnostics["rejected"]["no_pattern_match"] += 1
        # Record first 5 unmatched lines for the dashboard — but only lines
        # that genuinely *look* like a data row (contain both a letter and a
        # digit). Pure header / prose lines would just be noise in the warning.
        if len(diagnostics["sample_rejections"]) < 5:
            stripped = line.strip()
            if stripped and re.search(r'[A-Za-z]', stripped) \
                    and re.search(r'\d', stripped):
                diagnostics["sample_rejections"].append(stripped[:160])
    return None


def extract_with_regex(report_text):
    """
    Extract structured data from medical report text using regex patterns.
    This is the algorithmic/NLP approach — no LLM needed.
    Works well on structured lab reports with consistent formatting.

    The returned dict also carries `_extraction_diagnostics` — counts of
    candidate lines, rejection reasons, and a sample of unmatched lines — so
    the dashboard can surface *why* extraction underperformed on a given PDF
    instead of silently producing an empty result.
    """
    # Sanitize null bytes
    report_text = report_text.replace('\x00', ' ').replace('\u0000', ' ')

    lines = report_text.strip().split('\n')
    diagnostics = {
        "text_chars": len(report_text),
        "line_count": len(lines),
        "candidate_lines": 0,
        "matched_lines":   0,
        "rejected": {
            "header_keyword":    0,
            "short_name":        0,
            "value_unparseable": 0,
            "value_too_large":   0,
            "looks_like_date":   0,
            "looks_like_prose":  0,
            "all_caps_header":   0,
            "bad_unit":          0,
            "looks_like_id":     0,
            "no_pattern_match":  0,
        },
        "patterns_used":    [],
        "sample_rejections": [],
    }
    result = {
        "patient_info": {},
        "blood_tests": {},
        "radiology": {},
        "_extraction_diagnostics": diagnostics,
    }

    # ── Patient Demographics ──────────────────────────────────────
    # Order matters: try the more specific combined patterns first, then fall
    # back to single-field captures. Both "Patient Name : X" and the looser
    # "Name : X" forms are accepted; both "Sex" and "Gender" are accepted.
    # Name capture stops at either: 2+ whitespace (next sibling column), a
    # tab/space followed by a known sibling field name, or end-of-line. The
    # `[^\n]+?` and the MULTILINE-aware terminator together handle:
    #   - `Patient Name: John Doe` (newline-terminated)
    #   - `Patient Name:\tJohn Doe\n` (tab + newline)
    #   - `Name : MR. SURESH M C Bill Date : 17-Apr-2026` (Bill Date sibling)
    #   - `Name : MR.SURESH Sample ID : 10250067351` (Sample ID sibling)
    # The "name" terminator uses a *generic* lookahead: stop at 3+ spaces (next
    # column), a tab, any "Field :"-style sibling on the same line, or EOL.
    # This replaces the previous closed-list lookahead that required the next
    # field to be a known keyword (Bill Date / UHID / etc.). New PDFs whose
    # sibling fields are e.g. "Address :" or "Phone :" now terminate correctly.
    # Name terminator combines two strategies:
    #   (a) 2+ spaces / tab / newline / end-of-text — handles aligned-column
    #       PDFs ("Name: John Doe   Address: ...") where whitespace marks the
    #       column boundary;
    #   (b) a closed list of common sibling field names with optional
    #       multi-word prefixes ("Bill Date :", "Sample Col. Date :") — handles
    #       single-spaced PDFs ("Name : MR. SURESH M C Bill Date : ...") where
    #       the only signal is the next keyword.
    # The closed list is intentionally generous; an unknown sibling field name
    # appearing with single-space separation will be captured as part of the
    # name, but real PDFs nearly always use either 2+ spaces or one of the
    # listed keywords.
    _SIBLING_KEYWORDS = (
        r'(?:'
        r'Bill\s+Date|Sample\s+(?:ID|Col(?:lection)?|Type|Received)|UHID|MRN'
        r'|Reg\.?\s*(?:No|Date|\.\s*No\.?)?|Patient\s+ID|Patient\s+Number'
        r'|Reff?\.?\s*By(?:\s+Dr\.?)?|Ref(?:erring)?\.?\s*(?:By|Doctor|Dr\.?)?'
        r'|Client(?:\s+Name)?|Reported|Status|Processed|Collected|Accepted'
        r'|Collection|IP\/OP|Passport|Nationality|Age|Sex|Gender|DOB|D\.O\.B'
        r'|Date(?:\s+of\s+(?:Birth|Report|Collection))?|D\.O\.B\.?'
        r'|Result(?:\s+Date)?|Print(?:ed)?(?:\s+By|\s+On)?|Print\s+Dt'
        r'|Note|Comments?|Interpretation|C\/o|Address|Phone|Mobile|Email'
        r'|Tel(?:ephone)?|Fax|Pin(?:\s*code)?|Zip|MRN|Visit|Encounter'
        r'|Hospital|Branch|Department|Lab(?:oratory)?|Insurance|Insurer'
        r'|Doctor|Dr\.?|Time|Specimen|Fasting|Final|Approval'
        r'|Report\s+(?:Status|Date|No|Number)|Sample\s+No|Bill\s+No'
        r')'
    )
    patient_patterns = {
        "name": (
            r'(?:Patient\s*)?Name\s*[:\-]\s*'
            r'([A-Za-z][^\n\t]*?)'
            r'\s*(?='
            r'\s{2,}'                              # 2+ spaces → next column
            r'|\t'                                 # tab → next column
            + r'|\s+' + _SIBLING_KEYWORDS + r'\b'  # known sibling keyword
            + r'|\n|$'
            + r')'
        ),
        "id":     r'(?:Patient\s*ID|UHID|Reg\.?\s*No\.?|Sample\s*ID|MRN)\s*[:\-]\s*([A-Za-z0-9\-]+)',
        "age":    r'Age\s*(?:\/\s*(?:Sex|Gender))?\s*[:\-]\s*(\d+)',
        "gender": r'(?:Gender|Sex)\s*[:\-]\s*([A-Za-z]+)',
        "date":   r'Date\s*(?:of\s*Report|Collected|Reported|Sample\s*Received)?\s*[:\-]\s*(.+?)(?=\n|$)',
    }

    for key, pattern in patient_patterns.items():
        match = re.search(pattern, report_text, re.IGNORECASE | re.MULTILINE)
        if match:
            val = match.group(1).strip()
            if key == "age":
                val = int(val)
            result["patient_info"][key] = val

    # Alternate name forms — tried only if the primary "Name :" pattern missed.
    # Bare "Patient :" is tried BEFORE the title-prefix form so a multi-line
    # report like "Dr. R. Mehta\nPatient: Asha Verma" picks the patient (Asha)
    # rather than the doctor (Mehta).
    if "name" not in result["patient_info"]:
        # Bare "Patient :" form (no "Name" keyword). Excludes "Patient ID/UHID".
        bare_patient = re.search(
            r'^\s*Patient\s*[:\-](?!\s*(?:ID|UHID|Number|No))\s*'
            r'([A-Za-z][^\n\t]+?)\s*(?=\n|$)',
            report_text, re.IGNORECASE | re.MULTILINE,
        )
        if bare_patient:
            result["patient_info"]["name"] = bare_patient.group(1).strip()
    if "name" not in result["patient_info"]:
        # Title-prefix form: "Mr. John Doe", "Mrs. Asha Verma" on its own line.
        # "Dr." is intentionally excluded — Dr. lines are the referring
        # physician, not the patient.
        title_form = re.search(
            r'^\s*(?:Mr\.?|Mrs\.?|Ms\.?|Miss)\s+([A-Z][A-Za-z .]+?)\s*(?=\n|,|\(|$)',
            report_text, re.IGNORECASE | re.MULTILINE,
        )
        if title_form:
            result["patient_info"]["name"] = title_form.group(1).strip()

    if "name" not in result["patient_info"]:
        # Orange Health style: "Aryan Nair Reported on" or "Aryan Nair Report Ref..."
        orange_health = re.search(
            r'^\s*([A-Z][A-Za-z \.]+?)\s+(?:Reported\s*on|Report\s*Ref)',
            report_text, re.IGNORECASE | re.MULTILINE
        )
        if orange_health:
            result["patient_info"]["name"] = orange_health.group(1).strip()

    # Combined "Age / Sex : 64 Years / Male" — fills anything still missing.
    # Also accepts "Gender" instead of "Sex" (Spectrum reviewer-PDF style).
    combined = re.search(
        r'Age\s*\/\s*(?:Sex|Gender)\s*[:\-]\s*(\d+)\s*(?:Years?|Yrs?|Y)?\s*\/\s*([A-Za-z]+)',
        report_text, re.IGNORECASE
    )
    if combined:
        result["patient_info"].setdefault("age", int(combined.group(1)))
        result["patient_info"].setdefault("gender", combined.group(2).strip())

    # Medivision form: "Age : 55 Y(s) \Male" (backslash separator, Y(s) suffix).
    medivision_age = re.search(
        r'Age\s*[:\-]\s*(\d+)\s*Y\(s\)\s*[\\/]\s*([A-Za-z]+)',
        report_text, re.IGNORECASE
    )
    if medivision_age:
        result["patient_info"].setdefault("age", int(medivision_age.group(1)))
        result["patient_info"].setdefault("gender", medivision_age.group(2).strip())

    # ── Lab Test Results ──────────────────────────────────────────
    # Multi-pattern pipeline: try each of Patterns 1-6 in priority order;
    # if none match, Pattern 7 (ultra-permissive fallback) is tried with
    # structural validators that reject dates, IDs, addresses, and headers.
    # Every drop is counted into `diagnostics["rejected"]` so the dashboard
    # can explain why a fresh PDF produced sparse output.
    for raw_line in lines:
        # A "candidate line" looks like it COULD be a data row — has both
        # letters and digits. This is the denominator for the diagnostics:
        # if candidate_lines > 0 but matched_lines == 0, the formats are
        # unfamiliar; if candidate_lines == 0, the PDF is unstructured prose.
        if re.search(r'[A-Za-z]', raw_line) and re.search(r'\d', raw_line):
            diagnostics["candidate_lines"] += 1
        hit = _try_lab_patterns(raw_line, diagnostics)
        if hit is None:
            continue
        test_name_clean, value, unit, pattern_idx = hit
        diagnostics["matched_lines"] += 1
        diagnostics["patterns_used"].append(pattern_idx)
        # Don't overwrite an earlier hit for the same name on the same report
        # (the Spectrum PDF repeats its header on every page).
        result["blood_tests"].setdefault(test_name_clean, {
            "value": value,
            "unit": unit,
        })

    # ── Radiology Findings ────────────────────────────────────────
    # Modality patterns use word boundaries, not line anchors, so compound
    # headers like "RADIOLOGY REPORT - CHEST X-RAY (PA VIEW)" still match.
    radiology_types = {
        'x-ray':      r'\b(?:CHEST\s+X[-\s]?RAY|X[-\s]?RAY)\b',
        'ct':         r'\b(?:CT\s+SCAN|COMPUTED\s+TOMOGRAPHY)\b',
        'mri':        r'\b(?:MRI|MAGNETIC\s+RESONANCE)\b',
        'ecg':        r'\b(?:ECG|EKG|ELECTROCARDIOGRAM)\b',
        'ultrasound': r'\bULTRASOUND\b',
    }

    findings_match = re.search(
        r'FINDINGS\s*:\s*(.*?)(?=(?:IMPRESSION\s*:|NOTES\s*:|COMPLETE\s+BLOOD|PATIENT\s+INFORMATION|\Z))',
        report_text, re.DOTALL | re.IGNORECASE,
    )
    impression_match = re.search(
        r'IMPRESSION\s*:\s*(.*?)(?=(?:NOTES\s*:|COMPLETE\s+BLOOD|PATIENT\s+INFORMATION|FINDINGS\s*:|\Z))',
        report_text, re.DOTALL | re.IGNORECASE,
    )
    findings_text = findings_match.group(1).strip() if findings_match else ""
    impression_text = impression_match.group(1).strip() if impression_match else ""

    for modality, pattern in radiology_types.items():
        if re.search(pattern, report_text, re.IGNORECASE):
            result["radiology"][modality] = {
                "findings": findings_text,
                "impression": impression_text,
            }
            break  # avoid matching the same report as multiple modalities

    return result


# ──────────────────────────────────────────────────────────────────────
#  PUBLIC API
# ──────────────────────────────────────────────────────────────────────

def extract_metadata(report_text, use_llm=None):
    """
    Extract structured metadata from a medical report.

    Args:
        report_text: raw text of the medical report
        use_llm: True = use fine-tuned LLM, False = regex, None = auto-detect

    Returns:
        dict with keys: patient_info, blood_tests, radiology
    """
    if use_llm is None:
        use_llm = USE_GPU

    if use_llm:
        if not _gpu_available():
            print("  [warn] --use-llm requested but no GPU detected; falling back to regex.")
            return extract_with_regex(report_text)
        if not os.path.isdir(ADAPTER_DIR):
            print(f"  [warn] LoRA adapter not found at {ADAPTER_DIR}; falling back to regex.")
            return extract_with_regex(report_text)
        print("  Using LLM for extraction...")
        return extract_with_llm(report_text)
    else:
        print("  Using regex-based extraction (mock mode)...")
        return extract_with_regex(report_text)


def process_report_file(filepath, use_llm=None):
    """Read a report file and extract metadata."""
    print(f"\nProcessing: {os.path.basename(filepath)}")
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()
    return extract_metadata(text, use_llm)


def process_all_reports(report_dir, use_llm=None):
    """
    Process all .txt report files in a directory.
    Returns a list of (filename, extracted_data) tuples.
    """
    results = []
    if not os.path.isdir(report_dir):
        print(f"ERROR: Directory not found: {report_dir}")
        return results

    for fname in sorted(os.listdir(report_dir)):
        if fname.endswith('.txt'):
            fpath = os.path.join(report_dir, fname)
            data = process_report_file(fpath, use_llm)
            results.append((fname, data))

    return results


# ──────────────────────────────────────────────────────────────────────
#  STANDALONE TEST
# ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    report_dir = os.path.join(os.path.dirname(__file__), "sample_reports")
    results = process_all_reports(report_dir, use_llm=False)

    print("\n" + "=" * 60)
    print("  EXTRACTION RESULTS")
    print("=" * 60)

    for fname, data in results:
        print(f"\n{'─' * 60}")
        print(f"  {fname}")
        print(f"{'─' * 60}")

        if data.get("patient_info"):
            pi = data["patient_info"]
            print(f"  Patient: {pi.get('name', 'N/A')} | ID: {pi.get('id', 'N/A')} "
                  f"| Age: {pi.get('age', 'N/A')} | Gender: {pi.get('gender', 'N/A')}")

        if data.get("blood_tests"):
            print(f"  Blood tests found: {len(data['blood_tests'])}")
            for test, info in data["blood_tests"].items():
                print(f"    {test:30s} = {info['value']} {info['unit']}")

        if data.get("radiology"):
            print(f"  Radiology modalities: {list(data['radiology'].keys())}")

    print(f"\nTotal reports processed: {len(results)}")
