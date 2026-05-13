"""
OpenMDR Python → Node bridge
=============================
Reads records from our SQLite store and POSTs them to the original
OpenMDR Node.js Storage Service (port 3032), so the AngularJS UI at
port 8080 can display them in the official OpenMDR registry format.

Our ML pipeline stays Python; storage is mirrored into MongoDB via the
Node Storage service so judges can see both sides of the integration.

Usage:
    python openmdr_bridge.py                    # push all records
    python openmdr_bridge.py <report_id>        # push a single record
"""

import json
import sys
import urllib.error
import urllib.request

from openmdr_server import DB_PATH, list_all_records, read_record_values

STORAGE_URL = "http://localhost:3032/api/store/data"


def _to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def map_record(rec, values):
    """Convert one SQLite record + its values into the OpenMDR blood-report
    JSON format accepted by POST /api/store/data. The Storage Service only
    accepts type=='blood' or type=='ecg' — we use 'blood' for everything
    so the MongoDB insert succeeds.
    """
    patient = {
        "name": rec.get("patient_name") or "Unknown",
        "gender": rec.get("patient_gender") or "",
        "age": _to_int(rec.get("patient_age")),
    }

    tests = []
    for v in values:
        tests.append({
            "name": v.get("term_name") or "",
            "presence": str(v.get("numeric_value")) if v.get("numeric_value") is not None else (v.get("text_value") or ""),
            "unit": v.get("unit") or "",
            "ontology_path": v.get("ontology_path") or "",
        })

    title = f"Medical Report — {patient['name']}"
    if rec.get("report_date"):
        title += f" ({rec['report_date']})"

    return {
        "type": "blood",
        "title": title,
        "author": "OpenMDR-Pipeline",
        "patient": patient,
        "patient-details": dict(patient),
        "number-of-tests": len(tests),
        "tests": tests,
        "diagnosis/results": "",
        "openmdr_report_id": rec.get("report_id"),
        "source_report_type": rec.get("report_type") or "blood",
    }


def push_record(payload, storage_url=STORAGE_URL, timeout=5):
    """POST a single payload to the Storage Service. Returns (ok, message)."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        storage_url, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
                return bool(parsed.get("success")), parsed.get("message", body)
            except json.JSONDecodeError:
                return resp.status == 200, body
    except urllib.error.URLError as e:
        return False, f"Connection error: {e.reason}"
    except Exception as e:
        return False, f"Error: {e}"


def reindex_elasticsearch():
    import subprocess
    import os
    print("[bridge] Triggering Elasticsearch re-index...")
    search_service_dir = os.path.join(
        os.path.dirname(__file__), 
        "OpenMDRServer", "Code", "Code", "MetadataRegistryServices", "Search Service"
    )
    if os.path.exists(search_service_dir):
        try:
            subprocess.run(
                ["node", "indexingData.js"], 
                cwd=search_service_dir, 
                check=True, 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL
            )
            print("[bridge] Elasticsearch sync complete.")
        except Exception as e:
            print(f"[bridge] Elasticsearch sync failed: {e}")
    else:
        print("[bridge] Search Service directory not found, skipping ES sync.")


def push_all(storage_url=STORAGE_URL):
    """Push every record in our SQLite store to the Node Storage service."""
    records = list_all_records()
    if not records:
        print("[bridge] No records in SQLite store — run the pipeline first.")
        return 0, 0

    ok = 0
    fail = 0
    for rec in records:
        rid = rec["report_id"]
        values = read_record_values(rid)
        payload = map_record(rec, values)
        success, msg = push_record(payload, storage_url)
        status = "OK" if success else "FAIL"
        print(f"[bridge] {rid:<20} {status:<4} {msg}")
        if success:
            ok += 1
        else:
            fail += 1
    print(f"[bridge] {ok}/{ok + fail} records pushed to {storage_url}")
    
    if ok > 0:
        reindex_elasticsearch()
        
    return ok, fail


def push_one(report_id, storage_url=STORAGE_URL):
    """Push a single record by report_id."""
    from openmdr_server import read_record
    rec = read_record(report_id)
    if not rec:
        print(f"[bridge] No record found with report_id={report_id}")
        return False
    values = read_record_values(report_id)
    payload = map_record(rec, values)
    success, msg = push_record(payload, storage_url)
    print(f"[bridge] {report_id}: {'OK' if success else 'FAIL'} {msg}")
    
    if success:
        reindex_elasticsearch()
        
    return success


if __name__ == "__main__":
    if len(sys.argv) > 1:
        push_one(sys.argv[1])
    else:
        push_all()
