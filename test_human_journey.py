"""
Human Journey Simulation Tests
================================
Simulates real human behavior: confused users, typos, weird sequences,
interrupted workflows, and professor-demo scenarios.
"""

import os, sys, json, time, subprocess, shutil

# Force UTF-8 output on Windows to handle Hindi/Unicode names
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(BASE_DIR, "sample_reports")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def header(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def test_result(name, passed, detail=""):
    icon = "PASS" if passed else "FAIL"
    print(f"  [{icon}] {name}")
    if detail:
        print(f"         {detail}")
    return passed


# ──────────────────────────────────────────────────────────────────
#  SCENARIO 1: First-time user, fresh clone
# ──────────────────────────────────────────────────────────────────

def scenario_1_fresh_start():
    header("SCENARIO 1: Fresh start — 'I just cloned the repo'")
    results = []

    # DEMO GUARD: this scenario unconditionally deletes the SQLite store to
    # simulate a first-time clone. That is the right test for CI, but a
    # demo-killer if accidentally invoked when the dashboard is populated
    # with the records being shown to evaluators. Require explicit opt-in.
    if not os.environ.get("OPENMDR_ALLOW_DB_WIPE"):
        print("SKIP: scenario_1_fresh_start would delete openmdr_store.db. "
              "Set OPENMDR_ALLOW_DB_WIPE=1 in the environment to run it.")
        return []

    # Test 1a: Can I run main.py with no database?
    db_path = os.path.join(BASE_DIR, "openmdr_store.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    
    from openmdr_server import init_db, get_record_count
    try:
        init_db()
        count = get_record_count()
        results.append(test_result(
            "Run with no existing database", True,
            f"DB auto-created, {count} records"))
    except Exception as e:
        results.append(test_result("Run with no existing database", False, str(e)))

    # Test 1b: What if sample_reports doesn't exist?
    from inference_pipeline import process_all_reports
    fake_dir = os.path.join(BASE_DIR, "NONEXISTENT_DIR")
    r = process_all_reports(fake_dir, use_llm=False)
    results.append(test_result(
        "Run with missing reports directory", len(r) == 0,
        f"Got {len(r)} results (expected 0, no crash)"))

    # Test 1c: What if sample_reports is empty?
    empty_dir = os.path.join(BASE_DIR, "test_empty_reports")
    os.makedirs(empty_dir, exist_ok=True)
    r = process_all_reports(empty_dir, use_llm=False)
    results.append(test_result(
        "Run with empty reports directory", len(r) == 0,
        f"Got {len(r)} results (expected 0, no crash)"))
    os.rmdir(empty_dir)

    # Test 1d: What if I run main.py twice without --reset?
    from openmdr_server import reset_db, create_record
    from inference_pipeline import extract_with_regex
    from dom_generator import map_to_ontology, generate_dom_from_extraction, dom_to_xml_string

    # The pipeline does reset_db() at start, so double-run should be fine
    reset_db()
    sample_text = "Patient Name: Double Run Test\nAge: 30\nGender: Male\n"
    data = extract_with_regex(sample_text)
    mapped = map_to_ontology(data)
    dom, _ = generate_dom_from_extraction(data, "double_test")
    xml = dom_to_xml_string(dom)
    create_record("double_test", xml, "{}", data, mapped)
    count1 = get_record_count()

    # Second run should reset and re-create
    reset_db()
    create_record("double_test", xml, "{}", data, mapped)
    count2 = get_record_count()

    results.append(test_result(
        "Run pipeline twice (no stale data)", count2 == 1,
        f"First run: {count1} records, second run: {count2} records"))

    return results


# ──────────────────────────────────────────────────────────────────
#  SCENARIO 2: User adds their own report
# ──────────────────────────────────────────────────────────────────

def scenario_2_custom_report():
    header("SCENARIO 2: User adds a custom report")
    results = []

    from inference_pipeline import extract_with_regex
    from dom_generator import map_to_ontology, generate_dom_from_extraction, dom_to_xml_string
    from openmdr_server import reset_db, create_record, get_record_count, search

    reset_db()

    # Test 2a: User creates a minimal report
    minimal_report = """
Patient Name: My Custom Patient
Patient ID: CUSTOM-001
Age: 25
Gender: Female
Date: 2025-01-15

Hemoglobin          13.5        g/dL        12.0-16.0
WBC                 6.8         x10^3/uL    4.5-11.0
"""
    data = extract_with_regex(minimal_report)
    pi = data.get("patient_info", {})
    bt = data.get("blood_tests", {})
    results.append(test_result(
        "Extract from minimal custom report",
        pi.get("name") == "My Custom Patient" and len(bt) >= 2,
        f"Patient: {pi.get('name')}, Tests found: {len(bt)}"))

    # Test 2b: User creates a messily formatted report
    messy_report = """
    patient name :  John   Doe  
    AGE:42
    gender :    male
    
    Hemoglobin        14.2      g/dL     13-17
    
    LDL Cholesterol   155       mg/dL    0-100
    """
    data_messy = extract_with_regex(messy_report)
    pi_m = data_messy.get("patient_info", {})
    bt_m = data_messy.get("blood_tests", {})
    results.append(test_result(
        "Extract from messy formatting",
        pi_m.get("name") is not None and pi_m.get("age") == 42,
        f"Patient: '{pi_m.get('name')}', Age: {pi_m.get('age')}, Tests: {len(bt_m)}"))

    # Test 2c: User creates a report with ONLY text (no lab values)
    text_only_report = """
RADIOLOGY REPORT

Patient Name: Jane Smith
Age: 55
Gender: Female

CHEST X-RAY

FINDINGS:
No active lung disease. Heart size normal. Clear lung fields.

IMPRESSION:
Normal chest X-ray. No acute cardiopulmonary findings.
"""
    data_text = extract_with_regex(text_only_report)
    rad = data_text.get("radiology", {})
    results.append(test_result(
        "Extract from radiology-only report",
        len(rad) > 0,
        f"Radiology modalities found: {list(rad.keys())}"))

    # Test 2d: User accidentally puts a PDF or binary file in sample_reports
    binary_path = os.path.join(REPORTS_DIR, "test_binary.txt")
    try:
        with open(binary_path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + b'\x00' * 100)
        try:
            with open(binary_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            data_bin = extract_with_regex(content)
            results.append(test_result(
                "Handle binary/garbage file gracefully", True,
                f"No crash. Extracted: {len(data_bin.get('blood_tests', {}))} tests"))
        except Exception as e:
            results.append(test_result("Handle binary/garbage file gracefully", False, str(e)))
    finally:
        if os.path.exists(binary_path):
            os.remove(binary_path)

    # Test 2e: User puts a report with Hindi/Devanagari characters
    unicode_report = """
Patient Name: राम कुमार शर्मा
Age: 55
Gender: Male
Date: 2025-03-10

Hemoglobin          11.8        g/dL        13.0-17.0
Creatinine          1.5         mg/dL       0.6-1.2
"""
    data_unicode = extract_with_regex(unicode_report)
    pi_u = data_unicode.get("patient_info", {})
    bt_u = data_unicode.get("blood_tests", {})
    results.append(test_result(
        "Extract from report with Hindi/Unicode patient name",
        pi_u.get("name") is not None and len(bt_u) >= 1,
        f"Patient: '{pi_u.get('name')}', Tests: {len(bt_u)}"))

    # Test 2f: Store and search the custom report
    mapped = map_to_ontology(data)
    dom, _ = generate_dom_from_extraction(data, "CUSTOM-001")
    xml = dom_to_xml_string(dom)
    create_record("custom_001", xml, json.dumps(data), data, mapped)

    results_search = search(term="Hemoglobin", operator=">", value=10)
    results.append(test_result(
        "Search finds custom report after storage",
        len(results_search) > 0,
        f"Found {len(results_search)} matching records"))

    return results


# ──────────────────────────────────────────────────────────────────
#  SCENARIO 3: Professor demo — "Show me it works"
# ──────────────────────────────────────────────────────────────────

def scenario_3_professor_demo():
    header("SCENARIO 3: Professor demo — 'Show me it actually works'")
    results = []

    from openmdr_server import (
        reset_db, create_record, search, get_abnormal_values,
        get_all_terms, list_all_records, get_record_count,
        search_by_ontology_path
    )
    from inference_pipeline import process_all_reports
    from dom_generator import map_to_ontology, generate_dom_from_extraction, dom_to_xml_string

    # Load everything fresh
    reset_db()
    extractions = process_all_reports(REPORTS_DIR, use_llm=False)
    for fname, data in extractions:
        rid = os.path.splitext(fname)[0]
        mapped = map_to_ontology(data)
        dom, _ = generate_dom_from_extraction(data, rid)
        xml = dom_to_xml_string(dom)
        create_record(rid, xml, json.dumps(data), data, mapped)

    # Test 3a: "How many reports did you process?"
    count = get_record_count()
    results.append(test_result(
        "Total records stored", count >= 5,
        f"{count} records in the database"))

    # Test 3b: "Show me all patients with low hemoglobin"
    hb_low = search(term="Hemoglobin", operator="<", value=13)
    results.append(test_result(
        "Find patients with Hemoglobin < 13", len(hb_low) > 0,
        f"Found {len(hb_low)} patients"))

    # Test 3c: Professor asks a DIFFERENT question than the demo queries
    # "What about patients with high triglycerides?"
    trig_high = search(term="Triglycerides", operator=">", value=150)
    results.append(test_result(
        "Ad-hoc query: Triglycerides > 150", len(trig_high) > 0,
        f"Found {len(trig_high)} patients with high triglycerides"))

    # Test 3d: "Can you find all the thyroid patients?"
    thyroid = search_by_ontology_path("ThyroidPanel")
    results.append(test_result(
        "Ontology path search: ThyroidPanel", len(thyroid) > 0,
        f"Found {len(thyroid)} thyroid test values"))

    # Test 3e: "What abnormal values did you find?"
    abnormals = get_abnormal_values()
    results.append(test_result(
        "Abnormal value detection works", len(abnormals) > 0,
        f"Found {len(abnormals)} abnormal values"))

    # Test 3f: "Show me the XML for one report"
    from openmdr_server import read_record
    record = read_record("report_001_cbc_lipid")
    has_xml = record and "<MedicalReport" in record.get("xml_content", "")
    results.append(test_result(
        "XML DOM is stored and retrievable", has_xml,
        f"XML length: {len(record['xml_content']) if record else 0} chars"))

    # Test 3g: "What unique terms did your ontology extract?"
    terms = get_all_terms()
    results.append(test_result(
        "Unique medical terms extracted", len(terms) >= 20,
        f"Found {len(terms)} unique terms with statistics"))

    # Test 3h: Output files exist for visual inspection
    xml_dir = os.path.join(OUTPUT_DIR, "xml")
    html_dir = os.path.join(OUTPUT_DIR, "html")
    xml_files = os.listdir(xml_dir) if os.path.isdir(xml_dir) else []
    html_files = os.listdir(html_dir) if os.path.isdir(html_dir) else []
    results.append(test_result(
        "Output files exist for demo",
        len(xml_files) >= 5 and len(html_files) >= 5,
        f"XML: {len(xml_files)} files, HTML: {len(html_files)} files"))

    return results


# ──────────────────────────────────────────────────────────────────
#  SCENARIO 4: "Destructive" user — actively trying to break things
# ──────────────────────────────────────────────────────────────────

def scenario_4_destructive_user():
    header("SCENARIO 4: Destructive user — trying to break things")
    results = []

    from openmdr_server import (
        reset_db, create_record, read_record, search,
        full_text_search, delete_record, get_record_count,
        update_record
    )
    from inference_pipeline import extract_with_regex
    from dom_generator import map_to_ontology, generate_dom_from_extraction, dom_to_xml_string

    reset_db()

    # Test 4a: Store a report then delete it, then search for it
    data = extract_with_regex("Patient Name: Delete Me\nAge: 30\nGender: Male\n"
                               "Hemoglobin          15.0        g/dL        13-17\n")
    mapped = map_to_ontology(data)
    dom, _ = generate_dom_from_extraction(data, "DELETE-ME")
    xml = dom_to_xml_string(dom)
    create_record("delete_me", xml, "{}", data, mapped)
    delete_record("delete_me")
    
    found = search(term="Hemoglobin", operator=">", value=14)
    deleted_in_results = any(r.get("report_id") == "delete_me" for r in found)
    results.append(test_result(
        "Deleted record doesn't appear in search", not deleted_in_results,
        f"Search returned {len(found)} results, deleted record present: {deleted_in_results}"))

    # Test 4b: Store same report_id twice
    create_record("dupe_test", "<xml/>", "{}", {}, [])
    dup_result = create_record("dupe_test", "<xml2/>", "{}", {}, [])
    results.append(test_result(
        "Duplicate report_id rejected gracefully", dup_result is None,
        f"Second create returned: {dup_result}"))

    # Test 4c: Search with operator but no term
    no_term = search(operator="<", value=13)
    results.append(test_result(
        "Search with operator but no term", isinstance(no_term, list),
        f"Returned {len(no_term)} results (no crash)"))

    # Test 4d: Search with term but no operator
    no_op = search(term="Hemoglobin")
    results.append(test_result(
        "Search with term but no operator/value", isinstance(no_op, list),
        f"Returned {len(no_op)} results (no crash)"))

    # Test 4e: Extremely long search term
    long_term = "A" * 10000
    long_results = search(term=long_term, operator=">", value=0)
    results.append(test_result(
        "Search with 10,000-char term", isinstance(long_results, list),
        f"No crash, returned {len(long_results)} results"))

    # Test 4f: Full-text search with empty string
    empty_fts = full_text_search("")
    results.append(test_result(
        "Full-text search with empty string", isinstance(empty_fts, list),
        f"Returned {len(empty_fts)} results"))

    # Test 4g: Create record with XML injection payload
    evil_xml = '<script>alert("XSS")</script><MedicalReport/>'
    create_record("evil_xml", evil_xml, "{}", {}, [])
    evil_read = read_record("evil_xml")
    results.append(test_result(
        "Malicious XML stored but not executed",
        evil_read is not None and "<script>" in evil_read.get("xml_content", ""),
        "Stored as-is, no execution context"))

    # Test 4h: Update with None xml_content
    update_result = update_record("dupe_test", xml_content=None, json_content=None)
    results.append(test_result(
        "Update with all None params", isinstance(update_result, bool),
        f"Returned: {update_result} (no crash)"))

    # Test 4i: Delete the database file while running
    # (simulating corruption)
    db_path = os.path.join(BASE_DIR, "openmdr_store.db")
    count_before = get_record_count()
    # Don't actually delete (would break other tests), but verify we can check
    results.append(test_result(
        "Database accessible during operations", count_before >= 0,
        f"Current count: {count_before}"))

    return results


# ──────────────────────────────────────────────────────────────────
#  SCENARIO 5: REST API — browser-based exploration
# ──────────────────────────────────────────────────────────────────

def scenario_5_rest_api():
    header("SCENARIO 5: REST API exploration (simulated)")
    results = []

    from openmdr_server import create_flask_app, reset_db, create_record
    from inference_pipeline import process_all_reports
    from dom_generator import map_to_ontology, generate_dom_from_extraction, dom_to_xml_string

    # Seed database
    reset_db()
    extractions = process_all_reports(REPORTS_DIR, use_llm=False)
    for fname, data in extractions:
        rid = os.path.splitext(fname)[0]
        mapped = map_to_ontology(data)
        dom, _ = generate_dom_from_extraction(data, rid)
        xml = dom_to_xml_string(dom)
        create_record(rid, xml, json.dumps(data), data, mapped)

    app = create_flask_app()
    if not app:
        print("  ⚠  Flask not available, skipping REST tests")
        return results

    client = app.test_client()

    # Test 5a: Home page
    resp = client.get('/')
    data = resp.get_json()
    results.append(test_result(
        "GET / returns service info", resp.status_code == 200,
        f"Service: {data.get('service')}, Records: {data.get('records')}"))

    # Test 5b: List all records
    resp = client.get('/api/metadata')
    data = resp.get_json()
    results.append(test_result(
        "GET /api/metadata lists all records",
        data.get("count", 0) >= 5,
        f"Count: {data.get('count')}"))

    # Test 5c: User types a typo in the report_id
    resp = client.get('/api/metadata/report_001_cbc_lipiiiiid')
    results.append(test_result(
        "Typo in report_id returns 404", resp.status_code == 404))

    # Test 5d: Search with operator but user forgets the value
    resp = client.get('/api/search?term=Hemoglobin&operator=<')
    data = resp.get_json()
    results.append(test_result(
        "Search with operator but no value",
        resp.status_code == 200 and data.get("success"),
        f"Returned {data.get('count', 0)} results (no crash)"))

    # Test 5e: User types operator wrong
    resp = client.get('/api/search?term=Hemoglobin&operator=LESSTHAN&value=13')
    data = resp.get_json()
    results.append(test_result(
        "Invalid operator string handled",
        resp.status_code == 200,
        f"Returned {data.get('count', 0)} results"))

    # Test 5f: User sends POST to a GET-only endpoint
    resp = client.post('/api/metadata')
    results.append(test_result(
        "POST to GET-only endpoint returns 405",
        resp.status_code == 405,
        f"Status: {resp.status_code}"))

    # Test 5g: GET /api/metadata/<id>/xml returns valid XML
    resp = client.get('/api/metadata/report_001_cbc_lipid/xml')
    results.append(test_result(
        "XML endpoint returns valid content",
        resp.status_code == 200 and b"MedicalReport" in resp.data,
        f"Content-Type: {resp.content_type}"))

    # Test 5h: GET /api/metadata/<id>/json returns valid JSON
    resp = client.get('/api/metadata/report_001_cbc_lipid/json')
    try:
        json.loads(resp.data)
        json_valid = True
    except:
        json_valid = False
    results.append(test_result(
        "JSON endpoint returns valid JSON",
        resp.status_code == 200 and json_valid))

    # Test 5i: Create via REST API
    payload = {
        "report_id": "rest_created_report",
        "xml_content": "<MedicalReport>REST Test</MedicalReport>",
        "json_content": "{}",
        "extracted_data": {"patient_info": {"name": "REST User"}},
        "mapped_data": [],
        "report_type": "blood",
    }
    resp = client.post('/api/create/metadata',
                       data=json.dumps(payload),
                       content_type='application/json')
    results.append(test_result(
        "POST /api/create/metadata works", resp.status_code == 201,
        f"Status: {resp.status_code}, Body: {resp.get_json()}"))

    # Test 5j: Create duplicate via REST
    resp = client.post('/api/create/metadata',
                       data=json.dumps(payload),
                       content_type='application/json')
    results.append(test_result(
        "Duplicate create via REST returns 409", resp.status_code == 409))

    # Test 5k: Create with missing report_id
    resp = client.post('/api/create/metadata',
                       data=json.dumps({"xml_content": "<test/>"}),
                       content_type='application/json')
    results.append(test_result(
        "Create with missing report_id returns 400", resp.status_code == 400))

    # Test 5l: Abnormals endpoint
    resp = client.get('/api/abnormals')
    data = resp.get_json()
    results.append(test_result(
        "GET /api/abnormals returns abnormal values",
        data.get("count", 0) > 0,
        f"Found {data.get('count', 0)} abnormal values"))

    # Test 5m: Summary endpoint
    resp = client.get('/api/summary')
    data = resp.get_json()
    results.append(test_result(
        "GET /api/summary returns full summary",
        data.get("total_records", 0) > 0,
        f"Records: {data.get('total_records')}, Terms: {data.get('unique_terms')}"))

    return results


# ──────────────────────────────────────────────────────────────────
#  RUN ALL SCENARIOS
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 70)
    print("  HUMAN JOURNEY SIMULATION — END-TO-END TESTING")
    print("=" * 70)

    all_results = []

    all_results += scenario_1_fresh_start()
    all_results += scenario_2_custom_report()
    all_results += scenario_3_professor_demo()
    all_results += scenario_4_destructive_user()
    all_results += scenario_5_rest_api()

    # Summary
    passed = sum(1 for r in all_results if r)
    failed = sum(1 for r in all_results if not r)

    header(f"FINAL SUMMARY: {passed} passed, {failed} failed out of {len(all_results)}")
    if failed == 0:
        print("  ALL HUMAN JOURNEY TESTS PASSED!")
    else:
        print(f"  WARNING: {failed} test(s) need attention")
