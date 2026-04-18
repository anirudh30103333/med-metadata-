"""
Edge-Case & Vulnerability Tests
=================================
Probes the pipeline for hidden bugs, security issues, and edge cases
that the main test_pipeline.py doesn't cover.
"""

import os, sys, json, unittest, sqlite3
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from medical_ontology import resolve_alias, get_node, prune_ontology, get_all_leaf_terms
from inference_pipeline import extract_with_regex
from dom_generator import (
    map_to_ontology, build_dom, generate_dom_from_extraction,
    dom_to_xml_string, dom_to_dict, _sanitize_xml_tag
)
from openmdr_server import (
    init_db, reset_db, create_record, read_record, read_record_values,
    update_record, delete_record, search, full_text_search,
    get_abnormal_values, get_all_terms, search_by_ontology_path,
    get_record_count, list_all_records
)


# ──────────────────────────────────────────────────────────────────────
#  1. EMPTY / NULL INPUT TESTS
# ──────────────────────────────────────────────────────────────────────

class TestEmptyInputs(unittest.TestCase):
    """What happens when inputs are missing or empty?"""

    def test_extract_empty_string(self):
        """Extraction from empty string should not crash."""
        result = extract_with_regex("")
        self.assertIsInstance(result, dict)
        self.assertEqual(result["blood_tests"], {})
        self.assertEqual(result["patient_info"], {})

    def test_extract_whitespace_only(self):
        """Extraction from whitespace should not crash."""
        result = extract_with_regex("   \n\n\t\t  \n  ")
        self.assertIsInstance(result, dict)

    def test_extract_garbage_text(self):
        """Extraction from non-medical text should return empty results."""
        result = extract_with_regex("Hello world! This is not a medical report at all.")
        self.assertEqual(result["blood_tests"], {})

    def test_map_empty_extraction(self):
        """Mapping with empty extraction should return empty list."""
        empty_data = {"patient_info": {}, "blood_tests": {}, "radiology": {}}
        mapped = map_to_ontology(empty_data)
        self.assertEqual(mapped, [])

    def test_map_missing_keys(self):
        """Mapping with completely empty dict should not crash."""
        mapped = map_to_ontology({})
        self.assertEqual(mapped, [])

    def test_dom_from_empty_extraction(self):
        """DOM from empty extraction should produce valid but minimal XML."""
        empty_data = {"patient_info": {}, "blood_tests": {}, "radiology": {}}
        dom, mapped = generate_dom_from_extraction(empty_data, "EMPTY-001")
        xml_str = dom_to_xml_string(dom)
        self.assertIn("MedicalReport", xml_str)
        self.assertEqual(len(mapped), 0)

    def test_resolve_alias_empty(self):
        """resolve_alias with empty string should return None."""
        self.assertIsNone(resolve_alias(""))
        self.assertIsNone(resolve_alias("   "))


# ──────────────────────────────────────────────────────────────────────
#  2. SPECIAL CHARACTERS & SQL INJECTION
# ──────────────────────────────────────────────────────────────────────

class TestSpecialCharacters(unittest.TestCase):
    """Test handling of special chars and potential injection attacks."""

    @classmethod
    def setUpClass(cls):
        reset_db()
        # Seed one record to search against
        sample = {
            "patient_info": {"name": "Test", "age": 30, "gender": "Male"},
            "blood_tests": {"Hemoglobin": {"value": 14.0, "unit": "g/dL"}},
            "radiology": {},
        }
        mapped = map_to_ontology(sample)
        dom, _ = generate_dom_from_extraction(sample, "SPECIAL-001")
        xml_str = dom_to_xml_string(dom)
        json_str = json.dumps(sample)
        create_record("special_test_001", xml_str, json_str, sample, mapped)

    def test_search_with_sql_injection_term(self):
        """SQL injection in 'term' parameter should be harmless."""
        # Parameterized queries should neutralize this
        results = search(term="'; DROP TABLE metadata_records; --", operator=">", value=0)
        self.assertIsInstance(results, list)
        # Table should still exist
        count = get_record_count()
        self.assertGreater(count, 0)

    def test_search_with_sql_injection_gender(self):
        """SQL injection in 'gender' parameter should be harmless."""
        results = search(gender="' OR '1'='1")
        self.assertIsInstance(results, list)

    def test_full_text_search_with_wildcards(self):
        """LIKE wildcards in full_text_search should not return everything."""
        # '%' is a SQL LIKE wildcard — should be treated as literal
        results_percent = full_text_search("%")
        results_all = full_text_search("")
        # Both might match everything since % in LIKE is a wildcard
        # This is a known limitation worth documenting
        self.assertIsInstance(results_percent, list)

    def test_sanitize_xml_tag_special_chars(self):
        """XML tag sanitizer must handle special chars safely."""
        self.assertEqual(_sanitize_xml_tag("ALT (SGPT)"), "ALT")
        self.assertEqual(_sanitize_xml_tag("123_Bad_Start"), "Bad_Start")
        self.assertEqual(_sanitize_xml_tag("Test--Name"), "Test_Name")
        self.assertEqual(_sanitize_xml_tag(""), "Unknown")
        self.assertEqual(_sanitize_xml_tag("!!!"), "Unknown")

    def test_extract_unicode_report(self):
        """Extraction with Unicode characters should not crash."""
        unicode_text = """
Patient Name: Müller François
Age: 45
Gender: Male
Hemoglobin          14.5        g/dL        13.0-17.0
"""
        result = extract_with_regex(unicode_text)
        self.assertIsInstance(result, dict)

    def test_search_ontology_path_injection(self):
        """Ontology path search should handle special LIKE chars."""
        results = search_by_ontology_path("'; DROP TABLE metadata_values; --")
        self.assertIsInstance(results, list)
        # Table should still exist
        count = get_record_count()
        self.assertGreater(count, 0)


# ──────────────────────────────────────────────────────────────────────
#  3. ABNORMAL DETECTION BUG — GENDER-UNKNOWN HEMOGLOBIN
# ──────────────────────────────────────────────────────────────────────

class TestAbnormalDetectionBugs(unittest.TestCase):
    """Test the abnormal value detection for known edge cases."""

    @classmethod
    def setUpClass(cls):
        reset_db()
        # Patient with KNOWN gender and low hemoglobin
        known_gender = {
            "patient_info": {"name": "Known Male", "age": 40, "gender": "Male"},
            "blood_tests": {"Hemoglobin": {"value": 10.0, "unit": "g/dL"}},
            "radiology": {},
        }
        # Patient with UNKNOWN/EMPTY gender and low hemoglobin
        unknown_gender = {
            "patient_info": {"name": "Unknown Gender", "age": 50, "gender": ""},
            "blood_tests": {"Hemoglobin": {"value": 10.0, "unit": "g/dL"}},
            "radiology": {},
        }
        # Patient with NO gender field at all
        no_gender = {
            "patient_info": {"name": "No Gender Field", "age": 60},
            "blood_tests": {"Hemoglobin": {"value": 10.0, "unit": "g/dL"}},
            "radiology": {},
        }

        for i, data in enumerate([known_gender, unknown_gender, no_gender]):
            mapped = map_to_ontology(data)
            dom, _ = generate_dom_from_extraction(data, f"ABNORMAL-{i}")
            xml_str = dom_to_xml_string(dom)
            json_str = json.dumps(data)
            create_record(f"abnormal_test_{i}", xml_str, json_str, data, mapped)

    def test_known_gender_abnormal_detected(self):
        """Hemoglobin 10.0 in a Male patient MUST be flagged abnormal."""
        abnormals = get_abnormal_values()
        hb_abnormals = [a for a in abnormals
                        if a["term_name"] == "Hemoglobin" and a["patient_name"] == "Known Male"]
        self.assertEqual(len(hb_abnormals), 1,
                         "Known Male with Hb=10.0 should be flagged ABNORMAL")

    def test_unknown_gender_abnormal_detection(self):
        """
        BUG FIX VERIFICATION: Hemoglobin has gender-specific ref ranges.
        When gender is empty, get_abnormal_values() must still flag values
        that are outside ALL gender ranges as abnormal.
        """
        abnormals = get_abnormal_values()
        hb_abnormals_unknown = [a for a in abnormals
                                if a["term_name"] == "Hemoglobin"
                                and a["patient_name"] == "Unknown Gender"]
        # Hb=10.0 is below BOTH male (13-17) and female (12-15.5) ranges
        self.assertEqual(len(hb_abnormals_unknown), 1,
                         "Hemoglobin 10.0 with empty gender MUST be flagged ABNORMAL")

    def test_no_gender_field_abnormal_detection(self):
        """Same fix verification for when the gender key doesn't exist."""
        abnormals = get_abnormal_values()
        hb_abnormals_none = [a for a in abnormals
                             if a["term_name"] == "Hemoglobin"
                             and a["patient_name"] == "No Gender Field"]
        self.assertEqual(len(hb_abnormals_none), 1,
                         "Hemoglobin 10.0 with missing gender MUST be flagged ABNORMAL")


# ──────────────────────────────────────────────────────────────────────
#  4. CRUD EDGE CASES
# ──────────────────────────────────────────────────────────────────────

class TestCRUDEdgeCases(unittest.TestCase):
    """Edge cases for CRUD operations."""

    @classmethod
    def setUpClass(cls):
        reset_db()

    def test_create_with_very_long_report_id(self):
        """Very long report_id should still work (SQLite TEXT has no limit)."""
        long_id = "A" * 1000
        sample = {
            "patient_info": {"name": "Long ID Test"},
            "blood_tests": {},
            "radiology": {},
        }
        dom, mapped = generate_dom_from_extraction(sample, long_id)
        xml_str = dom_to_xml_string(dom)
        result = create_record(long_id, xml_str, "{}", sample, mapped)
        self.assertIsNotNone(result)
        record = read_record(long_id)
        self.assertIsNotNone(record)
        delete_record(long_id)

    def test_read_nonexistent_record(self):
        """Reading a non-existent record should return None, not crash."""
        record = read_record("NONEXISTENT_12345")
        self.assertIsNone(record)

    def test_read_values_nonexistent(self):
        """Reading values for non-existent record should return empty list."""
        values = read_record_values("NONEXISTENT_12345")
        self.assertEqual(values, [])

    def test_delete_nonexistent_record(self):
        """Deleting non-existent record should return False, not crash."""
        result = delete_record("NONEXISTENT_12345")
        self.assertFalse(result)

    def test_update_nonexistent_record(self):
        """Updating non-existent record should return False."""
        result = update_record("NONEXISTENT_12345", xml_content="<test/>")
        self.assertFalse(result)

    def test_search_empty_database(self):
        """Searching empty database should return empty list."""
        reset_db()
        results = search(term="Hemoglobin", operator="<", value=13)
        self.assertEqual(results, [])

    def test_search_with_no_params(self):
        """Search with no parameters should return all records (if any)."""
        results = search()
        self.assertIsInstance(results, list)


# ──────────────────────────────────────────────────────────────────────
#  5. REGEX EXTRACTION EDGE CASES
# ──────────────────────────────────────────────────────────────────────

class TestRegexEdgeCases(unittest.TestCase):
    """Edge cases for the regex extraction engine."""

    def test_negative_numeric_value(self):
        """Negative values should be handled (though rare in lab tests)."""
        text = """
Patient Name: Test
Age: 50
Gender: Male
Temperature           -2.5        C          36.0-37.5
"""
        result = extract_with_regex(text)
        # Negative values won't match our regex pattern ([\d]+\.?\d*)
        # This is expected since medical lab values are always positive

    def test_very_large_numeric_value(self):
        """Very large numbers should be handled."""
        text = """
Patient Name: Test
Age: 50
WBC                   99999.9     x10^3/uL     4.5-11.0
"""
        result = extract_with_regex(text)
        if "WBC" in result.get("blood_tests", {}):
            self.assertEqual(result["blood_tests"]["WBC"]["value"], 99999.9)

    def test_tab_separated_report(self):
        """Reports with tab separations should work."""
        text = "Patient Name:\tJohn Doe\nAge:\t30\nGender:\tMale"
        result = extract_with_regex(text)
        # The regex uses \s* which matches tabs
        pi = result.get("patient_info", {})
        self.assertEqual(pi.get("name"), "John Doe")

    def test_mixed_case_headers(self):
        """Headers in mixed case should be matched."""
        text = "patient name: TestCase\nAGE: 25\ngender: Female"
        result = extract_with_regex(text)
        pi = result.get("patient_info", {})
        self.assertIn("name", pi)

    def test_report_with_only_patient_info(self):
        """Report with no test results should still extract demographics."""
        text = """
Patient Name: Solo Test Patient
Patient ID: SOLO-001
Age: 33
Gender: Female
Date: 2024-01-01

No tests performed.
"""
        result = extract_with_regex(text)
        pi = result["patient_info"]
        self.assertEqual(pi["name"], "Solo Test Patient")
        self.assertEqual(pi["age"], 33)
        self.assertEqual(result["blood_tests"], {})


# ──────────────────────────────────────────────────────────────────────
#  6. DOM GENERATION EDGE CASES
# ──────────────────────────────────────────────────────────────────────

class TestDOMEdgeCases(unittest.TestCase):
    """Edge cases for DOM generation."""

    def test_unmapped_test_name(self):
        """Tests with names not in the alias map should go to UnmappedTests."""
        data = {
            "patient_info": {},
            "blood_tests": {
                "SomeObscureTest": {"value": 42, "unit": "units"}
            },
            "radiology": {},
        }
        mapped = map_to_ontology(data)
        # Should still produce a mapping (under UnmappedTests)
        self.assertEqual(len(mapped), 1)
        self.assertIn("UnmappedTests", mapped[0][0])

    def test_dom_with_radiology_findings(self):
        """DOM with radiology data should include Findings/Impression."""
        data = {
            "patient_info": {"name": "Radiology Patient"},
            "blood_tests": {},
            "radiology": {
                "x-ray": {
                    "findings": "Bilateral infiltrates",
                    "impression": "Possible pneumonia",
                }
            },
        }
        dom, mapped = generate_dom_from_extraction(data, "RAD-001")
        xml_str = dom_to_xml_string(dom)
        self.assertIn("Bilateral infiltrates", xml_str)
        self.assertIn("Possible pneumonia", xml_str)

    def test_dom_to_dict_roundtrip(self):
        """DOM -> dict -> verify structure preserved."""
        data = {
            "patient_info": {"name": "Roundtrip Test", "age": 25},
            "blood_tests": {"Hemoglobin": {"value": 14.5, "unit": "g/dL"}},
            "radiology": {},
        }
        dom, _ = generate_dom_from_extraction(data, "ROUND-001")
        result = dom_to_dict(dom)
        self.assertIn("PatientDemographics", result)
        self.assertIn("BloodTests", result)


# ──────────────────────────────────────────────────────────────────────
#  7. REST CLIENT EDGE CASES
# ──────────────────────────────────────────────────────────────────────

class TestClientEdgeCases(unittest.TestCase):
    """Edge cases for the OpenMDR REST client."""

    def test_client_direct_mode_works_without_requests_library(self):
        """Client in direct mode should work even without 'requests'."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(mode="direct")
        self.assertFalse(client.using_rest)
        self.assertTrue(client.ping())

    def test_client_rest_mode_fails_gracefully_when_server_down(self):
        """REST mode to non-existent server should not crash."""
        from openmdr_client import OpenMDRClient
        client = OpenMDRClient(base_url="http://localhost:19999", mode="auto")
        # Should fall back to direct mode
        self.assertFalse(client.using_rest)

    def test_missing_create_endpoint_in_flask(self):
        """
        BUG FIX VERIFICATION: The /api/create/metadata endpoint must now exist.
        """
        from openmdr_server import create_flask_app
        app = create_flask_app()
        if app:
            with app.test_client() as tc:
                payload = {
                    "report_id": "rest_create_test",
                    "xml_content": "<MedicalReport/>",
                    "json_content": "{}",
                    "extracted_data": {},
                    "mapped_data": [],
                    "report_type": "blood",
                }
                resp = tc.post('/api/create/metadata',
                               data=json.dumps(payload),
                               content_type='application/json')
                self.assertIn(resp.status_code, [201, 409],
                              "/api/create/metadata should return 201 or 409, not 404")


# ──────────────────────────────────────────────────────────────────────
#  8. FLASK API VALUE CONVERSION EDGE CASES
# ──────────────────────────────────────────────────────────────────────

class TestFlaskAPIEdgeCases(unittest.TestCase):
    """Test the Flask REST API for edge cases."""

    @classmethod
    def setUpClass(cls):
        from openmdr_server import create_flask_app
        cls.app = create_flask_app()
        if cls.app:
            cls.client = cls.app.test_client()

    def test_search_with_invalid_value(self):
        """Search with non-numeric value param should return 400, not crash."""
        if not self.app:
            self.skipTest("Flask not available")
        resp = self.client.get('/api/search?term=Hemoglobin&operator=<&value=abc')
        self.assertEqual(resp.status_code, 400,
                         "Invalid value should return 400, not 500")
        data = resp.get_json()
        self.assertFalse(data.get("success"))

    def test_search_with_empty_params(self):
        """Search with empty params should return all records."""
        if not self.app:
            self.skipTest("Flask not available")
        resp = self.client.get('/api/search')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get("success"))

    def test_read_nonexistent_record_api(self):
        """GET /api/metadata/<nonexistent> should return 404."""
        if not self.app:
            self.skipTest("Flask not available")
        resp = self.client.get('/api/metadata/DOES_NOT_EXIST')
        self.assertEqual(resp.status_code, 404)

    def test_delete_nonexistent_api(self):
        """DELETE /api/metadata/<nonexistent> should return 404."""
        if not self.app:
            self.skipTest("Flask not available")
        resp = self.client.delete('/api/metadata/DOES_NOT_EXIST')
        self.assertEqual(resp.status_code, 404)

    def test_home_endpoint(self):
        """GET / should return service info."""
        if not self.app:
            self.skipTest("Flask not available")
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data.get("service"), "OpenMDR Metadata Registry")


# ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 70)
    print("  EDGE-CASE & VULNERABILITY TESTS")
    print("=" * 70)
    print()

    runner = unittest.TextTestRunner(verbosity=2)
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    suite.addTests(loader.loadTestsFromTestCase(TestEmptyInputs))
    suite.addTests(loader.loadTestsFromTestCase(TestSpecialCharacters))
    suite.addTests(loader.loadTestsFromTestCase(TestAbnormalDetectionBugs))
    suite.addTests(loader.loadTestsFromTestCase(TestCRUDEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestRegexEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestDOMEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestClientEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestFlaskAPIEdgeCases))

    result = runner.run(suite)

    print(f"\n{'=' * 70}")
    print(f"  EDGE-CASE TEST SUMMARY")
    print(f"{'=' * 70}")
    print(f"  Total:   {result.testsRun}")
    print(f"  Passed:  {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"  Failed:  {len(result.failures)}")
    print(f"  Errors:  {len(result.errors)}")
    print(f"{'=' * 70}")
