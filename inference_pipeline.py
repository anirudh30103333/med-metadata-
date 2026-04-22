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
    patient_patterns = {
        "name":   r'Patient\s*Name\s*[:\-]\s*(.+)',
        "id":     r'Patient\s*ID\s*[:\-]\s*(.+)',
        "age":    r'Age\s*(?:\/\s*Sex)?\s*[:\-]\s*(\d+)',
        "gender": r'(?:Gender|Sex)\s*[:\-]\s*([A-Za-z]+)',
        "date":   r'Date\s*(?:of\s*Report|Collected|Reported|Sample\s*Received)?\s*[:\-]\s*(.+)',
    }

    for key, pattern in patient_patterns.items():
        match = re.search(pattern, report_text, re.IGNORECASE)
        if match:
            val = match.group(1).strip()
            if key == "age":
                val = int(val)
            result["patient_info"][key] = val

    # Combined "Age / Sex : 64 Years / Male" pattern — fills in anything still missing
    combined = re.search(
        r'Age\s*\/\s*Sex\s*[:\-]\s*(\d+)\s*(?:Years?|Yrs?)?\s*\/\s*([A-Za-z]+)',
        report_text, re.IGNORECASE
    )
    if combined:
        result["patient_info"].setdefault("age", int(combined.group(1)))
        result["patient_info"].setdefault("gender", combined.group(2).strip())

    # ── Lab Test Results ──────────────────────────────────────────
    # Pattern: TestName   Value   Unit   RefRange
    # Handles various formats seen in medical reports
    lab_pattern = re.compile(
        r'^[ \t]*'
        r'([\w \t\(\)\-\/\.]+?)'    # test name (greedy but lazy, space/tabs only)
        r'[ \t]{2,}'                # at least 2 spaces/tabs separator
        r'([\d][\d,]*\.?\d*)'      # numeric value (allows commas: 9,200 or 1,68,000)
        r'[ \t]+'                   # separator
        r'([\w\^\/\%µ]+(?:\/\w+)?)' # unit
        r'(?:[ \t]+.*)?$',          # optional reference range
        re.MULTILINE
    )

    for match in lab_pattern.finditer(report_text):
        test_name = match.group(1).strip()
        value = match.group(2).strip()
        unit = match.group(3).strip()

        # Skip header rows and non-test lines
        skip_words = ['test', 'result', 'unit', 'reference', 'range', 'patient',
                      'date', 'age', 'gender', 'name', 'signed', 'notes', 'lab']
        if any(sw in test_name.lower() for sw in skip_words):
            continue

        # Convert numeric value (strip comma separators: "9,200" -> 9200, "1,68,000" -> 168000)
        try:
            value = float(value.replace(',', ''))
            if value == int(value):
                value = int(value)
        except ValueError:
            pass

        # Normalize test name
        test_name_clean = test_name.strip().rstrip(':').strip()
        if test_name_clean:
            result["blood_tests"][test_name_clean] = {
                "value": value,
                "unit": unit
            }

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
