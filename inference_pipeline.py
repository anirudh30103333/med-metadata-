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
    return _strip_footer_noise(raw_text)


# Lab-row patterns — tried in order; first match wins per line. The patterns
# accept commas, colons, parentheses, slashes and digits inside test names so
# real-world rows like "Protein, Total", "Alpha 1 globulin", "A : G Ratio" and
# "Cholesterol : HDL Ratio" all parse. Reference range and "Method:" trailing
# text are captured into the discard group and dropped.
_LAB_NAME = r'([A-Za-z][A-Za-z0-9 .,\(\)\/\-α-ωΑ-Ω][A-Za-z0-9 .,:\(\)\/\-α-ωΑ-Ω]*?)'
_LAB_VAL  = r'([\d][\d,]*\.?\d*)'
# Unit must start with a letter (or a unit symbol like %, µ, μ); never a digit.
# This rejects "0" being mis-captured as the unit on ratio rows like
# "Triglyceride/HDL Ratio 3.62 0 - 3.75".
_LAB_UNIT = r'([A-Za-z%µμ][\w\^\/\%µμ]*(?:\s*\/\s*[A-Za-z]\w*)?)'

_LAB_PATTERNS = [
    # 1. Colon-delimited: "Cholesterol Total : 196.54 mg/dL < 200 Desirable"
    re.compile(rf'^\s*{_LAB_NAME}\s*:\s*{_LAB_VAL}\s+{_LAB_UNIT}\b(?:\s+.*)?$'),
    # 2. Colon-delimited ratio (no unit): "A : G Ratio : 1.25 0.90 - 2.00"
    re.compile(rf'^\s*{_LAB_NAME}\s*:\s*{_LAB_VAL}(?:\s+[\d<>=].*)?$'),
    # 3. Whitespace-aligned: "Hemoglobin    12.8    g/dL    13.0 - 17.0"
    re.compile(rf'^\s*{_LAB_NAME}[ \t]{{2,}}{_LAB_VAL}[ \t]+{_LAB_UNIT}\b(?:[ \t]+.*)?$'),
    # 4. Single-space (collapsed PDF): "Protein, Total 7.31 g/dL 6.40 - 8.10"
    re.compile(rf'^\s*{_LAB_NAME}\s+{_LAB_VAL}\s+{_LAB_UNIT}\s+\d[\d.\-\s<>=]*$'),
    # 5. Single-space ratio (no unit): "A : G Ratio 1.25 0.90 - 2.00"
    re.compile(rf'^\s*{_LAB_NAME}\s+{_LAB_VAL}\s+\d[\d.\-\s<>=]*$'),
]

_LAB_NAME_REJECT = re.compile(
    r'^(?:Method|Print|Page|Date|Sample|Bill|Reg|Result|UHID|Reff|Ref'
    r'|Client|Reported|Status|Processed|Collected|Accepted|Sl\.?\s*No'
    r'|Test|Comments?|Interpretation|C\/o|Note|Nationality|Passport'
    # demographics that aren't lab tests
    r'|Name|Age|Gender|Sex|Patient|IP\/OP|Dr\.|Ref\.|Reff\.'
    # report metadata
    r'|Report|Final|Approval|Serum|Capillary|Electrophoresis)\b',
    re.IGNORECASE,
)


def _try_lab_patterns(line):
    """Try each lab pattern in order. Returns (name, value, unit) or None."""
    for pat in _LAB_PATTERNS:
        m = pat.match(line)
        if not m:
            continue
        name = m.group(1).strip().rstrip(':').strip()
        if not name or _LAB_NAME_REJECT.match(name):
            continue
        # Reject names that are pure punctuation or too short
        if len(name) < 2 or not re.search(r'[A-Za-z]', name):
            continue
        try:
            value = float(m.group(2).replace(',', ''))
            if value == int(value):
                value = int(value)
        except (ValueError, IndexError):
            continue
        unit = m.group(3).strip() if m.lastindex and m.lastindex >= 3 else ""
        return name, value, unit
    return None


def extract_with_regex(report_text):
    """
    Extract structured data from medical report text using regex patterns.
    This is the algorithmic/NLP approach — no LLM needed.
    Works well on structured lab reports with consistent formatting.
    """
    result = {
        "patient_info": {},
        "blood_tests": {},
        "radiology": {},
    }

    lines = report_text.strip().split('\n')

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
    patient_patterns = {
        "name":   r'(?:Patient\s*)?Name\s*[:\-]\s*([A-Za-z][^\n\t]*?)\s*(?=\s{2,}|\t|\s+(?:Bill\s*Date|UHID|Sample|Reg|Reff?\.?|Ref\.|Client|Reported|Status|Processed|Collected|Accepted|IP\/OP|Passport|Nationality|Age|Sex|Gender|Date|D\.O\.B|DOB|Result|Print)\b|\n|$)',
        "id":     r'(?:Patient\s*ID|UHID|Reg\.?\s*No\.?|Sample\s*ID)\s*[:\-]\s*([A-Za-z0-9\-]+)',
        "age":    r'Age\s*(?:\/\s*(?:Sex|Gender))?\s*[:\-]\s*(\d+)',
        "gender": r'(?:Gender|Sex)\s*[:\-]\s*([A-Za-z]+)',
        "date":   r'Date\s*(?:of\s*Report|Collected|Reported|Sample\s*Received)?\s*[:\-]\s*(.+)',
    }

    for key, pattern in patient_patterns.items():
        match = re.search(pattern, report_text, re.IGNORECASE | re.MULTILINE)
        if match:
            val = match.group(1).strip()
            if key == "age":
                val = int(val)
            result["patient_info"][key] = val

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
    # Multi-pattern pipeline: try each pattern in priority order against every
    # line. Handles four real-world formats:
    #   1. Whitespace-aligned (sample reports): "Hemoglobin    12.8    g/dL    13.0 - 17.0"
    #   2. Colon-delimited (Medivision): "Cholesterol Total : 196.54 mg/dL < 200 Desirable"
    #   3. Single-space collapsed (Spectrum SPE): "Protein, Total 7.31 g/dL 6.40 - 8.10"
    #   4. Ratios with no unit: "A : G Ratio 1.25 0.90 - 2.00"
    # Header/footer noise has already been filtered upstream by
    # _strip_footer_noise(); _LAB_NAME_REJECT is the per-line safety net.
    for raw_line in lines:
        hit = _try_lab_patterns(raw_line)
        if hit is None:
            continue
        test_name_clean, value, unit = hit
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
