"""
Comprehensive end-to-end testing script.
Tests every aspect of the pipeline and dashboard for bugs.
"""
import os
import sys
import json
import xml.etree.ElementTree as ET

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
errors = []
warnings = []

def check(label, condition, detail=""):
    if condition:
        print(f"  [PASS] {label}")
    else:
        msg = f"  [FAIL] {label}" + (f" — {detail}" if detail else "")
        print(msg)
        errors.append(msg)

def warn(label, detail=""):
    msg = f"  [WARN] {label}" + (f" — {detail}" if detail else "")
    print(msg)
    warnings.append(msg)

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  1. DATABASE & CRUD")
print("=" * 70)

from openmdr_server import (
    init_db, list_all_records, read_record, read_record_values,
    get_all_terms, get_abnormal_values, search, full_text_search,
    search_by_ontology_path, get_record_count
)

init_db()
records = list_all_records()
check("Records exist", len(records) == 7, f"got {len(records)}")

for r in records:
    rec = read_record(r["report_id"])
    check(f"Record '{r['report_id']}' readable", rec is not None)
    check(f"Record '{r['report_id']}' has XML", bool(rec.get("xml_content")))
    check(f"Record '{r['report_id']}' has JSON", bool(rec.get("json_content")))
    vals = read_record_values(r["report_id"])
    check(f"Record '{r['report_id']}' has values", len(vals) > 0, f"got {len(vals)}")

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  2. GALLERY ABNORMAL COUNT BUG CHECK")
print("=" * 70)

# The reports_gallery route counts abnormals by checking v.get("status") == "abnormal"
# But metadata_values table has NO 'status' column! This means the gallery will
# always show 0 abnormals for every report. Let's verify.
vals_sample = read_record_values(records[0]["report_id"])
val_keys = list(vals_sample[0].keys()) if vals_sample else []
print(f"  metadata_values columns: {val_keys}")
has_status = "status" in val_keys
if not has_status:
    warn("metadata_values has NO 'status' column",
         "Gallery abnormal_count will always be 0. This is a cosmetic bug in reports_gallery.")
else:
    check("metadata_values has 'status' column", True)

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  3. OVERVIEW SPOTLIGHT TEMPLATE BUG CHECK")
print("=" * 70)

# overview.html line 66 uses {{ c.icd10 }} but c is a dict from
# _extract_conditions_from_xml() which nests codes under c["codes"]["icd10"]
# Let's verify the shape.
def _extract_conditions_from_xml(xml_str):
    if not xml_str:
        return []
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError:
        return []
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    container = root.find(f"{ns}Conditions")
    if container is None:
        return []
    out = []
    for c in container.findall(f"{ns}Condition"):
        out.append({
            "name":     c.get("name", ""),
            "category": c.get("category", ""),
            "codes": {
                "mondo":    c.get("mondo"),
                "snomed":   c.get("snomed"),
                "icd10":    c.get("icd10"),
                "umls_cui": c.get("umls_cui"),
            },
            "evidence": [],
        })
    return out

# Find a record with conditions
found_cond_record = False
for r in records:
    rec = read_record(r["report_id"])
    conds = _extract_conditions_from_xml(rec.get("xml_content", ""))
    if conds:
        found_cond_record = True
        c = conds[0]
        # overview.html uses {{ c.icd10 }} in tooltip — but it should be {{ c.codes.icd10 }}
        has_top_level_icd10 = "icd10" in c
        has_nested_icd10 = "codes" in c and "icd10" in c["codes"]
        if has_top_level_icd10:
            check("Spotlight condition has top-level icd10", True)
        elif has_nested_icd10:
            warn("Spotlight condition has c.codes.icd10 but template uses c.icd10",
                 "overview.html:66 title='ICD-10 {{ c.icd10 }}' will show empty tooltip")
        break
if not found_cond_record:
    warn("No records with conditions found — can't verify template")

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  4. SEARCH VALIDATION (mentor queries)")
print("=" * 70)

q1 = search(term="Hemoglobin", operator="<", value=13)
check("Hemoglobin < 13 returns results", len(q1) > 0, f"got {len(q1)}")

q2 = search(term="LDL", operator=">", value=100)
check("LDL > 100 returns results", len(q2) > 0, f"got {len(q2)}")

q3 = search(gender="Female")
check("Female patients returns results", len(q3) > 0, f"got {len(q3)}")

q4 = search(term="TSH", operator=">", value=4.0)
check("TSH > 4.0 returns results", len(q4) > 0, f"got {len(q4)}")

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  5. ABNORMAL VALUES")
print("=" * 70)

abnormals = get_abnormal_values()
check("get_abnormal_values() returns results", len(abnormals) > 0, f"got {len(abnormals)}")
# All abnormals should have ref_low or ref_high
for a in abnormals:
    has_ref = a.get("ref_low") is not None or a.get("ref_high") is not None
    if not has_ref:
        warn(f"Abnormal value {a['term_name']} missing ref range")
        break

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  6. XML DOM VALIDITY")
print("=" * 70)

for r in records:
    rec = read_record(r["report_id"])
    xml = rec.get("xml_content", "")
    try:
        root = ET.fromstring(xml)
        check(f"XML valid for {r['report_id']}", True)
        # Check namespace
        has_ns = "openmdr.org" in root.tag or root.get("xmlns", "")
        check(f"XML has openmdr namespace for {r['report_id']}", has_ns)
    except ET.ParseError as e:
        check(f"XML valid for {r['report_id']}", False, str(e))

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  7. SVG VISUALIZATION")
print("=" * 70)

from dom_visualizer import render_svg, _local_name

for r in records[:3]:
    rec = read_record(r["report_id"])
    xml = rec.get("xml_content", "")
    try:
        dom_root = ET.fromstring(xml)
        for el in dom_root.iter():
            if isinstance(el.tag, str) and el.tag.startswith("{"):
                el.tag = el.tag.split("}", 1)[1]
        svg = render_svg(dom_root)
        check(f"SVG rendered for {r['report_id']}", len(svg) > 100)
        # Check for namespace leaks
        has_ns_leak = "{http://" in svg
        check(f"No namespace leaks in SVG for {r['report_id']}", not has_ns_leak,
              "found {http://...} in SVG text")
    except Exception as e:
        check(f"SVG rendered for {r['report_id']}", False, str(e))

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  8. ANONYMIZER")
print("=" * 70)

from anonymizer import anonymize_dom, anonymize_record, anonymize_results

rec = read_record(records[0]["report_id"])
dom_root = ET.fromstring(rec["xml_content"])
for el in dom_root.iter():
    if isinstance(el.tag, str) and el.tag.startswith("{"):
        el.tag = el.tag.split("}", 1)[1]
anonymize_dom(dom_root, id_salt="test")
anon_xml = ET.tostring(dom_root, encoding="unicode")
check("PatientName is REDACTED", "[REDACTED]" in anon_xml)
check("PatientID has ANON-", "ANON-" in anon_xml)
# Make sure clinical values are NOT redacted
check("Hemoglobin value preserved after anonymization",
      any(el.text and el.text.strip().replace('.', '').isdigit()
          for el in dom_root.iter() if el.tag == "Hemoglobin"),
      "Hemoglobin value should not be masked")

# Test record-level anonymization
row = {"patient_name": "Ramesh", "patient_id": "MR-001", "term_name": "Hemoglobin"}
anon_row = anonymize_record(row)
check("anonymize_record masks name", anon_row["patient_name"] == "[REDACTED]")
check("anonymize_record masks id", anon_row["patient_id"].startswith("ANON-"))
check("anonymize_record preserves term", anon_row["term_name"] == "Hemoglobin")

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  9. CONDITION LINKER")
print("=" * 70)

from condition_linker import evaluate_conditions, attach_conditions
from dom_generator import generate_dom_from_extraction

# Build a DOM with known abnormal values that should trigger conditions
sample = {
    "patient_info": {"name": "Test", "age": 55, "gender": "Male"},
    "blood_tests": {
        "HbA1c": {"value": 7.2, "unit": "%"},
        "Fasting Glucose": {"value": 145, "unit": "mg/dL"},
        "LDL": {"value": 155, "unit": "mg/dL"},
        "TSH": {"value": 6.5, "unit": "mIU/L"},
    },
    "radiology": {},
}
dom, _ = generate_dom_from_extraction(sample, "COND-TEST")
conditions = evaluate_conditions(dom)
check("Conditions fire for abnormal values", len(conditions) > 0, f"got {len(conditions)}")
cond_names = [m["condition_path"][-1] for m in conditions]
check("Diabetes detected", any("Diabetes" in n for n in cond_names), f"conditions: {cond_names}")
check("Dyslipidemia detected", any("Dyslipidemia" in n or "lipid" in n.lower() for n in cond_names), f"conditions: {cond_names}")

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  10. OUTPUT FILES")
print("=" * 70)

for subdir in ["xml", "json", "html"]:
    d = os.path.join(BASE_DIR, "output", subdir)
    files = os.listdir(d) if os.path.isdir(d) else []
    check(f"output/{subdir} has 7 files", len(files) == 7, f"got {len(files)}")

# Verify each XML output file parses
xml_dir = os.path.join(BASE_DIR, "output", "xml")
for f in os.listdir(xml_dir):
    fpath = os.path.join(xml_dir, f)
    try:
        ET.parse(fpath)
        check(f"output/xml/{f} parses", True)
    except ET.ParseError as e:
        check(f"output/xml/{f} parses", False, str(e))

# Verify each JSON output file parses
json_dir = os.path.join(BASE_DIR, "output", "json")
for f in os.listdir(json_dir):
    fpath = os.path.join(json_dir, f)
    try:
        with open(fpath, encoding="utf-8") as fp:
            json.load(fp)
        check(f"output/json/{f} parses", True)
    except json.JSONDecodeError as e:
        check(f"output/json/{f} parses", False, str(e))

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  11. BRIDGE FORMAT")
print("=" * 70)

from openmdr_bridge import map_record

rec = read_record(records[0]["report_id"])
vals = read_record_values(records[0]["report_id"])
payload = map_record(rec, vals)
check("Bridge payload has type='blood'", payload.get("type") == "blood")
check("Bridge payload has patient", "patient" in payload)
check("Bridge payload has tests", "tests" in payload and len(payload["tests"]) > 0)
check("Bridge payload has title", bool(payload.get("title")))

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  12. ONTOLOGY INTEGRITY")
print("=" * 70)

from medical_ontology import ONTOLOGY_TREE, get_all_leaf_terms, resolve_alias, ALIAS_MAP

leaves = get_all_leaf_terms()
check("Ontology has 50+ leaves", len(leaves) >= 50, f"got {len(leaves)}")

# Check all aliases resolve
for alias, canonical in ALIAS_MAP.items():
    path = resolve_alias(alias)
    check_name = f"Alias '{alias}' resolves"
    if not path:
        check(check_name, False, f"'{alias}' -> '{canonical}' did not resolve")
    # Only print failures to avoid flooding
    elif path:
        pass  # Good

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  13. FLASK APP ROUTES")
print("=" * 70)

from openmdr_server import create_flask_app
app = create_flask_app()
if app:
    client = app.test_client()

    # Test all dashboard routes
    routes = [
        ("/", 200),
        ("/dashboard/reports", 200),
        (f"/dashboard/reports/{records[0]['report_id']}", 200),
        ("/dashboard/ontology", 200),
        ("/dashboard/search", 200),
        ("/dashboard/search?term=Hemoglobin&operator=<&value=13", 200),
        ("/dashboard/anonymize", 200),
        (f"/dashboard/anonymize/{records[0]['report_id']}", 200),
        ("/api/metadata", 200),
        (f"/api/metadata/{records[0]['report_id']}", 200),
        (f"/api/metadata/{records[0]['report_id']}/values", 200),
        (f"/api/metadata/{records[0]['report_id']}/xml", 200),
        (f"/api/metadata/{records[0]['report_id']}/json", 200),
        ("/api/search?term=Hemoglobin&operator=<&value=13", 200),
        ("/api/search/text?q=Hemoglobin", 200),
        ("/api/search/path?prefix=BloodTests", 200),
        ("/api/terms", 200),
        ("/api/abnormals", 200),
        ("/api/summary", 200),
        (f"/output/xml/{records[0]['report_id']}.xml", 200),
        (f"/output/json/{records[0]['report_id']}.json", 200),
        (f"/output/html/{records[0]['report_id']}.html", 200),
        # 404 cases
        ("/dashboard/reports/nonexistent_report", 404),
        ("/api/metadata/nonexistent_report", 404),
    ]

    for route, expected_status in routes:
        resp = client.get(route)
        check(f"GET {route} -> {expected_status}", resp.status_code == expected_status,
              f"got {resp.status_code}")

    # Test DELETE
    # Don't actually delete — just test nonexistent
    resp = client.delete("/api/metadata/nonexistent_report")
    check("DELETE nonexistent -> 404", resp.status_code == 404)

    # Test POST /api/create/metadata with missing data
    resp = client.post("/api/create/metadata", json={})
    check("POST /api/create/metadata with empty body -> 400", resp.status_code == 400)

    # Test search with invalid value
    resp = client.get("/api/search?term=Hemoglobin&operator=<&value=abc")
    check("Search with invalid value -> 400", resp.status_code == 400)

# ══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  SUMMARY")
print("=" * 70)

if errors:
    print(f"\n  {len(errors)} ERROR(S):")
    for e in errors:
        print(f"    {e}")
else:
    print("\n  NO ERRORS FOUND!")

if warnings:
    print(f"\n  {len(warnings)} WARNING(S):")
    for w in warnings:
        print(f"    {w}")

total = len(errors) + len(warnings)
print(f"\n  Total issues: {total} ({len(errors)} errors, {len(warnings)} warnings)")
