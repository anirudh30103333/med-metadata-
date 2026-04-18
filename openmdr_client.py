"""
OpenMDR REST Client — Python Client for OpenMDR Services
==========================================================
Provides a clean Python API to interact with the OpenMDR REST server.

When the REST server is running (Flask on port 5000), this client
communicates via HTTP. When the server is NOT running, it falls back
to direct database access via openmdr_server.py functions.

This implements the same interaction pattern as the original Node.js
OpenMDR microservices (Create, Storage, Search services).
"""

import json
import os

# Try importing requests for HTTP mode
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


class OpenMDRClient:
    """
    Client for the OpenMDR Metadata Registry.

    Usage:
        client = OpenMDRClient()                    # auto-detect mode
        client = OpenMDRClient(mode="direct")       # force direct DB
        client = OpenMDRClient(base_url="http://...")  # force REST

        client.create(report_id, xml, json, data, mapped)
        results = client.search(term="Hemoglobin", operator="<", value=13)
        record = client.read(report_id)
    """

    def __init__(self, base_url="http://localhost:5000", mode="auto"):
        """
        Args:
            base_url: URL of the OpenMDR REST server
            mode: "auto" (detect), "rest" (force HTTP), "direct" (force DB)
        """
        self.base_url = base_url.rstrip("/")
        self.mode = mode
        self._server_available = None

        if mode == "auto":
            self._detect_mode()
        elif mode == "rest":
            self._server_available = True
        else:
            self._server_available = False

    def _detect_mode(self):
        """Check if the REST server is running."""
        if not HAS_REQUESTS:
            print("  [OpenMDR Client] 'requests' library not installed. Using direct DB mode.")
            self._server_available = False
            return

        try:
            resp = requests.get(f"{self.base_url}/", timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("service") == "OpenMDR Metadata Registry":
                    self._server_available = True
                    print(f"  [OpenMDR Client] Connected to REST server at {self.base_url}")
                    return
        except (requests.ConnectionError, requests.Timeout):
            pass

        self._server_available = False
        print("  [OpenMDR Client] REST server not available. Using direct DB mode.")

    @property
    def using_rest(self):
        """True if using REST API, False if using direct DB access."""
        return self._server_available

    # ── CREATE ────────────────────────────────────────────────────

    def create(self, report_id, xml_content, json_content,
               extracted_data, mapped_data, report_type="blood"):
        """Create a new metadata record in the OpenMDR store."""
        if self.using_rest:
            return self._create_rest(report_id, xml_content, json_content,
                                     extracted_data, mapped_data, report_type)
        else:
            return self._create_direct(report_id, xml_content, json_content,
                                       extracted_data, mapped_data, report_type)

    def _create_rest(self, report_id, xml_content, json_content,
                     extracted_data, mapped_data, report_type):
        """Create via REST API."""
        # Convert mapped_data tuples to serializable format
        mapped_serializable = []
        for path, value_dict in mapped_data:
            mapped_serializable.append({
                "path": list(path),
                "values": value_dict
            })

        payload = {
            "report_id": report_id,
            "report_type": report_type,
            "xml_content": xml_content,
            "json_content": json_content,
            "extracted_data": extracted_data,
            "mapped_data": mapped_serializable,
        }

        try:
            resp = requests.post(
                f"{self.base_url}/api/create/metadata",
                json=payload,
                timeout=10
            )
            return resp.json()
        except Exception as e:
            print(f"    REST create failed: {e}. Falling back to direct.")
            return self._create_direct(report_id, xml_content, json_content,
                                       extracted_data, mapped_data, report_type)

    def _create_direct(self, report_id, xml_content, json_content,
                       extracted_data, mapped_data, report_type):
        """Create via direct database access."""
        from openmdr_server import create_record
        record_id = create_record(report_id, xml_content, json_content,
                                  extracted_data, mapped_data, report_type)
        return {"success": record_id is not None, "record_id": record_id}

    # ── READ ──────────────────────────────────────────────────────

    def read(self, report_id):
        """Read a single metadata record."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/api/metadata/{report_id}", timeout=5)
                return resp.json().get("record")
            except Exception:
                pass
        from openmdr_server import read_record
        return read_record(report_id)

    def read_values(self, report_id):
        """Read all metadata values for a report."""
        if self.using_rest:
            try:
                resp = requests.get(
                    f"{self.base_url}/api/metadata/{report_id}/values", timeout=5
                )
                return resp.json().get("values", [])
            except Exception:
                pass
        from openmdr_server import read_record_values
        return read_record_values(report_id)

    def read_xml(self, report_id):
        """Get the XML DOM for a report."""
        if self.using_rest:
            try:
                resp = requests.get(
                    f"{self.base_url}/api/metadata/{report_id}/xml", timeout=5
                )
                if resp.status_code == 200:
                    return resp.text
            except Exception:
                pass
        from openmdr_server import read_record
        record = read_record(report_id)
        return record.get("xml_content") if record else None

    # ── LIST ──────────────────────────────────────────────────────

    def list_all(self):
        """List all stored records."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/api/metadata", timeout=5)
                return resp.json().get("records", [])
            except Exception:
                pass
        from openmdr_server import list_all_records
        return list_all_records()

    # ── DELETE ────────────────────────────────────────────────────

    def delete(self, report_id):
        """Delete a metadata record."""
        if self.using_rest:
            try:
                resp = requests.delete(
                    f"{self.base_url}/api/metadata/{report_id}", timeout=5
                )
                return resp.json().get("success", False)
            except Exception:
                pass
        from openmdr_server import delete_record
        return delete_record(report_id)

    # ── SEARCH ────────────────────────────────────────────────────

    def search(self, term=None, operator=None, value=None,
               gender=None, age_min=None, age_max=None, report_type=None):
        """Search across all stored metadata."""
        if self.using_rest:
            try:
                params = {}
                if term: params["term"] = term
                if operator: params["operator"] = operator
                if value is not None: params["value"] = value
                if gender: params["gender"] = gender
                if age_min is not None: params["age_min"] = age_min
                if age_max is not None: params["age_max"] = age_max
                if report_type: params["report_type"] = report_type

                resp = requests.get(
                    f"{self.base_url}/api/search",
                    params=params,
                    timeout=5
                )
                return resp.json().get("results", [])
            except Exception:
                pass

        from openmdr_server import search as db_search
        return db_search(term=term, operator=operator, value=value,
                         gender=gender, age_min=age_min, age_max=age_max,
                         report_type=report_type)

    def search_text(self, query):
        """Full-text search across XML/JSON content."""
        if self.using_rest:
            try:
                resp = requests.get(
                    f"{self.base_url}/api/search/text",
                    params={"q": query},
                    timeout=5
                )
                return resp.json().get("results", [])
            except Exception:
                pass
        from openmdr_server import full_text_search
        return full_text_search(query)

    def search_by_path(self, path_prefix):
        """Search by ontology path prefix."""
        if self.using_rest:
            try:
                resp = requests.get(
                    f"{self.base_url}/api/search/path",
                    params={"prefix": path_prefix},
                    timeout=5
                )
                return resp.json().get("results", [])
            except Exception:
                pass
        from openmdr_server import search_by_ontology_path
        return search_by_ontology_path(path_prefix)

    # ── ANALYTICS ─────────────────────────────────────────────────

    def get_all_terms(self):
        """Get summary of all medical terms in the store."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/api/terms", timeout=5)
                return resp.json().get("terms", [])
            except Exception:
                pass
        from openmdr_server import get_all_terms
        return get_all_terms()

    def get_abnormals(self):
        """Get all abnormal values across all records."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/api/abnormals", timeout=5)
                return resp.json().get("abnormal_values", [])
            except Exception:
                pass
        from openmdr_server import get_abnormal_values
        return get_abnormal_values()

    def get_summary(self):
        """Get a full summary of the OpenMDR store."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/api/summary", timeout=5)
                return resp.json()
            except Exception:
                pass
        from openmdr_server import list_all_records, get_all_terms, get_abnormal_values
        records = list_all_records()
        terms = get_all_terms()
        abnormals = get_abnormal_values()
        return {
            "total_records": len(records),
            "unique_terms": len(terms),
            "abnormal_count": len(abnormals),
        }

    # ── UTILITY ───────────────────────────────────────────────────

    def ping(self):
        """Check if the OpenMDR service is reachable."""
        if self.using_rest:
            try:
                resp = requests.get(f"{self.base_url}/", timeout=2)
                return resp.status_code == 200
            except Exception:
                return False
        return True  # direct mode always works

    def reset(self):
        """Reset the database (delete all records)."""
        from openmdr_server import reset_db
        reset_db()


# ──────────────────────────────────────────────────────────────────────
#  CONVENIENCE: module-level default client
# ──────────────────────────────────────────────────────────────────────

_default_client = None

def get_client(mode="auto", force_redetect=False):
    """Get or create the default OpenMDR client.
    
    Args:
        mode: "auto", "rest", or "direct"
        force_redetect: If True, recreates the client to re-check server status.
    """
    global _default_client
    if _default_client is None or force_redetect:
        _default_client = OpenMDRClient(mode=mode)
    return _default_client


# ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  OpenMDR Client — Connection Test")
    print("=" * 60)

    client = OpenMDRClient()
    print(f"\n  Mode: {'REST API' if client.using_rest else 'Direct DB'}")
    print(f"  Ping: {'OK' if client.ping() else 'FAIL'}")

    records = client.list_all()
    print(f"  Records in store: {len(records)}")

    if records:
        print(f"\n  Stored reports:")
        for r in records:
            print(f"    - {r['report_id']} | {r.get('patient_name', 'N/A')} | {r.get('report_type', 'N/A')}")

        # Demo search
        print(f"\n  Demo search: Hemoglobin < 13")
        results = client.search(term="Hemoglobin", operator="<", value=13)
        for r in results:
            print(f"    - {r['patient_name']} | Hb: {r.get('numeric_value')} {r.get('unit', '')}")
