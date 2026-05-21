"""
Anonymizer — retrieval-time PII masking for medical DOMs.
=========================================================
Per the 4th-meeting mentor spec:

    "Health record will be stored as it is... when you're pulling out,
     there should be an option to anonymize or not. If you say anonymize,
     name is replaced, location, mobile number — personal details."

So storage stays raw (DB has truthful data), and anonymization is a
post-pass applied at the output boundary: files saved to disk, search
results returned from the API, etc.

What gets masked (v0.1)
-----------------------
- PatientName        → "[REDACTED]"
- PatientID          → "ANON-<hash8>" (stable hash so research can still
                       join the same patient across records; the name is
                       unrecoverable, but two records for the same raw ID
                       share the same anon ID)
- Defensive patterns → any leaf whose tag matches mobile/phone/email/
                       address/contact/zip/postal is blanked. These are
                       not in the current diagnostic ontology but may
                       show up under <Extensions> from future reports.

What we deliberately keep
-------------------------
- Age     — epidemiological signal, not identifying alone. HIPAA-style
            bucketing (e.g. "90+") is deferred to v0.2.
- Gender  — same.
- DateOfReport — temporal queries would break without it; date shift is
            a v0.2 option.

No effect on:
- Blood-test leaf values
- Radiology Findings / Impression text (may contain names in practice;
  flagged for a v0.2 NER sweep, out of scope here)
- The <Conditions> post-pass (no PII)
"""

import hashlib
import re
import xml.etree.ElementTree as ET


REDACTED = "[REDACTED]"

_PII_LEAF_TAGS = {"PatientName", "PatientID"}

_PII_PATTERNS = re.compile(
    r"(mobile|phone|contact|email|address|zip|postal|pincode)",
    re.IGNORECASE,
)


def _stable_anon_id(raw_id, salt=""):
    """Deterministic short anonymous ID. Same raw_id -> same anon id."""
    h = hashlib.sha256((salt + str(raw_id)).encode("utf-8")).hexdigest()
    return f"ANON-{h[:8].upper()}"


def anonymize_dom(dom_root, id_salt=""):
    """Mutate a DOM tree in place, masking PII leaves. Returns the root."""
    for el in dom_root.iter():
        tag = el.tag
        if isinstance(tag, str) and tag.startswith('{'):
            tag = tag.split('}', 1)[1]

        if tag in _PII_LEAF_TAGS:
            if tag == "PatientID" and (el.text or "").strip():
                el.text = _stable_anon_id(el.text.strip(), salt=id_salt)
            else:
                el.text = REDACTED
            continue
        if isinstance(tag, str) and _PII_PATTERNS.search(tag):
            el.text = REDACTED
    return dom_root


def anonymize_record(rec, id_salt=""):
    """Mask PII fields on a dict row returned from openmdr_server queries.

    Non-destructive: returns a new dict, leaves the input alone so the
    caller can still use the raw values for logging or joins if needed.
    """
    if not isinstance(rec, dict):
        return rec
    out = dict(rec)
    if out.get("patient_name"):
        out["patient_name"] = REDACTED
    if out.get("patient_id"):
        out["patient_id"] = _stable_anon_id(out["patient_id"], salt=id_salt)
    for k in list(out.keys()):
        if _PII_PATTERNS.search(k):
            out[k] = REDACTED
    return out


def anonymize_extraction_dict(extracted, id_salt=""):
    """Mask PII fields in the raw extraction dictionary."""
    if not isinstance(extracted, dict):
        return extracted
    out = dict(extracted)
    if "patient_info" in out and isinstance(out["patient_info"], dict):
        pi = dict(out["patient_info"])
        if pi.get("name"):
            pi["name"] = REDACTED
        if pi.get("id"):
            pi["id"] = _stable_anon_id(pi["id"], salt=id_salt)
        out["patient_info"] = pi
    return out

def anonymize_raw_text(text, extracted, id_salt=""):
    """Replace known PII from the raw text based on extraction."""
    if not text or not extracted:
        return text
    
    out_text = text
    pi = extracted.get("patient_info", {})
    name = pi.get("name")
    if name and name.strip() and name.strip() != "Unknown":
        # simple replacement
        out_text = out_text.replace(name.strip(), REDACTED)
        
    pid = pi.get("id")
    if pid and pid.strip() and pid.strip() != "Unknown":
        out_text = out_text.replace(pid.strip(), _stable_anon_id(pid.strip(), salt=id_salt))
        
    return out_text

def anonymize_results(rows, id_salt=""):
    """Map anonymize_record across a list of DB rows."""
    return [anonymize_record(r, id_salt=id_salt) for r in rows]


if __name__ == "__main__":
    # Smoke test.
    from dom_generator import generate_dom_from_extraction, dom_to_xml_string

    sample = {
        "patient_info": {
            "name": "Ramesh Kumar", "id": "MR-2024-00147",
            "age": 52, "gender": "Male", "date": "2024-11-15",
        },
        "blood_tests": {"Hemoglobin": {"value": 12.8, "unit": "g/dL"}},
        "radiology": {},
    }
    dom, _ = generate_dom_from_extraction(sample, "ANON-DEMO")

    before = dom_to_xml_string(dom)
    anonymize_dom(dom)
    after = dom_to_xml_string(dom)

    print("BEFORE:")
    for line in before.splitlines():
        if "Patient" in line:
            print(" ", line.strip())
    print("AFTER:")
    for line in after.splitlines():
        if "Patient" in line or "REDACTED" in line or "ANON-" in line:
            print(" ", line.strip())

    rec = {"patient_name": "Ramesh Kumar", "patient_id": "MR-2024-00147",
           "patient_age": 52, "mobile": "9876543210", "term_name": "Hemoglobin"}
    print("\nRecord after anonymize_record:")
    print(" ", anonymize_record(rec))
