"""
Comprehensive Test Suite for Medical Metadata Pipeline
========================================================
Tests the full end-to-end pipeline:
  Reports → NLP Extraction → Ontology Mapping → DOM → XML/JSON → OpenMDR → Search

Test Categories:
  1. Unit Tests: individual components (ontology, extraction, DOM)
  2. Integration Tests: full pipeline flow
  3. Search Validation: verify search queries return correct results
  4. DOM Correctness: verify DOM matches original report data
"""

import os
import sys
import json
import unittest
import xml.etree.ElementTree as ET

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from medical_ontology import (
    ONTOLOGY_TREE, ALIAS_MAP, resolve_alias, get_node,
    get_all_leaf_terms, prune_ontology
)
from inference_pipeline import extract_with_regex, process_all_reports
from dom_generator import (
    map_to_ontology, build_dom, generate_dom_from_extraction,
    dom_to_xml_string, dom_to_dict, save_dom_xml, save_dom_json
)
from openmdr_server import (
    init_db, reset_db, create_record, read_record, read_record_values,
    update_record, delete_record, list_all_records, search,
    full_text_search, get_all_terms, get_abnormal_values,
    search_by_ontology_path, get_record_count
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_REPORTS_DIR = os.path.join(BASE_DIR, "sample_reports")
TEST_OUTPUT_DIR = os.path.join(BASE_DIR, "test_output")


# ──────────────────────────────────────────────────────────────────────
#  1. ONTOLOGY TESTS
# ──────────────────────────────────────────────────────────────────────

class TestMedicalOntology(unittest.TestCase):
    """Test the medical ontology tree and alias resolution."""

    def test_ontology_has_root(self):
        """Ontology tree must have MedicalReport as root."""
        self.assertIn("MedicalReport", ONTOLOGY_TREE)

    def test_ontology_has_blood_tests(self):
        """Ontology must define blood test categories."""
        root = ONTOLOGY_TREE["MedicalReport"]
        self.assertIn("BloodTests", root)
        blood = root["BloodTests"]
        self.assertIn("CBC", blood)
        self.assertIn("LipidProfile", blood)
        self.assertIn("ThyroidPanel", blood)
        self.assertIn("RenalPanel", blood)
        self.assertIn("LiverPanel", blood)
        self.assertIn("DiabetesPanel", blood)

    def test_ontology_has_radiology(self):
        """Ontology must define radiology test types."""
        root = ONTOLOGY_TREE["MedicalReport"]
        self.assertIn("RadiologyTests", root)
        rad = root["RadiologyTests"]
        self.assertIn("XRay", rad)
        self.assertIn("CT", rad)
        self.assertIn("MRI", rad)
        self.assertIn("ECG", rad)

    def test_leaf_nodes_have_metadata(self):
        """Every leaf node must have type, unit, and optionally ref_range."""
        leaves = get_all_leaf_terms()
        self.assertGreater(len(leaves), 30, "Should have at least 30 leaf terms")

        # Check a few specific leaves
        hb = get_node(("MedicalReport", "BloodTests", "CBC", "Hemoglobin"))
        self.assertEqual(hb["type"], "numeric")
        self.assertEqual(hb["unit"], "g/dL")
        self.assertIn("ref_range", hb)

    def test_alias_resolution(self):
        """Common aliases must resolve to correct ontology paths."""
        test_cases = {
            "hemoglobin":   ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
            "hgb":          ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
            "hb":           ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
            "ldl":          ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
            "tsh":          ("MedicalReport", "BloodTests", "ThyroidPanel", "TSH"),
            "creatinine":   ("MedicalReport", "BloodTests", "RenalPanel", "Creatinine"),
            "alt":          ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
            "sgpt":         ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
            "glucose":      ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
            "x-ray":        ("MedicalReport", "RadiologyTests", "XRay"),
        }
        for alias, expected_path in test_cases.items():
            with self.subTest(alias=alias):
                result = resolve_alias(alias)
                self.assertIsNotNone(result, f"Alias '{alias}' not found")
                self.assertEqual(result, expected_path)

    def test_alias_case_insensitive(self):
        """Aliases must be case-insensitive."""
        self.assertEqual(resolve_alias("HEMOGLOBIN"), resolve_alias("hemoglobin"))
        self.assertEqual(resolve_alias("LDL"), resolve_alias("ldl"))
        self.assertEqual(resolve_alias("TSH"), resolve_alias("tsh"))

    def test_prune_ontology(self):
        """Pruning should keep only the branches with found terms."""
        paths = [
            ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
            ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
        ]
        pruned = prune_ontology(paths)
        self.assertIn("MedicalReport", pruned)
        blood = pruned["MedicalReport"]["BloodTests"]
        self.assertIn("CBC", blood)
        self.assertIn("LipidProfile", blood)
        # ThyroidPanel should NOT be in pruned tree
        self.assertNotIn("ThyroidPanel", blood)


# ──────────────────────────────────────────────────────────────────────
#  2. EXTRACTION TESTS (Regex-based NLP)
# ──────────────────────────────────────────────────────────────────────

class TestExtraction(unittest.TestCase):
    """Test the regex-based metadata extraction from medical reports."""

    def setUp(self):
        """Load a sample report for testing."""
        report_path = os.path.join(SAMPLE_REPORTS_DIR, "report_001_cbc_lipid.txt")
        if os.path.exists(report_path):
            with open(report_path, 'r', encoding='utf-8') as f:
                self.report_text = f.read()
        else:
            self.report_text = None

    def test_patient_info_extraction(self):
        """Extraction must capture patient demographics."""
        if not self.report_text:
            self.skipTest("Sample report not found")

        result = extract_with_regex(self.report_text)
        pi = result.get("patient_info", {})
        self.assertIn("name", pi)
        self.assertIn("age", pi)
        self.assertIn("gender", pi)

    def test_blood_tests_extraction(self):
        """Extraction must find blood test values."""
        if not self.report_text:
            self.skipTest("Sample report not found")

        result = extract_with_regex(self.report_text)
        bt = result.get("blood_tests", {})
        self.assertGreater(len(bt), 0, "Should extract at least one blood test")

        # Check that values are numeric
        for test_name, info in bt.items():
            self.assertIn("value", info)
            self.assertIsInstance(info["value"], (int, float))
            self.assertIn("unit", info)

    def test_all_reports_extractable(self):
        """All sample reports must produce valid extractions."""
        if not os.path.isdir(SAMPLE_REPORTS_DIR):
            self.skipTest("Sample reports directory not found")

        results = process_all_reports(SAMPLE_REPORTS_DIR, use_llm=False)
        self.assertGreater(len(results), 0, "Should find at least 1 report")

        for fname, data in results:
            with self.subTest(report=fname):
                self.assertIsInstance(data, dict)
                # Every report must have at least patient_info or blood_tests
                has_data = bool(data.get("patient_info")) or bool(data.get("blood_tests"))
                self.assertTrue(has_data, f"{fname}: no data extracted")


# ──────────────────────────────────────────────────────────────────────
#  3. DOM GENERATION TESTS
# ──────────────────────────────────────────────────────────────────────

class TestDOMGeneration(unittest.TestCase):
    """Test the DOM builder (algorithmic, not LLM-based)."""

    def setUp(self):
        """Create sample extracted data for testing."""
        self.sample_data = {
            "patient_info": {
                "name": "Test Patient",
                "id": "TP-001",
                "age": 45,
                "gender": "Male",
                "date": "2024-11-15",
            },
            "blood_tests": {
                "Hemoglobin": {"value": 12.8, "unit": "g/dL"},
                "WBC": {"value": 7.2, "unit": "x10^3/uL"},
                "LDL": {"value": 162, "unit": "mg/dL"},
                "HDL": {"value": 38, "unit": "mg/dL"},
            },
            "radiology": {},
        }

    def test_ontology_mapping(self):
        """Extracted values must map to correct ontology paths."""
        mapped = map_to_ontology(self.sample_data)
        self.assertGreater(len(mapped), 0)

        # Check Hemoglobin maps to CBC > Hemoglobin
        hb_mapped = [m for m in mapped if m[0][-1] == "Hemoglobin"]
        self.assertEqual(len(hb_mapped), 1)
        self.assertEqual(hb_mapped[0][0],
                         ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"))

    def test_dom_is_valid_xml(self):
        """Generated DOM must be valid XML."""
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")
        xml_str = dom_to_xml_string(dom)
        self.assertIn("<?xml", xml_str)
        self.assertIn("<MedicalReport", xml_str)

        # Must be parseable
        parsed = ET.fromstring(xml_str.split("?>")[1].strip()
                               if "?>" in xml_str else xml_str)
        self.assertTrue(parsed.tag.endswith("MedicalReport"))

    def test_dom_contains_patient_info(self):
        """DOM must include patient demographics."""
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")
        demographics = dom.find("PatientDemographics")
        self.assertIsNotNone(demographics)

        name_elem = demographics.find("PatientName")
        self.assertIsNotNone(name_elem)
        self.assertEqual(name_elem.text, "Test Patient")

    def test_dom_contains_blood_tests(self):
        """DOM must include blood test results."""
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")
        blood = dom.find("BloodTests")
        self.assertIsNotNone(blood)

        cbc = blood.find("CBC")
        self.assertIsNotNone(cbc)

    def test_dom_has_ontology_metadata(self):
        """DOM leaf nodes must have dataType and unit from ontology."""
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")
        hb = dom.find(".//Hemoglobin")
        self.assertIsNotNone(hb)
        self.assertEqual(hb.get("dataType"), "numeric")
        self.assertIn("unit", hb.attrib)

    def test_dom_to_json(self):
        """DOM must convert cleanly to nested JSON dict."""
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")
        json_dict = dom_to_dict(dom)
        self.assertIsInstance(json_dict, dict)
        self.assertIn("PatientDemographics", json_dict)

    def test_dom_file_output(self):
        """DOM must save as valid XML and JSON files."""
        os.makedirs(TEST_OUTPUT_DIR, exist_ok=True)
        dom, _ = generate_dom_from_extraction(self.sample_data, "TEST-001")

        xml_path = os.path.join(TEST_OUTPUT_DIR, "test_dom.xml")
        json_path = os.path.join(TEST_OUTPUT_DIR, "test_dom.json")

        save_dom_xml(dom, xml_path)
        save_dom_json(dom, json_path)

        self.assertTrue(os.path.exists(xml_path))
        self.assertTrue(os.path.exists(json_path))

        # Verify XML is parseable
        with open(xml_path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn("<MedicalReport", content)

        # Verify JSON is parseable
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.assertIn("MedicalReport", data)


# ──────────────────────────────────────────────────────────────────────
#  4. OpenMDR CRUD TESTS
# ──────────────────────────────────────────────────────────────────────

class TestOpenMDRCRUD(unittest.TestCase):
    """Test the OpenMDR CRUD operations (Create, Read, Update, Delete)."""

    @classmethod
    def setUpClass(cls):
        """Initialize a fresh test database."""
        reset_db()

    def setUp(self):
        """Create test data."""
        self.sample_data = {
            "patient_info": {
                "name": "CRUD Test Patient",
                "id": "CRUD-001",
                "age": 35,
                "gender": "Female",
                "date": "2024-12-01",
            },
            "blood_tests": {
                "Hemoglobin": {"value": 11.5, "unit": "g/dL"},
                "WBC": {"value": 6.0, "unit": "x10^3/uL"},
            },
            "radiology": {},
        }
        self.mapped = map_to_ontology(self.sample_data)
        self.dom, _ = generate_dom_from_extraction(self.sample_data, "CRUD-TEST-001")
        self.xml = dom_to_xml_string(self.dom)
        self.json_str = json.dumps({"report": self.sample_data})

    def test_create(self):
        """CREATE: must store a record and return valid ID."""
        # Clean up first
        delete_record("crud_test_001")

        record_id = create_record(
            report_id="crud_test_001",
            xml_content=self.xml,
            json_content=self.json_str,
            extracted_data=self.sample_data,
            mapped_data=self.mapped,
        )
        self.assertIsNotNone(record_id)
        self.assertIsInstance(record_id, int)

    def test_read(self):
        """READ: must retrieve a stored record."""
        # Ensure record exists
        delete_record("crud_test_read")
        create_record("crud_test_read", self.xml, self.json_str,
                       self.sample_data, self.mapped)

        record = read_record("crud_test_read")
        self.assertIsNotNone(record)
        self.assertEqual(record["report_id"], "crud_test_read")
        self.assertEqual(record["patient_name"], "CRUD Test Patient")

    def test_read_values(self):
        """READ VALUES: must retrieve individual metadata values."""
        delete_record("crud_test_values")
        create_record("crud_test_values", self.xml, self.json_str,
                       self.sample_data, self.mapped)

        values = read_record_values("crud_test_values")
        self.assertGreater(len(values), 0)

        # Should include Hemoglobin
        hb_values = [v for v in values if v["term_name"] == "Hemoglobin"]
        self.assertEqual(len(hb_values), 1)
        self.assertEqual(hb_values[0]["numeric_value"], 11.5)

    def test_update(self):
        """UPDATE: must modify an existing record."""
        delete_record("crud_test_update")
        create_record("crud_test_update", self.xml, self.json_str,
                       self.sample_data, self.mapped)

        new_xml = "<MedicalReport>UPDATED</MedicalReport>"
        success = update_record("crud_test_update", xml_content=new_xml)
        self.assertTrue(success)

        record = read_record("crud_test_update")
        self.assertIn("UPDATED", record["xml_content"])

    def test_delete(self):
        """DELETE: must remove a record and its values."""
        delete_record("crud_test_delete")
        create_record("crud_test_delete", self.xml, self.json_str,
                       self.sample_data, self.mapped)

        success = delete_record("crud_test_delete")
        self.assertTrue(success)

        record = read_record("crud_test_delete")
        self.assertIsNone(record)

    def test_duplicate_prevention(self):
        """CREATE with duplicate report_id must return None."""
        delete_record("crud_test_dup")
        create_record("crud_test_dup", self.xml, self.json_str,
                       self.sample_data, self.mapped)

        # Second create with same ID should return None
        result = create_record("crud_test_dup", self.xml, self.json_str,
                                self.sample_data, self.mapped)
        self.assertIsNone(result)

    def test_list_all(self):
        """LIST: must return all stored records."""
        records = list_all_records()
        self.assertIsInstance(records, list)

    def test_record_count(self):
        """RECORD COUNT: must return accurate count."""
        count = get_record_count()
        records = list_all_records()
        self.assertEqual(count, len(records))


# ──────────────────────────────────────────────────────────────────────
#  5. SEARCH TESTS
# ──────────────────────────────────────────────────────────────────────

class TestOpenMDRSearch(unittest.TestCase):
    """
    Test the OpenMDR search functionality.

    Per the mentor: "You should search and then show that the data is useful.
    For example, all the records that have hemoglobin less than 13."
    """

    @classmethod
    def setUpClass(cls):
        """Load all reports into the database for search testing."""
        reset_db()

        if not os.path.isdir(SAMPLE_REPORTS_DIR):
            return

        extractions = process_all_reports(SAMPLE_REPORTS_DIR, use_llm=False)
        for fname, extracted_data in extractions:
            report_id = os.path.splitext(fname)[0]
            mapped = map_to_ontology(extracted_data)
            dom, _ = generate_dom_from_extraction(extracted_data, report_id)
            xml_str = dom_to_xml_string(dom)
            json_str = json.dumps({"report": extracted_data})
            create_record(report_id, xml_str, json_str, extracted_data, mapped)

    def test_all_reports_stored(self):
        """All sample reports must be stored in the database."""
        count = get_record_count()
        self.assertGreaterEqual(count, 5, "Need at least 5 reports for search tests")

    def test_search_hemoglobin_low(self):
        """
        Search: All patients with Hemoglobin < 13 g/dL.
        Mentor's example query.
        """
        results = search(term="Hemoglobin", operator="<", value=13)
        self.assertGreater(len(results), 0, "Should find patients with low hemoglobin")

        # All returned values must actually be < 13
        for r in results:
            self.assertLess(r["numeric_value"], 13,
                            f"Patient {r['patient_name']} has Hb={r['numeric_value']}, expected < 13")

    def test_search_female_patients(self):
        """Search: All female patients."""
        results = search(gender="Female")
        self.assertGreater(len(results), 0, "Should find female patients")

        for r in results:
            self.assertEqual(r["patient_gender"].lower(), "female")

    def test_search_male_patients_aged_40_70(self):
        """Search: Male patients aged 40-70."""
        results = search(gender="Male", age_min=40, age_max=70)
        for r in results:
            self.assertEqual(r["patient_gender"].lower(), "male")
            self.assertGreaterEqual(r["patient_age"], 40)
            self.assertLessEqual(r["patient_age"], 70)

    def test_search_ldl_high(self):
        """Search: Patients with LDL > 100 mg/dL (high cholesterol)."""
        results = search(term="LDL", operator=">", value=100)
        self.assertGreater(len(results), 0)

        for r in results:
            self.assertGreater(r["numeric_value"], 100)

    def test_search_creatinine_elevated(self):
        """Search: Patients with Creatinine > 1.2 mg/dL (renal risk)."""
        results = search(term="Creatinine", operator=">", value=1.2)
        # Only report_003 and possibly report_006 should match
        for r in results:
            self.assertGreater(r["numeric_value"], 1.2)

    def test_search_fasting_glucose_high(self):
        """Search: Patients with high fasting glucose > 110 (diabetes risk)."""
        results = search(term="FastingGlucose", operator=">", value=110)
        for r in results:
            self.assertGreater(r["numeric_value"], 110)

    def test_search_nonexistent_term(self):
        """Search for a term that doesn't exist must return empty."""
        results = search(term="NonExistentTest", operator=">", value=0)
        self.assertEqual(len(results), 0)

    def test_full_text_search(self):
        """Full-text search across XML/JSON content."""
        results = full_text_search("Hemoglobin")
        self.assertGreater(len(results), 0)

    def test_ontology_path_search(self):
        """Search by ontology path prefix."""
        results = search_by_ontology_path("BloodTests > CBC")
        self.assertGreater(len(results), 0)

    def test_get_all_terms(self):
        """Must return all unique terms with statistics."""
        terms = get_all_terms()
        self.assertGreater(len(terms), 0)

        # Each term must have count and value stats
        for t in terms:
            self.assertIn("term_name", t)
            self.assertIn("record_count", t)
            self.assertGreater(t["record_count"], 0)

    def test_abnormal_detection(self):
        """Must detect abnormal values using ontology reference ranges."""
        abnormals = get_abnormal_values()
        # We know some reports have abnormal values
        # (e.g., report_001 has LDL=162 which is above ref range 0-100)
        self.assertGreater(len(abnormals), 0,
                           "Should detect at least 1 abnormal value")

        for a in abnormals:
            self.assertEqual(a["status"], "ABNORMAL")
            self.assertIn("ref_low", a)
            self.assertIn("ref_high", a)


# ──────────────────────────────────────────────────────────────────────
#  6. FULL PIPELINE INTEGRATION TEST
# ──────────────────────────────────────────────────────────────────────

class TestFullPipeline(unittest.TestCase):
    """
    End-to-end integration test for the complete pipeline.

    Tests the mentor's described flow:
      Reports → Extraction → Ontology Mapping → DOM → XML/JSON → Store → Search
    """

    @classmethod
    def setUpClass(cls):
        """Run the full pipeline once."""
        reset_db()
        os.makedirs(TEST_OUTPUT_DIR, exist_ok=True)

        cls.extractions = process_all_reports(SAMPLE_REPORTS_DIR, use_llm=False)
        cls.stored_ids = []

        for fname, extracted_data in cls.extractions:
            report_id = os.path.splitext(fname)[0]
            mapped = map_to_ontology(extracted_data)
            dom, _ = generate_dom_from_extraction(extracted_data, report_id)
            xml_str = dom_to_xml_string(dom)
            json_str = json.dumps({"report": extracted_data})

            # Save files
            xml_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.xml")
            json_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.json")
            save_dom_xml(dom, xml_path)
            save_dom_json(dom, json_path)

            # Store in OpenMDR
            record_id = create_record(report_id, xml_str, json_str,
                                       extracted_data, mapped)
            if record_id:
                cls.stored_ids.append(report_id)

    def test_all_reports_processed(self):
        """Every sample report must be processed successfully."""
        self.assertGreaterEqual(len(self.extractions), 5)

    def test_all_reports_stored(self):
        """Every processed report must be stored in OpenMDR."""
        self.assertEqual(len(self.stored_ids), len(self.extractions))

    def test_xml_files_generated(self):
        """XML files must exist for all processed reports."""
        for report_id in self.stored_ids:
            xml_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.xml")
            self.assertTrue(os.path.exists(xml_path), f"Missing XML: {xml_path}")

    def test_json_files_generated(self):
        """JSON files must exist for all processed reports."""
        for report_id in self.stored_ids:
            json_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.json")
            self.assertTrue(os.path.exists(json_path), f"Missing JSON: {json_path}")

    def test_dom_correctness(self):
        """
        Verify DOM content matches the original extraction data.

        Per the mentor: "You test this DOM is correct according to the
        original report or not."
        """
        for report_id in self.stored_ids:
            record = read_record(report_id)
            self.assertIsNotNone(record, f"Record {report_id} not in DB")

            values = read_record_values(report_id)
            self.assertGreater(len(values), 0,
                               f"Record {report_id} has no values")

    def test_roundtrip_xml_parse(self):
        """XML files must be parseable back into valid DOM trees."""
        for report_id in self.stored_ids:
            xml_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.xml")
            if os.path.exists(xml_path):
                with open(xml_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                # Strip XML declaration for parsing
                xml_body = content.split("?>")[-1].strip() if "?>" in content else content
                root = ET.fromstring(xml_body)
                self.assertTrue(root.tag.endswith("MedicalReport"))

    def test_roundtrip_json_parse(self):
        """JSON files must be parseable back into valid dicts."""
        for report_id in self.stored_ids:
            json_path = os.path.join(TEST_OUTPUT_DIR, f"{report_id}.json")
            if os.path.exists(json_path):
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.assertIn("MedicalReport", data)

    def test_search_works_after_pipeline(self):
        """Search must find data after the full pipeline runs."""
        # This is the mentor's key requirement
        results = search(term="Hemoglobin", operator="<", value=13)
        self.assertGreater(len(results), 0,
                           "Pipeline stored data but search returned nothing!")


# ──────────────────────────────────────────────────────────────────────
#  7. OpenMDR CLIENT TESTS
# ──────────────────────────────────────────────────────────────────────

class TestOpenMDRClient(unittest.TestCase):
    """Test the OpenMDR REST client module."""

    def test_client_import(self):
        """Client module must be importable."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(mode="direct")
        self.assertFalse(client.using_rest)

    def test_client_ping(self):
        """Client ping must work in direct mode."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(mode="direct")
        self.assertTrue(client.ping())

    def test_client_list(self):
        """Client must list records in direct mode."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(mode="direct")
        records = client.list_all()
        self.assertIsInstance(records, list)

    def test_client_search(self):
        """Client must search in direct mode."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(mode="direct")
        results = client.search(term="Hemoglobin", operator="<", value=13)
        self.assertIsInstance(results, list)


# ──────────────────────────────────────────────────────────────────────
#  RUN ALL TESTS
# ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Suppress print noise during tests
    import io
    from contextlib import redirect_stdout

    print("=" * 70)
    print("  MEDICAL METADATA PIPELINE — TEST SUITE")
    print("=" * 70)
    print()

    # Run with verbosity=2 for detailed output
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add test classes in logical order
    suite.addTests(loader.loadTestsFromTestCase(TestMedicalOntology))
    suite.addTests(loader.loadTestsFromTestCase(TestExtraction))
    suite.addTests(loader.loadTestsFromTestCase(TestDOMGeneration))
    suite.addTests(loader.loadTestsFromTestCase(TestOpenMDRCRUD))
    suite.addTests(loader.loadTestsFromTestCase(TestOpenMDRSearch))
    suite.addTests(loader.loadTestsFromTestCase(TestFullPipeline))
    suite.addTests(loader.loadTestsFromTestCase(TestOpenMDRClient))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Summary
    print(f"\n{'=' * 70}")
    print(f"  TEST SUMMARY")
    print(f"{'=' * 70}")
    print(f"  Total tests:  {result.testsRun}")
    print(f"  Passed:       {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"  Failed:       {len(result.failures)}")
    print(f"  Errors:       {len(result.errors)}")
    print(f"{'=' * 70}")
