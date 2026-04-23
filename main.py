"""
Main Pipeline Orchestrator
===========================
End-to-end pipeline implementing the mentor's architecture:

  Reports (R1..RN) → NLP Extraction → Ontology Mapping → DOM (D1..DN)
                   → XML/JSON Serialization → OpenMDR Store (CRUD)
                   → Search & Validation

Usage:
    python main.py                    # run full pipeline (regex extraction)
    python main.py --llm              # run with LLM inference (requires GPU)
    python main.py --serve            # start REST API after processing
    python main.py --validate         # run extra validation queries

Per the mentor (3rd meeting transcript):
  "Your program will take reports... process and produce DOMs...
   and then this is going to go to OpenMDR Store (Create)...
   and then you should search... and show that the data is useful."
"""

import os
import sys
import json

# Pipeline components
from medical_ontology import print_ontology_tree, get_all_leaf_terms, ALIAS_MAP
from inference_pipeline import process_all_reports
from dom_generator import (
    map_to_ontology, generate_dom_from_extraction,
    dom_to_xml_string, save_dom_xml, save_dom_json, save_dom_html
)
from anonymizer import anonymize_dom, anonymize_results
from dom_visualizer import visualize as visualize_dom
from openmdr_server import (
    init_db, reset_db, create_record, search, full_text_search,
    print_store_summary, list_all_records, get_all_terms,
    get_abnormal_values, get_record_count, search_by_ontology_path
)


# ──────────────────────────────────────────────────────────────────────
#  CONFIGURATION
# ──────────────────────────────────────────────────────────────────────

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_REPORTS_DIR = os.path.join(BASE_DIR, "sample_reports")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def dom_to_dict_simple(extracted_data):
    """Simple dict representation for JSON storage."""
    return extracted_data


def run_pipeline(use_llm=False, run_validation=True, visualize=False, anonymize=False):
    """
    Run the complete metadata extraction pipeline.

    Flow (as per mentor's architecture):
      1. Load medical ontology (defines all valid terms)
      2. Initialize OpenMDR store (database)
      3. For each medical report:
         a. Extract metadata using NLP (LLM or Regex)
         b. Map extracted values to ontology paths
         c. Build DOM tree (algorithmic, NOT LLM-generated)
         d. Serialize DOM to XML, JSON, HTML
         e. Store in OpenMDR via CRUD API
      4. Run search queries to validate the stored data
      5. Find all abnormal values
    """

    print()
    print("=" * 70)
    print("  MEDICAL METADATA EXTRACTION PIPELINE")
    print("  Mode:", "LLM (Fine-tuned Llama + LoRA)" if use_llm else "Regex (Mock Mode)")
    if anonymize:
        print("  Anonymization: ON (output files mask PII; DB stays raw)")
    print("=" * 70)

    # ── Step 0: Show ontology info ────────────────────────────────
    print("\n[STEP 0] Medical Ontology")
    print(f"  Leaf terms defined: {len(get_all_leaf_terms())}")
    print(f"  Aliases mapped:     {len(ALIAS_MAP)}")

    # Truncate the unmapped-terms log so this run's coverage is auditable
    # on its own, not mixed with prior runs'.
    try:
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "unmapped_terms.log")
        open(log_path, "w", encoding="utf-8").close()
    except OSError:
        pass

    # ── Step 1: Initialize database ──────────────────────────────
    print("\n[STEP 1] Initializing OpenMDR Store")
    reset_db()

    # ── Step 2: Discover and extract from reports ────────────────
    print("\n[STEP 2] Extracting metadata from reports")
    print(f"  Reports directory: {SAMPLE_REPORTS_DIR}")

    extractions = process_all_reports(SAMPLE_REPORTS_DIR, use_llm=use_llm)

    if not extractions:
        print("  ERROR: No reports found in the directory!")
        return

    print(f"  Processed {len(extractions)} reports successfully")

    # ── Step 3: Generate DOMs and store ──────────────────────────
    print("\n[STEP 3] Generating DOMs and storing in OpenMDR")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    xml_dir = os.path.join(OUTPUT_DIR, "xml")
    json_dir = os.path.join(OUTPUT_DIR, "json")
    html_dir = os.path.join(OUTPUT_DIR, "html")
    tree_dir = os.path.join(OUTPUT_DIR, "tree")
    os.makedirs(xml_dir, exist_ok=True)
    os.makedirs(json_dir, exist_ok=True)
    os.makedirs(html_dir, exist_ok=True)
    if visualize:
        os.makedirs(tree_dir, exist_ok=True)

    stored_count = 0

    for fname, extracted_data in extractions:
        report_id = os.path.splitext(fname)[0]
        print(f"\n  [{stored_count + 1}/{len(extractions)}] Processing: {report_id}")

        # Step 3a: Map to ontology
        mapped = map_to_ontology(extracted_data)
        print(f"    Mapped {len(mapped)} values to ontology paths")

        # Step 3b: Build DOM tree (algorithmic — NOT LLM-based)
        dom, _ = generate_dom_from_extraction(extracted_data, report_id)

        # Step 3c: Store in OpenMDR (CRUD: Create) — always with RAW data,
        # per mentor: "Health record will be stored as it is."
        xml_str = dom_to_xml_string(dom)
        json_str = json.dumps(
            {"report": dom_to_dict_simple(extracted_data)}, indent=2
        )

        # Step 3d: Optionally anonymize the DOM for the file outputs.
        # Anonymization is a retrieval-time op; the DB row above is raw.
        if anonymize:
            anonymize_dom(dom, id_salt=report_id)

        # Step 3e: Serialize (possibly anonymized) DOM to XML, JSON, HTML
        base = os.path.splitext(fname)[0]
        xml_path = os.path.join(xml_dir, f"{base}.xml")
        json_path = os.path.join(json_dir, f"{base}.json")
        html_path = os.path.join(html_dir, f"{base}.html")

        save_dom_xml(dom, xml_path)
        save_dom_json(dom, json_path)
        save_dom_html(dom, html_path)

        if visualize:
            tree_artifact = visualize_dom(dom, tree_dir, fname)
            print(f"  Saved tree: {tree_artifact}")

        # Determine report type from extraction data
        report_type = "blood"
        if extracted_data.get("radiology"):
            report_type = "radiology"

        record_id = create_record(
            report_id=report_id,
            xml_content=xml_str,
            json_content=json_str,
            extracted_data=extracted_data,
            mapped_data=mapped,
            report_type=report_type,
        )

        if record_id is not None:
            stored_count += 1

    # ── Step 4: Store Summary ────────────────────────────────────
    print_store_summary()

    # ── Step 5: List all unique terms stored ─────────────────────
    print(f"\n{'=' * 70}")
    print("  STORED MEDICAL TERMS")
    print(f"{'=' * 70}")
    terms = get_all_terms()
    print(f"  {'Term':<25} {'Unit':<10} {'Count':>5}  {'Min':>8}  {'Max':>8}  {'Avg':>8}")
    print(f"  {'-'*25} {'-'*10} {'-'*5}  {'-'*8}  {'-'*8}  {'-'*8}")
    for t in terms:
        avg_str = f"{t['avg_value']:.1f}" if t['avg_value'] else "N/A"
        min_str = f"{t['min_value']:.1f}" if t['min_value'] else "N/A"
        max_str = f"{t['max_value']:.1f}" if t['max_value'] else "N/A"
        print(f"  {t['term_name']:<25} {t.get('unit', '') or '':<10} {t['record_count']:>5}"
              f"  {min_str:>8}  {max_str:>8}  {avg_str:>8}")

    # ── Step 6: Run validation searches ──────────────────────────
    if run_validation:
        run_demo_searches(anonymize=anonymize)
        run_abnormal_scan(anonymize=anonymize)

    # ── Final Summary ────────────────────────────────────────────
    print(f"\n{'=' * 70}")
    print("  PIPELINE COMPLETE")
    print(f"{'=' * 70}")
    print(f"  Reports processed:  {len(extractions)}")
    print(f"  Records stored:     {stored_count}")
    print(f"  Unique terms:       {len(terms)}")
    print(f"  XML files:          {xml_dir}")
    print(f"  JSON files:         {json_dir}")
    print(f"  HTML files:         {html_dir}")
    print(f"  Database:           {os.path.join(BASE_DIR, 'openmdr_store.db')}")
    print()


def run_demo_searches(anonymize=False):
    """
    Run demonstration search queries to validate the stored data.

    Per the mentor: "You should search and then show that the data is useful.
    For example, all the records that have hemoglobin less than 13."
    """
    print(f"\n{'=' * 70}")
    print("  SEARCH VALIDATION")
    print(f"{'=' * 70}")

    demo_queries = [
        {
            "desc": "All patients with Hemoglobin < 13 g/dL",
            "params": {"term": "Hemoglobin", "operator": "<", "value": 13}
        },
        {
            "desc": "All female patients",
            "params": {"gender": "Female"}
        },
        {
            "desc": "All male patients aged 40-70",
            "params": {"gender": "Male", "age_min": 40, "age_max": 70}
        },
        {
            "desc": "Patients with LDL > 100 mg/dL (high cholesterol)",
            "params": {"term": "LDL", "operator": ">", "value": 100}
        },
        {
            "desc": "Patients with elevated Creatinine > 1.2 mg/dL (renal risk)",
            "params": {"term": "Creatinine", "operator": ">", "value": 1.2}
        },
        {
            "desc": "Patients with high Fasting Glucose > 110 mg/dL (diabetes risk)",
            "params": {"term": "FastingGlucose", "operator": ">", "value": 110}
        },
        {
            "desc": "Patients with TSH outside normal range (> 4.0 mIU/L)",
            "params": {"term": "TSH", "operator": ">", "value": 4.0}
        },
        {
            "desc": "All patients with WBC count < 5 (leukopenia risk)",
            "params": {"term": "WBC", "operator": "<", "value": 5}
        },
    ]

    total_matched = 0
    total_queries = len(demo_queries)

    for q in demo_queries:
        print(f"\n  Query: {q['desc']}")
        results = search(**q["params"])
        if anonymize:
            results = anonymize_results(results)
        if results:
            total_matched += 1
            for r in results:
                val_info = ""
                if "numeric_value" in r and r["numeric_value"] is not None:
                    val_info = f" | Value: {r['numeric_value']} {r.get('unit', '')}"
                name = r.get('patient_name', 'Unknown') or 'Unknown'
                age = r.get('patient_age', 'N/A') or 'N/A'
                gender = r.get('patient_gender', 'N/A') or 'N/A'
                print(f"    -> {name:<25} Age: {str(age):<4} Gender: {gender:<7}{val_info}")
        else:
            print("    -> No matching records")

    print(f"\n  Results: {total_matched} / {total_queries} queries returned matches")


def run_abnormal_scan(anonymize=False):
    """
    Scan all stored records for abnormal lab values.
    Uses ontology reference ranges to determine abnormalities.

    This demonstrates the clinical utility of our metadata registry:
    a doctor could query "show me all patients with abnormal values".
    """
    print(f"\n{'=' * 70}")
    print("  ABNORMAL VALUE DETECTION")
    print(f"{'=' * 70}")

    abnormals = get_abnormal_values()
    if anonymize:
        abnormals = anonymize_results(abnormals)

    if abnormals:
        print(f"  Found {len(abnormals)} abnormal values across all patients:\n")
        print(f"  {'Patient':<25} {'Test':<20} {'Value':>8} {'Unit':<8} {'Range':<15} {'Status'}")
        print(f"  {'-'*25} {'-'*20} {'-'*8} {'-'*8} {'-'*15} {'-'*8}")
        for a in abnormals:
            name = a.get('patient_name', 'Unknown') or 'Unknown'
            low, high = a.get("ref_low"), a.get("ref_high")
            ref_range = f"{'' if low is None else low}-{'' if high is None else high}"
            print(f"  {name:<25} {a['term_name']:<20} {a['numeric_value']:>8.1f} "
                  f"{a.get('unit', ''):<8} {ref_range:<15} ABNORMAL")
    else:
        print("  No abnormal values detected.")


def run_ontology_path_search():
    """Demo search by ontology path (e.g., find all CBC tests)."""
    print(f"\n{'=' * 70}")
    print("  ONTOLOGY PATH SEARCH")
    print(f"{'=' * 70}")

    paths_to_search = [
        "BloodTests > CBC",
        "BloodTests > LipidProfile",
        "BloodTests > ThyroidPanel",
        "RadiologyTests",
    ]

    for path in paths_to_search:
        results = search_by_ontology_path(path)
        unique_reports = set(r['report_id'] for r in results)
        print(f"\n  Path: {path}")
        print(f"  Found in {len(unique_reports)} reports, {len(results)} total values")
        for r in results[:5]:  # show first 5
            name = r.get('patient_name', 'Unknown') or 'Unknown'
            val = r.get('numeric_value')
            if val is None:
                text = str(r.get('text_value') or '').strip().replace('\n', ' ')
                val = (text[:60] + '...') if len(text) > 60 else (text or 'N/A')
                unit = ''
            else:
                unit = r.get('unit', '') or ''
            print(f"    -> {name:<25} {r['term_name']:<20} = {val} {unit}")
        if len(results) > 5:
            print(f"    ... and {len(results) - 5} more values")


# ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    use_llm = "--llm" in sys.argv or "--use-llm" in sys.argv
    run_validation = "--validate" in sys.argv or "--no-validate" not in sys.argv
    visualize = "--visualize" in sys.argv or "--validate" in sys.argv
    anonymize = "--anonymize" in sys.argv
    demo_mode = "--demo" in sys.argv

    # --demo: one-command judge-ready walkthrough — process all reports,
    # spin up the dashboard, open it in the default browser.
    if demo_mode:
        run_pipeline(use_llm=use_llm, run_validation=False,
                     visualize=True, anonymize=False)
        # Mirror records into the original OpenMDR Node.js Storage
        # service (port 3032) so the AngularJS registry UI at port 8080
        # can display them. Silently skipped if the Node service or
        # MongoDB is not running.
        try:
            from openmdr_bridge import push_all
            print("\n[demo] Pushing records to OpenMDR Node Storage service...")
            push_all()
        except Exception as e:
            print(f"[demo] OpenMDR bridge skipped: {e}")
    else:
        run_pipeline(use_llm=use_llm, run_validation=run_validation,
                     visualize=visualize, anonymize=anonymize)

        # Ontology path search demo
        if "--validate" in sys.argv:
            run_ontology_path_search()

    # Start REST API server (explicit --serve OR --demo)
    if "--serve" in sys.argv or demo_mode:
        from openmdr_server import create_flask_app
        app = create_flask_app()
        if app:
            print("\n" + "=" * 70)
            print("  Starting OpenMDR dashboard + REST API...")
            print("  http://localhost:5000")
            print("=" * 70 + "\n")
            if demo_mode:
                import threading, webbrowser
                threading.Timer(1.2, lambda: webbrowser.open("http://localhost:5000/")).start()
            app.run(debug=False, port=5000)
