"""
OpenMDR Metadata Store — RESTful CRUD + Storage + Search
==========================================================
A metadata registry that implements the OpenMDR server architecture
using Python + SQLite + Flask.

Provides the same Service-Oriented Architecture (SOA) as the original
Node.js OpenMDR server, but runs natively in Python with zero external
database dependencies.

Services (matching the original OpenMDR microservices):
  1. Create Service  — POST /api/create/metadata
  2. Storage Service — POST /api/store/data, GET /api/store/get/<id>
  3. Search Service  — POST /api/search, GET /api/search/term
  4. Access Control  — (simplified: no auth for dev mode)

Per the mentor: "OpenMDR has RESTful CRUD services... you populate
everything with that."
"""

import os
import json
import sqlite3
import re
import threading
from datetime import datetime


# ──────────────────────────────────────────────────────────────────────
#  DATABASE LAYER
# ──────────────────────────────────────────────────────────────────────

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "openmdr_store.db")


def get_connection():
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Initialize the database schema."""
    conn = get_connection()
    cursor = conn.cursor()

    # Main records table — stores the full DOM as XML and JSON
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS metadata_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT UNIQUE NOT NULL,
            report_type TEXT DEFAULT 'blood',
            patient_name TEXT,
            patient_id TEXT,
            patient_age INTEGER,
            patient_gender TEXT,
            report_date TEXT,
            xml_content TEXT NOT NULL,
            json_content TEXT NOT NULL,
            file_url TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Searchable index on key-value pairs extracted from reports
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS metadata_values (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id INTEGER NOT NULL,
            ontology_path TEXT NOT NULL,
            term_name TEXT NOT NULL,
            numeric_value REAL,
            text_value TEXT,
            unit TEXT,
            FOREIGN KEY (record_id) REFERENCES metadata_records(id) ON DELETE CASCADE
        )
    """)

    # Indexes for fast search
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_term_name
        ON metadata_values(term_name)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_numeric_value
        ON metadata_values(numeric_value)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_patient_gender
        ON metadata_records(patient_gender)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_patient_age
        ON metadata_records(patient_age)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_report_type
        ON metadata_records(report_type)
    """)

    conn.commit()
    conn.close()
    print(f"  Database initialized: {DB_PATH}")


# ──────────────────────────────────────────────────────────────────────
#  CRUD OPERATIONS (matching OpenMDR's RESTful CRUD services)
# ──────────────────────────────────────────────────────────────────────

def create_record(report_id, xml_content, json_content, extracted_data,
                  mapped_data, report_type="blood"):
    """
    Store a new metadata record (DOM) in the database.
    Corresponds to OpenMDR's Create Service + Storage Service.

    Args:
        report_id:      unique identifier for this report
        xml_content:    XML string of the DOM
        json_content:   JSON string of the DOM
        extracted_data: original extracted dict (patient_info, blood_tests, etc.)
        mapped_data:    list of (ontology_path, value_dict) tuples
        report_type:    type of report (blood, ecg, radiology, etc.)

    Returns:
        record ID (int) or None on duplicate
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Extract patient info
    pi = extracted_data.get("patient_info", {})

    # Determine report type from extracted data
    if not report_type or report_type == "blood":
        if extracted_data.get("radiology"):
            report_type = "radiology"
        elif extracted_data.get("blood_tests"):
            report_type = "blood"

    # Generate a file URL (simulating OpenMDR file storage)
    file_id = report_id.replace(" ", "_")
    file_url = f"http://localhost:5000/api/files/{file_id}.json"

    try:
        cursor.execute("""
            INSERT INTO metadata_records
                (report_id, report_type, patient_name, patient_id, patient_age,
                 patient_gender, report_date, xml_content, json_content, file_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            report_id,
            report_type,
            pi.get("name", ""),
            pi.get("id", ""),
            pi.get("age"),
            pi.get("gender", ""),
            pi.get("date", ""),
            xml_content,
            json_content,
            file_url,
        ))

        record_id = cursor.lastrowid

        # Store individual values for searching
        for path, value_dict in mapped_data:
            term_name = path[-1]  # leaf node name
            ontology_path = " > ".join(path)
            value = value_dict.get("value")
            unit = value_dict.get("unit", "")

            numeric_val = None
            text_val = None
            if isinstance(value, (int, float)):
                numeric_val = float(value)
            else:
                text_val = str(value) if value else ""

            cursor.execute("""
                INSERT INTO metadata_values
                    (record_id, ontology_path, term_name, numeric_value, text_value, unit)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (record_id, ontology_path, term_name, numeric_val, text_val, unit))

        conn.commit()
        print(f"    Stored record: {report_id} (DB ID: {record_id}, type: {report_type})")
        return record_id

    except sqlite3.IntegrityError:
        print(f"    WARNING: Record '{report_id}' already exists. Skipping.")
        conn.rollback()
        return None
    finally:
        conn.close()


def read_record(report_id):
    """Retrieve a single metadata record by report_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM metadata_records WHERE report_id = ?", (report_id,))
    row = cursor.fetchone()
    conn.close()

    if row:
        return dict(row)
    return None


def read_record_values(report_id):
    """Retrieve all metadata values for a report."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT mv.* FROM metadata_values mv
        JOIN metadata_records mr ON mv.record_id = mr.id
        WHERE mr.report_id = ?
    """, (report_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_record(report_id, xml_content=None, json_content=None):
    """Update an existing record's XML/JSON content."""
    conn = get_connection()
    cursor = conn.cursor()

    updates = []
    params = []
    if xml_content:
        updates.append("xml_content = ?")
        params.append(xml_content)
    if json_content:
        updates.append("json_content = ?")
        params.append(json_content)

    updates.append("updated_at = ?")
    params.append(datetime.now().isoformat())
    params.append(report_id)

    cursor.execute(
        f"UPDATE metadata_records SET {', '.join(updates)} WHERE report_id = ?",
        params
    )
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


def delete_record(report_id):
    """Delete a metadata record and all its associated values."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM metadata_records WHERE report_id = ?", (report_id,))
        row = cursor.fetchone()
        if row:
            cursor.execute("DELETE FROM metadata_values WHERE record_id = ?", (row["id"],))
            cursor.execute("DELETE FROM metadata_records WHERE report_id = ?", (report_id,))
            conn.commit()
            return True
        return False
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────────────────
#  LLM ENHANCEMENT — runs the slow hybrid extractor in a background thread
# ──────────────────────────────────────────────────────────────────────
# Uploads use the fast heuristic extractor so the page never hangs. The LLM
# pass is opt-in: the user clicks "Enhance with LLM" on a report, which spawns
# a background thread here. The record is re-built and replaced when the LLM
# finishes; the user just refreshes the page. `_enhance_status` lets the
# report page show a live "running / done / error" banner.

_enhance_status = {}            # report_id -> "running" | "done" | {"error": msg}
_enhance_lock = threading.Lock()   # guards the _enhance_status dict
_llm_lock = threading.Lock()       # serialises GPU/model access across threads
_ENHANCE_SAMPLE_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "sample_reports")
_ENHANCE_OUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "output")


def _run_enhance(report_id):
    """Background worker: re-extract a stored report with the hybrid
    (heuristic + chunked-LLM) extractor, rebuild the DOM and conditions, and
    replace the record. Runs off the request thread so the UI never blocks."""
    try:
        # Also generate output files to match CLI behavior
        out_base = os.path.join(os.path.dirname(__file__), "output")
        # Force-reload the rule modules so a long-running server picks up
        # edits to medical_conditions.py / condition_linker.py without a
        # full restart. Cheap (microseconds) compared to the LLM pass.
        import importlib
        import medical_conditions, condition_linker
        importlib.reload(medical_conditions)
        importlib.reload(condition_linker)
        from inference_pipeline import extract_metadata
        from dom_generator import generate_dom_from_extraction, save_dom_html
        from condition_linker import evaluate_conditions, attach_conditions
        import xml.etree.ElementTree as ET

        raw_path = os.path.join(_ENHANCE_SAMPLE_DIR, f"{report_id}.txt")
        if not os.path.isfile(raw_path):
            with _enhance_lock:
                _enhance_status[report_id] = {"error": "raw text not found"}
            return
        with open(raw_path, encoding="utf-8") as fp:
            report_text = fp.read()

        # The slow part — hybrid extraction (chunked LLM + heuristic).
        # Serialised: concurrent model.generate() calls on the one shared
        # model are not thread-safe and would risk a GPU OOM on the 8 GB card,
        # so two quick uploads queue their LLM passes here.
        with _llm_lock:
            extracted = extract_metadata(report_text, use_llm="hybrid")

        dom_root, term_map = generate_dom_from_extraction(extracted, report_id)
        matches = evaluate_conditions(dom_root)
        if matches:
            attach_conditions(dom_root, matches)
        xml_content = ET.tostring(dom_root, encoding='unicode',
                                  xml_declaration=True)
        json_content = json.dumps(extracted, indent=2, ensure_ascii=False)
        report_type = "radiology" if extracted.get("radiology") else "blood"

        # Replace the record (delete + recreate keeps metadata_values in sync).
        delete_record(report_id)
        create_record(
            report_id=report_id, xml_content=xml_content,
            json_content=json_content, extracted_data=extracted,
            mapped_data=term_map, report_type=report_type,
        )

        for sub in ("xml", "json", "html"):
            os.makedirs(os.path.join(_ENHANCE_OUT_DIR, sub), exist_ok=True)
        with open(os.path.join(_ENHANCE_OUT_DIR, "xml", f"{report_id}.xml"),
                  "w", encoding="utf-8") as fp:
            fp.write(xml_content)
        with open(os.path.join(_ENHANCE_OUT_DIR, "json", f"{report_id}.json"),
                  "w", encoding="utf-8") as fp:
            fp.write(json_content)
        save_dom_html(dom_root,
                      os.path.join(out_base, "html", f"{report_id}.html"),
                      anonymize=True)
        try:
            from openmdr_bridge import push_one
            push_one(report_id)
        except Exception:
            pass

        with _enhance_lock:
            _enhance_status[report_id] = "done"
    except Exception as e:
        import traceback
        traceback.print_exc()
        with _enhance_lock:
            _enhance_status[report_id] = {"error": str(e)}


def list_all_records():
    """List all stored records (summary view)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT report_id, report_type, patient_name, patient_id, patient_age,
               patient_gender, report_date, file_url, created_at
        FROM metadata_records
        ORDER BY created_at
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_record_count():
    """Get total number of records in the store."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM metadata_records")
    row = cursor.fetchone()
    conn.close()
    return row["cnt"] if row else 0


# ──────────────────────────────────────────────────────────────────────
#  SEARCH (matching OpenMDR's Search Service)
# ──────────────────────────────────────────────────────────────────────

def search(term=None, operator=None, value=None, gender=None,
           age_min=None, age_max=None, report_type=None):
    """
    Search across all stored metadata.

    Examples:
        search(term="Hemoglobin", operator="<", value=13)
        search(term="LDL", operator=">", value=100, gender="Male")
        search(gender="Female", age_min=20, age_max=40)

    Args:
        term:        medical term name (e.g. "Hemoglobin", "LDL")
        operator:    comparison operator ("<", ">", "<=", ">=", "=")
        value:       numeric value to compare against
        gender:      filter by patient gender
        age_min:     minimum patient age
        age_max:     maximum patient age
        report_type: filter by report type (blood, ecg, radiology)

    Returns:
        List of matching records with their values.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = """
        SELECT DISTINCT
            mr.report_id, mr.report_type, mr.patient_name, mr.patient_id,
            mr.patient_age, mr.patient_gender, mr.report_date
    """

    # Include the matched value if searching by term
    if term:
        query += ", mv.term_name, mv.numeric_value, mv.text_value, mv.unit"

    query += " FROM metadata_records mr"

    # Join with values table if searching by term
    if term:
        query += " JOIN metadata_values mv ON mv.record_id = mr.id"

    conditions = []
    params = []

    if term:
        conditions.append("LOWER(mv.term_name) = LOWER(?)")
        params.append(term)

    if operator and value is not None and term:
        valid_ops = {"<": "<", ">": ">", "<=": "<=", ">=": ">=", "=": "="}
        op = valid_ops.get(operator)
        if op:
            conditions.append(f"mv.numeric_value {op} ?")
            params.append(float(value))

    if gender:
        conditions.append("LOWER(mr.patient_gender) = LOWER(?)")
        params.append(gender)

    if age_min is not None:
        conditions.append("mr.patient_age >= ?")
        params.append(age_min)

    if age_max is not None:
        conditions.append("mr.patient_age <= ?")
        params.append(age_max)

    if report_type:
        conditions.append("LOWER(mr.report_type) = LOWER(?)")
        params.append(report_type)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY mr.report_id"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]


def search_by_ontology_path(path_prefix):
    """
    Search records that contain values under a specific ontology path.
    E.g. path_prefix="BloodTests > CBC" returns all records with CBC tests.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT mr.report_id, mr.patient_name, mr.patient_age,
               mr.patient_gender, mv.ontology_path, mv.term_name,
               mv.numeric_value, mv.text_value, mv.unit
        FROM metadata_records mr
        JOIN metadata_values mv ON mv.record_id = mr.id
        WHERE mv.ontology_path LIKE ?
        ORDER BY mr.report_id, mv.ontology_path
    """, (f"%{path_prefix}%",))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def full_text_search(query_text):
    """
    Simple full-text search across XML/JSON content.
    Searches for the query string in the stored XML/JSON content.
    """
    conn = get_connection()
    cursor = conn.cursor()
    # Escape SQL LIKE wildcards so % and _ are treated as literals
    escaped = query_text.replace("%", "\\%").replace("_", "\\_")
    cursor.execute("""
        SELECT report_id, report_type, patient_name, patient_id, patient_age,
               patient_gender, report_date
        FROM metadata_records
        WHERE xml_content LIKE ? ESCAPE '\\' OR json_content LIKE ? ESCAPE '\\'
    """, (f"%{escaped}%", f"%{escaped}%"))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_terms():
    """Get a list of all unique medical terms stored in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT term_name, unit, COUNT(*) as record_count,
               AVG(numeric_value) as avg_value,
               MIN(numeric_value) as min_value,
               MAX(numeric_value) as max_value
        FROM metadata_values
        WHERE numeric_value IS NOT NULL
        GROUP BY term_name
        ORDER BY term_name
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_abnormal_values():
    """
    Find all values that fall outside their ontology reference ranges.
    Uses the ontology to determine normal ranges.
    """
    from medical_ontology import ONTOLOGY_TREE, resolve_alias, get_node

    results = []
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT mv.term_name, mv.numeric_value, mv.unit, mv.ontology_path,
               mr.report_id, mr.patient_name, mr.patient_age, mr.patient_gender
        FROM metadata_values mv
        JOIN metadata_records mr ON mv.record_id = mr.id
        WHERE mv.numeric_value IS NOT NULL
        ORDER BY mv.term_name
    """)
    rows = cursor.fetchall()
    conn.close()

    for row in rows:
        row_dict = dict(row)
        # Try to get reference range from ontology
        path = resolve_alias(row_dict["term_name"])
        if path:
            node = get_node(path)
            if isinstance(node, dict) and "ref_range" in node:
                ref = node["ref_range"]
                val = row_dict["numeric_value"]
                is_abnormal = False

                def _out_of_range(v, low, high):
                    if low is not None and v < low:
                        return True
                    if high is not None and v > high:
                        return True
                    return False

                if isinstance(ref, tuple):
                    low, high = ref
                    if _out_of_range(val, low, high):
                        is_abnormal = True
                        row_dict["ref_low"] = low
                        row_dict["ref_high"] = high
                elif isinstance(ref, dict):
                    # Gender-specific ranges
                    gender = (row_dict.get("patient_gender") or "").lower()
                    if gender in ref:
                        low, high = ref[gender]
                        if _out_of_range(val, low, high):
                            is_abnormal = True
                            row_dict["ref_low"] = low
                            row_dict["ref_high"] = high
                    else:
                        # Unknown gender — flag abnormal if outside ALL ranges
                        all_abnormal = True
                        for g, (low, high) in ref.items():
                            if not _out_of_range(val, low, high):
                                all_abnormal = False
                                break
                        if all_abnormal:
                            # Use the widest range for reference display (skip None bounds)
                            all_lows = [r[0] for r in ref.values() if r[0] is not None]
                            all_highs = [r[1] for r in ref.values() if r[1] is not None]
                            row_dict["ref_low"] = min(all_lows) if all_lows else None
                            row_dict["ref_high"] = max(all_highs) if all_highs else None
                            is_abnormal = True

                if is_abnormal:
                    row_dict["status"] = "ABNORMAL"
                    results.append(row_dict)

    return results


# ──────────────────────────────────────────────────────────────────────
#  UTILITY
# ──────────────────────────────────────────────────────────────────────

def reset_db():
    """Delete and reinitialize the database."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"  Deleted existing database: {DB_PATH}")
    init_db()


def print_store_summary():
    """Print a summary of all stored records."""
    records = list_all_records()
    print(f"\n{'=' * 70}")
    print(f"  OpenMDR Store Summary — {len(records)} records")
    print(f"{'=' * 70}")
    print(f"  {'Report ID':<35} {'Patient':<25} {'Age':>4}  {'Gender':>6}  {'Type':<10}")
    print(f"  {'-'*35} {'-'*25} {'-'*4}  {'-'*6}  {'-'*10}")
    for r in records:
        age = r['patient_age'] if r['patient_age'] else 'N/A'
        gender = r['patient_gender'] if r['patient_gender'] else 'N/A'
        print(f"  {r['report_id']:<35} {r['patient_name']:<25} {str(age):>4}  {gender:>6}  {r.get('report_type', 'N/A'):<10}")


# ──────────────────────────────────────────────────────────────────────
#  FLASK REST API SERVER
#  Implements the same SOA endpoints as the original OpenMDR server:
#    - Create Service  (port 3031 in original → /api/create/*)
#    - Storage Service (port 3032 in original → /api/store/*)
#    - Search Service  (port 3033 in original → /api/search/*)
#    - Metadata Registry (port 3000 in original → /api/metadata/*)
# ──────────────────────────────────────────────────────────────────────

def create_flask_app():
    """Create a Flask app with REST API endpoints matching OpenMDR's SOA."""
    try:
        from flask import (
            Flask, request, jsonify, send_from_directory, render_template,
            Response, abort, redirect,
        )
    except ImportError:
        print("  Flask not installed. Install with: pip install flask")
        return None

    import json as _json
    import xml.etree.ElementTree as _ET
    from markupsafe import Markup, escape as _escape
    from dom_generator import (
        generate_dom_from_extraction, dom_to_xml_string, dom_to_dict,
    )
    from dom_visualizer import render_svg
    from anonymizer import anonymize_dom
    from medical_ontology import ONTOLOGY_TREE
    from medical_conditions import CONDITION_ONTOLOGY, iter_conditions
    from inference_pipeline import extract_metadata

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    SAMPLE_DIR = os.path.join(BASE_DIR, "sample_reports")

    app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))

    # Ensure output dirs exist for file serving
    output_dir = os.path.join(BASE_DIR, "output")
    os.makedirs(os.path.join(output_dir, "xml"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "json"), exist_ok=True)
    os.makedirs(os.path.join(output_dir, "html"), exist_ok=True)

    # ── Dashboard helpers ─────────────────────────────────────────
    def _stats():
        records = list_all_records()
        terms = get_all_terms()
        conds = 0
        abn = len(get_abnormal_values())
        for r in records:
            rec = read_record(r["report_id"])
            if rec and rec.get("xml_content") and "<Conditions>" in rec["xml_content"]:
                # crude but correct: count <Condition elements
                conds += rec["xml_content"].count("<Condition ")
        return {"records": len(records), "terms": len(terms),
                "conditions": conds, "abnormals": abn}

    def _ctx(active):
        from flask import request
        anonymize_mode = request.args.get('anonymize', 'on') != 'off'
        return {"active": active, "stats": _stats(), "anonymize_mode": anonymize_mode}

    def _extract_conditions_from_xml(xml_str):
        """Parse <Conditions> from stored XML into the dict shape our
        templates expect. Same shape dom_to_dict emits for the branch."""
        if not xml_str:
            return []
        try:
            root = _ET.fromstring(xml_str)
        except _ET.ParseError:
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
                "evidence": [
                    {k: v for k, v in {
                        "leaf":      ev.get("leaf", ""),
                        "op":        ev.get("op"),
                        "threshold": ev.get("threshold"),
                        "observed":  ev.get("observed"),
                        "unit":      ev.get("unit"),
                        "keyword":   ev.get("keyword"),
                        "phrase":    ev.get("phrase"),
                    }.items() if v}
                    for ev in c.findall(f"{ns}Evidence")
                ],
            })
        return out

    def _ontology_tree_html(tree, is_leaf_fn=None):
        """Render a nested dict ontology as collapsible <ul class='tree'>."""
        def _render(node, name):
            if not isinstance(node, dict) or (is_leaf_fn and is_leaf_fn(node)):
                # Leaf — emit node metadata
                meta_bits = []
                if isinstance(node, dict):
                    for k in ("unit", "ref_range", "type", "icd10", "mondo",
                              "snomed", "umls_cui"):
                        v = node.get(k)
                        if v:
                            meta_bits.append(f"{k}={v}")
                meta = f' <span class="meta">{_escape(" · ".join(meta_bits))}</span>' if meta_bits else ""
                interp = ""
                if isinstance(node, dict) and node.get("interprets"):
                    paths = [" > ".join(p) for p in node["interprets"]]
                    interp = f'<div class="interprets">interprets: {_escape(", ".join(paths))}</div>'
                return f'<li class="leaf">{_escape(name)}{meta}{interp}</li>'
            children = [(k, v) for k, v in node.items()
                        if not (isinstance(v, dict) and is_leaf_fn and is_leaf_fn(v) and False)]
            inner = "".join(_render(v, k) for k, v in node.items())
            return (f'<li class="branch"><span class="toggle">{_escape(name)}</span>'
                    f'<ul>{inner}</ul></li>')

        top_items = "".join(_render(v, k) for k, v in tree.items())
        return Markup(f'<ul class="tree">{top_items}</ul>')

    def _count_leaves(tree, leaf_test=lambda n: isinstance(n, dict) and "type" in n):
        if not isinstance(tree, dict):
            return 0
        if leaf_test(tree):
            return 1
        return sum(_count_leaves(v, leaf_test) for v in tree.values())

    # ── Landing Page (content-negotiated) ─────────────────────────
    @app.route('/')
    def home():
        # API clients asking for JSON get the endpoint index.
        wants_html = "text/html" in (request.headers.get("Accept") or "")
        if not wants_html:
            records = list_all_records()
            terms = get_all_terms()
            return jsonify({
                "service": "OpenMDR Metadata Registry",
                "version": "2.0",
                "status": "running",
                "records": len(records),
                "unique_terms": len(terms),
                "endpoints": {
                    "dashboard":    "GET  /dashboard/reports",
                    "list_all":     "GET  /api/metadata",
                    "read_one":     "GET  /api/metadata/<report_id>",
                    "read_values":  "GET  /api/metadata/<report_id>/values",
                    "read_xml":     "GET  /api/metadata/<report_id>/xml",
                    "read_json":    "GET  /api/metadata/<report_id>/json",
                    "delete":       "DELETE /api/metadata/<report_id>",
                    "search":       "GET  /api/search?term=...&operator=...&value=...",
                    "search_text":  "GET  /api/search/text?q=...",
                    "search_path":  "GET  /api/search/path?prefix=...",
                    "all_terms":    "GET  /api/terms",
                    "abnormals":    "GET  /api/abnormals",
                    "summary":      "GET  /api/summary",
                }
            })

        # Browser landing — go straight to the reports gallery.
        return redirect("/dashboard/reports")

    # ── Dashboard: upload a new report ────────────────────────────
    @app.route('/dashboard/upload', methods=['GET', 'POST'])
    def dash_upload():
        if request.method == 'GET':
            return render_template("upload.html", result=None, **_ctx("upload"))

        # ── POST: process uploaded file ──
        f = request.files.get("report_file")
        if not f or f.filename == '':
            return render_template("upload.html",
                                   result={"error": "No file selected."},
                                   **_ctx("upload"))

        filename = f.filename.lower()
        try:
            # ── Step 1: extract raw text from the file ──
            if filename.endswith('.txt'):
                report_text = f.read().decode('utf-8', errors='replace')

            elif filename.endswith('.pdf'):
                # Delegate to the pipeline's PDF extractor — it prefers
                # pdfplumber (preserves column geometry) and strips header /
                # footer / method-of-measurement noise before regex sees it.
                from inference_pipeline import extract_pdf_text
                report_text = extract_pdf_text(f.read())

            elif filename.endswith('.docx'):
                import docx, io
                doc = docx.Document(io.BytesIO(f.read()))
                report_text = "\n".join(p.text for p in doc.paragraphs)

            else:
                return render_template("upload.html",
                    result={"error": f"Unsupported file type: {filename}. "
                                     f"Please upload .txt, .pdf, or .docx."},
                    **_ctx("upload"))

            if not report_text.strip():
                return render_template("upload.html",
                    result={"error": "The uploaded file appears to be empty or "
                                     "unreadable. Please check the file."},
                    **_ctx("upload"))

            # ── Step 2: NLP extraction ──
            # Upload uses the FAST heuristic extractor so the page returns in
            # ~1-2 s and never hangs — even on a 20-page PDF. The slower,
            # chunked-LLM hybrid pass is opt-in: the report page has an
            # "Enhance with LLM" button that runs it in the background.
            from inference_pipeline import extract_metadata
            extracted = extract_metadata(report_text, use_llm=False)

            # ── Step 3: DOM generation + conditions ──
            # Force-reload the rule modules so a long-running server picks
            # up edits to medical_conditions.py / condition_linker.py
            # without needing a full restart.
            import importlib
            import medical_conditions, condition_linker
            importlib.reload(medical_conditions)
            importlib.reload(condition_linker)
            from dom_generator import generate_dom_from_extraction
            from condition_linker import evaluate_conditions, attach_conditions
            import xml.etree.ElementTree as ET
            import uuid, os, json

            # Build a report ID from filename
            base = os.path.splitext(os.path.basename(f.filename))[0]
            report_id = base.replace(' ', '_').replace('-', '_').lower()

            # Make unique if it already exists
            if read_record(report_id):
                report_id = f"{report_id}_{uuid.uuid4().hex[:6]}"

            dom_root, term_map = generate_dom_from_extraction(extracted, report_id)

            # Condition inference post-pass
            matches = evaluate_conditions(dom_root)
            if matches:
                attach_conditions(dom_root, matches)

            xml_content = ET.tostring(dom_root, encoding='unicode',
                                      xml_declaration=True)

            # Build JSON
            json_content = json.dumps(extracted, indent=2, ensure_ascii=False)

            # ── Step 4: Store in database ──
            pi = extracted.get("patient_info", {})
            patient_name = pi.get("name", "")
            report_type  = "radiology" if extracted.get("radiology") else "blood"

            create_record(
                report_id=report_id,
                xml_content=xml_content,
                json_content=json_content,
                extracted_data=extracted,
                mapped_data=term_map,
                report_type=report_type,
            )

            # Automatically push to the original MongoDB Registry (localhost:8080)
            from openmdr_bridge import push_one
            push_one(report_id)

            # Save output files
            out_base = os.path.join(os.path.dirname(__file__), "output")
            os.makedirs(os.path.join(out_base, "xml"),  exist_ok=True)
            
            # Save the raw text to sample_reports so the dashboard can load it
            with open(os.path.join(SAMPLE_DIR, f"{report_id}.txt"), "w", encoding="utf-8") as f_out:
                f_out.write(report_text)
            os.makedirs(os.path.join(out_base, "json"), exist_ok=True)
            os.makedirs(os.path.join(out_base, "html"), exist_ok=True)

            with open(os.path.join(out_base, "xml", f"{report_id}.xml"), "w",
                      encoding="utf-8") as fp:
                fp.write(xml_content)
            with open(os.path.join(out_base, "json", f"{report_id}.json"), "w",
                      encoding="utf-8") as fp:
                fp.write(json_content)

            # Generate standalone HTML
            from dom_generator import save_dom_html
            save_dom_html(dom_root, os.path.join(out_base, "html", f"{report_id}.html"), anonymize=True)

            # ── Step 5: auto-start the LLM pass in the background ──
            # The heuristic record above is the instant preview. The chunked
            # LLM (hybrid) extraction now starts automatically — no button
            # click — and replaces the record when it finishes. The user is
            # redirected straight to the live report page, which shows the
            # preview plus a self-refreshing "LLM running" banner.
            with _enhance_lock:
                _enhance_status[report_id] = "running"
            threading.Thread(target=_run_enhance, args=(report_id,),
                             daemon=True).start()

            return redirect(f'/dashboard/reports/{report_id}')

        except Exception as e:
            import traceback
            traceback.print_exc()
            return render_template("upload.html",
                result={"error": f"Processing failed: {str(e)}"},
                **_ctx("upload"))

    # ── Dashboard: reports gallery ────────────────────────────────
    @app.route('/dashboard/reports')
    def dash_reports():
        records = list_all_records()
        # Build per-report abnormal counts from the ontology-aware detector
        # (metadata_values has no 'status' column).
        all_abnormals = get_abnormal_values()
        abn_by_report = {}
        for a in all_abnormals:
            abn_by_report[a["report_id"]] = abn_by_report.get(a["report_id"], 0) + 1

        enriched = []
        for r in records:
            rec = read_record(r["report_id"])
            conds = _extract_conditions_from_xml((rec or {}).get("xml_content", ""))
            row = dict(r)
            row["abnormal_count"] = abn_by_report.get(r["report_id"], 0)
            row["condition_count"] = len(conds)
            enriched.append(row)
            
        ctx = _ctx("reports")
        if ctx.get("anonymize_mode"):
            from anonymizer import anonymize_results
            enriched = anonymize_results(enriched)
            
        return render_template("reports_gallery.html",
                               reports=enriched, **ctx)

    # ── Dashboard: per-report drill-down ──────────────────────────
    @app.route('/dashboard/reports/<report_id>')
    def dash_report_detail(report_id):
        rec = read_record(report_id)
        if not rec:
            abort(404)
            
        ctx = _ctx("reports")
        if ctx.get("anonymize_mode"):
            from anonymizer import anonymize_record
            rec = anonymize_record(dict(rec))

        # 1. Raw text
        raw_path = os.path.join(SAMPLE_DIR, f"{report_id}.txt")
        raw_text = ""
        if os.path.isfile(raw_path):
            with open(raw_path, encoding="utf-8") as f:
                raw_text = f.read()

        # 2. Extracted metadata — show what was stored at ingest time. The DB's
        # json_content column holds the extraction intermediate (the dict that
        # extract_metadata produced). We render that rather than re-running the
        # extractor, so viewing a report is instant and never reloads the LLM.
        # Only if no stored JSON exists do we fall back to a quick heuristic run.
        extracted = {}
        if rec.get("json_content"):
            try:
                extracted = _json.loads(rec["json_content"])
            except (ValueError, TypeError):
                extracted = {}
        if not extracted and raw_text:
            try:
                extracted = extract_metadata(raw_text, use_llm=False)
            except Exception:
                extracted = {}
                
        if ctx.get("anonymize_mode"):
            from anonymizer import anonymize_extraction_dict, anonymize_raw_text
            raw_text = anonymize_raw_text(raw_text, extracted, id_salt="default_salt")
            extracted = anonymize_extraction_dict(extracted, id_salt="default_salt")
            
        extracted_json = _json.dumps(extracted, indent=2, ensure_ascii=False)
        # Surface the diagnostics dict to the template separately so the
        # "Extracted JSON" tab can render a warning block when the regex
        # extractor produced empty / sparse output (e.g. unfamiliar PDF
        # format). The dict is also embedded in extracted_json — passing it
        # separately just spares the template from re-parsing the JSON.
        diagnostics = extracted.get("_extraction_diagnostics") if isinstance(extracted, dict) else None
        blood_tests = extracted.get("blood_tests") if isinstance(extracted, dict) else None
        extraction_empty = not blood_tests

        # 3. DOM tree as SVG — reparse stored XML, emit SVG
        tree_svg = "<em>DOM not available.</em>"
        conditions = []
        if rec.get("xml_content"):
            try:
                dom_root = _ET.fromstring(rec["xml_content"])
                if ctx.get("anonymize_mode"):
                    from anonymizer import anonymize_dom
                    anonymize_dom(dom_root, id_salt="default_salt")
                
                # Strip namespace for the visualizer so tag names display clean
                for el in dom_root.iter():
                    if isinstance(el.tag, str) and el.tag.startswith("{"):
                        el.tag = el.tag.split("}", 1)[1]
                tree_svg = render_svg(dom_root)
                conditions = _extract_conditions_from_xml(rec["xml_content"])
            except _ET.ParseError:
                pass

        # LLM-enhancement status for the banner / button on the page.
        with _enhance_lock:
            enhance_status = _enhance_status.get(report_id)

        return render_template(
            "report_detail.html",
            report=rec,
            raw_text=raw_text,
            extracted_json=extracted_json,
            diagnostics=diagnostics,
            extraction_empty=extraction_empty,
            enhance_status=enhance_status,
            tree_svg=Markup(tree_svg),
            conditions=conditions,
            **ctx,
        )

    @app.route('/dashboard/reports/<report_id>/enhance', methods=['POST'])
    def dash_report_enhance(report_id):
        """Kick off the LLM (hybrid) re-extraction in a background thread.
        Returns immediately — the report page polls the status banner."""
        if not read_record(report_id):
            abort(404)
        with _enhance_lock:
            running = _enhance_status.get(report_id) == "running"
            if not running:
                _enhance_status[report_id] = "running"
        if not running:
            threading.Thread(target=_run_enhance, args=(report_id,),
                             daemon=True).start()
        return redirect(f'/dashboard/reports/{report_id}')

    @app.route('/dashboard/reports/<report_id>/raw')
    def dash_report_raw(report_id):
        raw_path = os.path.join(SAMPLE_DIR, f"{report_id}.txt")
        if not os.path.isfile(raw_path):
            abort(404)
        with open(raw_path, encoding="utf-8") as f:
            return Response(f.read(), mimetype="text/plain")

    # ── Dashboard: ontology browser ───────────────────────────────
    @app.route('/dashboard/ontology')
    def dash_ontology():
        diag_leaf_fn = lambda n: isinstance(n, dict) and "type" in n
        cond_leaf_fn = lambda n: isinstance(n, dict) and "mondo" in n

        diag_html = _ontology_tree_html(ONTOLOGY_TREE, is_leaf_fn=diag_leaf_fn)
        cond_html = _ontology_tree_html(CONDITION_ONTOLOGY, is_leaf_fn=cond_leaf_fn)

        diag_leaves = _count_leaves(ONTOLOGY_TREE, diag_leaf_fn)
        cond_count = sum(1 for _ in iter_conditions())

        return render_template("ontology.html",
                               diag_tree_html=diag_html,
                               cond_tree_html=cond_html,
                               diag_leaf_count=diag_leaves,
                               cond_count=cond_count,
                               **_ctx("ontology"))

    # ── Dashboard: search ─────────────────────────────────────────
    @app.route('/dashboard/search')
    def dash_search():
        term = (request.args.get("term") or "").strip()
        op = (request.args.get("operator") or "").strip()
        val = (request.args.get("value") or "").strip()
        gender = (request.args.get("gender") or "").strip()

        presets = [
            {"label": "Hemoglobin < 13",      "term": "Hemoglobin",     "operator": "<", "value": "13",  "gender": ""},
            {"label": "LDL > 100",             "term": "LDL",            "operator": ">", "value": "100", "gender": ""},
            {"label": "HbA1c >= 6.5",          "term": "HbA1c",          "operator": ">=","value": "6.5", "gender": ""},
            {"label": "TSH > 4.0",             "term": "TSH",            "operator": ">", "value": "4.0", "gender": ""},
            {"label": "Creatinine > 1.2",      "term": "Creatinine",     "operator": ">", "value": "1.2", "gender": ""},
            {"label": "Female patients",       "term": "",               "operator": "",  "value": "",    "gender": "Female"},
        ]

        submitted = bool(term or gender)
        results = []
        ctx = _ctx("search")
        if submitted:
            search_args = {}
            if term: search_args["term"] = term
            if op:   search_args["operator"] = op
            if val:
                try:    search_args["value"] = float(val)
                except ValueError: pass
            if gender: search_args["gender"] = gender
            results = search(**search_args)
            
            if ctx.get("anonymize_mode"):
                from anonymizer import anonymize_results
                results = anonymize_results(results)

        return render_template(
            "search.html",
            q={"term": term, "operator": op or "<", "value": val, "gender": gender},
            presets=presets, submitted=submitted, results=results,
            **ctx,
        )

    # ── Dashboard: anonymization split view ───────────────────────
    # ── Metadata Registry (list / read / delete) ─────────────────
    @app.route('/api/metadata', methods=['GET'])
    def api_list():
        return jsonify({
            "success": True,
            "count": get_record_count(),
            "records": list_all_records()
        })

    @app.route('/api/metadata/<report_id>', methods=['GET'])
    def api_read(report_id):
        record = read_record(report_id)
        if record:
            return jsonify({"success": True, "record": record})
        return jsonify({"success": False, "message": "Not found"}), 404

    @app.route('/api/metadata/<report_id>/values', methods=['GET'])
    def api_read_values(report_id):
        values = read_record_values(report_id)
        return jsonify({"success": True, "count": len(values), "values": values})

    @app.route('/api/metadata/<report_id>/xml', methods=['GET'])
    def api_read_xml(report_id):
        record = read_record(report_id)
        if record and record.get("xml_content"):
            from flask import Response
            return Response(record["xml_content"], mimetype='application/xml')
        return jsonify({"success": False, "message": "Not found"}), 404

    @app.route('/api/metadata/<report_id>/json', methods=['GET'])
    def api_read_json(report_id):
        record = read_record(report_id)
        if record and record.get("json_content"):
            return app.response_class(
                response=record["json_content"],
                mimetype='application/json'
            )
        return jsonify({"success": False, "message": "Not found"}), 404

    @app.route('/api/metadata/<report_id>', methods=['DELETE'])
    def api_delete(report_id):
        if delete_record(report_id):
            return jsonify({"success": True, "message": f"Record '{report_id}' deleted"})
        return jsonify({"success": False, "message": "Not found"}), 404

    # ── Create Service (REST endpoint for client) ─────────────────
    @app.route('/api/create/metadata', methods=['POST'])
    def api_create():
        data = request.get_json()
        if not data or 'report_id' not in data:
            return jsonify({"success": False, "message": "Missing report_id"}), 400

        # Reconstruct mapped_data from serialized format
        mapped_raw = data.get("mapped_data", [])
        mapped_data = []
        for item in mapped_raw:
            path = tuple(item.get("path", []))
            values = item.get("values", {})
            mapped_data.append((path, values))

        record_id = create_record(
            report_id=data["report_id"],
            xml_content=data.get("xml_content", ""),
            json_content=data.get("json_content", ""),
            extracted_data=data.get("extracted_data", {}),
            mapped_data=mapped_data,
            report_type=data.get("report_type", "blood"),
        )
        if record_id is not None:
            return jsonify({"success": True, "record_id": record_id}), 201
        return jsonify({"success": False, "message": "Duplicate or error"}), 409

    # ── Search Service ────────────────────────────────────────────
    @app.route('/api/search', methods=['GET'])
    def api_search():
        term = request.args.get('term')
        operator = request.args.get('operator')
        value = request.args.get('value')
        gender = request.args.get('gender')
        age_min = request.args.get('age_min')
        age_max = request.args.get('age_max')
        report_type = request.args.get('report_type')

        try:
            if value:
                value = float(value)
            if age_min:
                age_min = int(age_min)
            if age_max:
                age_max = int(age_max)
        except (ValueError, TypeError):
            return jsonify({"success": False, "message": "Invalid numeric parameter"}), 400

        results = search(term=term, operator=operator, value=value,
                         gender=gender, age_min=age_min, age_max=age_max,
                         report_type=report_type)
        return jsonify({
            "success": True,
            "count": len(results),
            "results": results
        })

    @app.route('/api/search/text', methods=['GET'])
    def api_search_text():
        q = request.args.get('q', '')
        results = full_text_search(q)
        return jsonify({
            "success": True,
            "query": q,
            "count": len(results),
            "results": results
        })

    @app.route('/api/search/path', methods=['GET'])
    def api_search_path():
        prefix = request.args.get('prefix', '')
        results = search_by_ontology_path(prefix)
        return jsonify({
            "success": True,
            "path_prefix": prefix,
            "count": len(results),
            "results": results
        })

    # ── Summary / Analytics ───────────────────────────────────────
    @app.route('/api/terms', methods=['GET'])
    def api_terms():
        terms = get_all_terms()
        return jsonify({"success": True, "count": len(terms), "terms": terms})

    @app.route('/api/abnormals', methods=['GET'])
    def api_abnormals():
        abnormals = get_abnormal_values()
        return jsonify({
            "success": True,
            "count": len(abnormals),
            "abnormal_values": abnormals
        })

    @app.route('/api/summary', methods=['GET'])
    def api_summary():
        records = list_all_records()
        terms = get_all_terms()
        abnormals = get_abnormal_values()
        return jsonify({
            "success": True,
            "total_records": len(records),
            "unique_terms": len(terms),
            "abnormal_values": len(abnormals),
            "records": records,
            "term_summary": terms,
        })

    # ── Static file serving (XML/JSON/HTML output files) ──────────
    @app.route('/files/xml/<filename>')
    def serve_xml(filename):
        return send_from_directory(os.path.join(output_dir, "xml"), filename)

    @app.route('/files/json/<filename>')
    def serve_json(filename):
        return send_from_directory(os.path.join(output_dir, "json"), filename)

    @app.route('/files/html/<filename>')
    def serve_html(filename):
        return send_from_directory(os.path.join(output_dir, "html"), filename)

    # Alias matching the real filesystem layout so the dashboard <iframe>
    # src="/output/html/..." resolves without a rewrite.
    @app.route('/output/<subdir>/<filename>')
    def serve_output(subdir, filename):
        if subdir not in ("xml", "json", "html", "tree"):
            abort(404)
        return send_from_directory(os.path.join(output_dir, subdir), filename)

    return app


# ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    if "--serve" in sys.argv:
        app = create_flask_app()
        if app:
            init_db()
            port = 5000
            print(f"\n{'=' * 60}")
            print(f"  OpenMDR REST API Server")
            print(f"  http://localhost:{port}")
            print(f"{'=' * 60}")
            print(f"  Endpoints:")
            print(f"    GET  /api/metadata          - List all records")
            print(f"    GET  /api/metadata/<id>      - Read one record")
            print(f"    GET  /api/search?term=...    - Search by term/value")
            print(f"    GET  /api/terms              - List all terms")
            print(f"    GET  /api/abnormals          - Find abnormal values")
            print(f"    GET  /api/summary            - Full summary")
            print(f"{'=' * 60}\n")
            app.run(debug=False, port=port)
    elif "--reset" in sys.argv:
        reset_db()
    else:
        print("OpenMDR Metadata Store")
        print("Usage:")
        print("  python openmdr_server.py --serve   # start REST API server")
        print("  python openmdr_server.py --reset   # reset database")
        print()
        init_db()
        print_store_summary()
