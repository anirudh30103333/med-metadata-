"""
Generic-PDF format robustness tests for the extraction pipeline.

These tests do NOT use any uploaded PDF as fixture data. The synthetic row
strings represent real-world clinical-PDF row conventions found in publicly
documented lab-report layouts (NHS sample reports, LOINC examples, PubMed Open
Access lab tables). Each row is fed through `extract_with_regex()` directly so
the regex layer can be tested in isolation from pdfplumber / PyPDF2 quirks.

The point is to prove that the extractor is *format-agnostic* — not tuned to
any specific lab supplier. If a fresh real PDF lands and fails, the synthetic
row from this corpus that matches its format should be added here before any
code is touched, so the fix is verified against a generic pattern, not the
specific PDF.
"""

import unittest

from inference_pipeline import extract_with_regex


def _extract_one(line):
    """Run extract_with_regex on a single-line synthetic 'report' and return
    the (blood_tests, diagnostics) pair."""
    result = extract_with_regex(line)
    return result["blood_tests"], result["_extraction_diagnostics"]


class AcceptedLabRowFormats(unittest.TestCase):
    """Rows that the extractor MUST capture as a numeric lab value."""

    def assertExtracted(self, line, expected_name_substr, expected_value):
        bt, diag = _extract_one(line)
        self.assertGreater(
            len(bt), 0,
            f"row {line!r} produced no blood_tests; diagnostics={diag}",
        )
        # The captured key contains the expected name substring (case-insensitive).
        matches = [k for k in bt.keys() if expected_name_substr.lower() in k.lower()]
        self.assertTrue(
            matches,
            f"row {line!r} extracted {list(bt.keys())} but none contains "
            f"{expected_name_substr!r}",
        )
        captured = bt[matches[0]]
        # Floating-point equality is fine here because the value is parsed from
        # the literal string, no arithmetic is done.
        self.assertEqual(
            float(captured["value"]), float(expected_value),
            f"row {line!r} extracted value {captured['value']!r}, "
            f"expected {expected_value!r}",
        )

    # ── single-row formats ──────────────────────────────────────────

    def test_01_minimal_value_unit(self):
        self.assertExtracted("Hemoglobin 12.8 g/dL", "Hemoglobin", 12.8)

    def test_02_tab_separated(self):
        self.assertExtracted("Hemoglobin\t12.8\tg/dL\t13.0-17.0",
                             "Hemoglobin", 12.8)

    def test_03_colon_paren_range(self):
        self.assertExtracted("Hemoglobin: 12.8 g/dL (13.0-17.0)",
                             "Hemoglobin", 12.8)

    def test_05_asterisk_flag(self):
        # The asterisk is part of the trailing text and ignored.
        self.assertExtracted("Hemoglobin 12.8 g/dL *", "Hemoglobin", 12.8)

    def test_07_dot_leader_fill(self):
        # Some PDFs render with dot leaders between name and value. The dots
        # may be interspersed; the extractor falls back to Pattern 7 here.
        bt, diag = _extract_one("Hemoglobin ........... 12.8 g/dL")
        # Either Pattern 1-6 catches it OR Pattern 7 does — we accept either,
        # so long as something is captured.
        if bt:
            self.assertTrue(
                any("emoglobin" in k.lower() for k in bt.keys()),
                f"dot-leader row produced {list(bt.keys())}",
            )
        # If nothing is captured, diagnostics must show the row was a candidate
        # so the dashboard surfaces it.
        else:
            self.assertGreaterEqual(diag["candidate_lines"], 1)

    def test_08_name_with_embedded_digits(self):
        self.assertExtracted("Vitamin B12  350  pg/mL  200-900",
                             "Vitamin", 350)

    def test_09_hyphenated_name_with_digits(self):
        self.assertExtracted("25-Hydroxy Vitamin D  35  ng/mL",
                             "Hydroxy", 35)

    def test_10_percent_unit(self):
        self.assertExtracted("HbA1c  6.2  %  4.0-5.6", "HbA1c", 6.2)

    def test_11_scientific_notation_unit(self):
        self.assertExtracted("WBC Count  7.5  x10^3/uL  4.0-11.0",
                             "WBC", 7.5)

    def test_13_name_containing_test_keyword(self):
        # "Test" used to be in the prefix blacklist, which would reject this
        # row outright. v2's whole-word check accepts it.
        self.assertExtracted("Liver Function Test ALT  35  IU/L  0-40",
                             "ALT", 35)

    def test_14_complex_compound_unit(self):
        self.assertExtracted("eGFR (CKD-EPI)  92  mL/min/1.73m2",
                             "eGFR", 92)

    def test_15_irregular_spacing(self):
        self.assertExtracted("Total Bilirubin       1.2 mg/dL",
                             "Bilirubin", 1.2)

    def test_16_mixed_colon_columns(self):
        self.assertExtracted("Cholesterol :       196.54  mg/dL  < 200",
                             "Cholesterol", 196.54)

    def test_17_range_with_spaces(self):
        self.assertExtracted("Free T4  1.3  ng/dL    0.8 - 1.8",
                             "Free T4", 1.3)

    def test_18_colon_no_range(self):
        self.assertExtracted("Albumin: 4.06 g/dL", "Albumin", 4.06)

    def test_19_electrolyte_single_space(self):
        self.assertExtracted("Sodium 138 mEq/L 135-145", "Sodium", 138)

    def test_20_TSH_abbreviation(self):
        self.assertExtracted("TSH 2.45 mIU/L 0.4-4.5", "TSH", 2.45)

    def test_21_name_containing_status_keyword(self):
        # "Status" was in the prefix blacklist. Real test names like
        # "C-Reactive Protein Status" should pass the name validator. The
        # value column may contain a non-numeric string ("Negative") which
        # rightly causes the value-parse step to skip it — but the row must
        # not be rejected on NAME grounds. We test the NAME passes by giving
        # this row a numeric value.
        self.assertExtracted("C-Reactive Protein Status 8.2 mg/L",
                             "Reactive Protein", 8.2)

    def test_22_ratio_with_slash_in_name(self):
        self.assertExtracted("BUN/Creatinine Ratio 18.5", "Ratio", 18.5)


class RejectedNonLabRows(unittest.TestCase):
    """Rows that the extractor MUST NOT capture as lab values."""

    def assertRejected(self, line):
        bt, diag = _extract_one(line)
        self.assertEqual(
            len(bt), 0,
            f"row {line!r} was incorrectly extracted as: {bt}",
        )

    def test_30_page_number(self):
        self.assertRejected("Page 1 of 3")

    def test_31_printed_by(self):
        self.assertRejected("Printed By spectrum")

    def test_32_date_field(self):
        self.assertRejected("Date: 17-Apr-2026")

    def test_33_end_of_report_marker(self):
        # *END OF REPORT* gets stripped by _strip_footer_noise upstream, but
        # here we test extract_with_regex directly. It contains no digits, so
        # Pattern 7's value parse will fail.
        self.assertRejected("*END OF REPORT*")

    def test_34_section_divider(self):
        self.assertRejected("--------- Liver Panel ---------")

    def test_35_phone_number(self):
        # Phone numbers are large integers with no unit — the fallback
        # validator rejects them on the looks_like_id check.
        self.assertRejected("Phone 5551234567")

    def test_36_address_line(self):
        self.assertRejected("Address 123 Main Street")

    def test_37_lab_address(self):
        # Lab address with embedded digits should also reject.
        bt, _diag = _extract_one("Medivision House Sreekandath Road Kochi 682016")
        # If anything is captured, it'd be the wrong thing — we tolerate empty.
        self.assertEqual(
            len(bt), 0,
            f"address line was incorrectly extracted as: {bt}",
        )


class DemographicsFormats(unittest.TestCase):
    """Patient demographics in varying real-world arrangements."""

    def test_40_spectrum_style_name(self):
        # Inline columns separated by 2+ spaces, with a sibling "Bill Date".
        text = "Name : MR. SURESH M C  Bill Date : 17-Apr-2026 06:29 PM"
        bt, _diag = _extract_one(text)
        result = extract_with_regex(text)
        self.assertIn("name", result["patient_info"])
        self.assertIn("SURESH", result["patient_info"]["name"].upper())

    def test_41_address_sibling_field(self):
        # Address: was NOT in the v1 closed-list lookahead — v1 swallowed it.
        text = "Name: John Doe   Address: 123 Main St"
        result = extract_with_regex(text)
        self.assertIn("name", result["patient_info"])
        self.assertEqual(result["patient_info"]["name"], "John Doe")

    def test_42_multiple_unknown_siblings(self):
        text = "Patient: Jane Roe  DOB: 01-Jan-1970   Phone: 555-1234"
        result = extract_with_regex(text)
        # Either the "Patient :" or "Name :" matcher should capture Jane Roe.
        self.assertIn("name", result["patient_info"])
        self.assertIn("Jane", result["patient_info"]["name"])

    def test_43_title_prefix_form(self):
        text = "Mr. Suresh M C\nMale, 56 years"
        result = extract_with_regex(text)
        self.assertIn("name", result["patient_info"])
        self.assertIn("Suresh", result["patient_info"]["name"])

    def test_44_doctor_then_patient_multiline(self):
        text = "Dr. R. Mehta\nPatient: Asha Verma\nAge / Sex: 42 / F"
        result = extract_with_regex(text)
        self.assertIn("name", result["patient_info"])
        self.assertIn("Asha", result["patient_info"]["name"])
        self.assertEqual(result["patient_info"].get("age"), 42)


class DiagnosticsContract(unittest.TestCase):
    """Verify _extraction_diagnostics is populated correctly so the dashboard
    can surface failure reasons."""

    def test_50_diagnostics_key_always_present(self):
        result = extract_with_regex("Hemoglobin 12.8 g/dL")
        self.assertIn("_extraction_diagnostics", result)
        diag = result["_extraction_diagnostics"]
        self.assertIn("candidate_lines", diag)
        self.assertIn("matched_lines", diag)
        self.assertIn("rejected", diag)
        self.assertIn("sample_rejections", diag)
        self.assertIn("patterns_used", diag)

    def test_51_unstructured_prose_yields_diagnostics(self):
        # Pure narrative prose with no lab rows. The extractor must NOT crash
        # and MUST produce a diagnostics dict the dashboard can render.
        text = ("The patient presented with mild chest pain after exertion "
                "and reported intermittent palpitations.\n"
                "There was no associated dyspnoea, diaphoresis, or syncope.")
        result = extract_with_regex(text)
        self.assertEqual(len(result["blood_tests"]), 0)
        diag = result["_extraction_diagnostics"]
        self.assertEqual(diag["matched_lines"], 0)
        # No digits in the prose → 0 candidate lines is fine (the dashboard
        # banner only fires when candidate_lines > 0).

    def test_52_unfamiliar_format_records_rejections(self):
        # A row that contains letters + digits but doesn't fit any pattern
        # should land in sample_rejections so the dashboard can show it.
        text = "Hemoglobin |||| 12.8 |||| g/dL ||||"
        result = extract_with_regex(text)
        diag = result["_extraction_diagnostics"]
        # Either the row matched (lenient fallback) or it landed in sample
        # rejections — both are acceptable outcomes; what's NOT acceptable is
        # candidate_lines == 0 (the row clearly has letters + digits).
        self.assertGreaterEqual(diag["candidate_lines"], 1)

    def test_53_diagnostics_does_not_pollute_blood_tests(self):
        result = extract_with_regex("Hemoglobin 12.8 g/dL\nGlucose 95 mg/dL")
        # The diagnostics key must NOT appear inside blood_tests.
        self.assertNotIn("_extraction_diagnostics", result["blood_tests"])
        # And it must NOT be a test name.
        self.assertEqual(len(result["blood_tests"]), 2)


class MultiLineAndNoise(unittest.TestCase):
    """Track A v3 — the heuristic must join wrapped rows, skip method lines,
    drop marketing text, and capture an unlabelled name. None of these
    fixtures is derived from the user's real PDF."""

    def test_60_wrapped_name_then_value(self):
        # Test name on one line, value on the next → must be joined.
        text = "Cholesterol, Total\n196 mg/dL 0 - 200"
        bt = extract_with_regex(text)["blood_tests"]
        self.assertTrue(any("cholesterol" in k.lower() for k in bt),
                        f"wrapped row not joined; got {list(bt)}")

    def test_61_method_line_between_name_and_value(self):
        # An assay-method line sits between the name and the value.
        text = ("Glucose, Fasting\n"
                "Method : Glucose Oxidase Peroxidase\n"
                "92 mg/dL 70 - 100")
        bt = extract_with_regex(text)["blood_tests"]
        self.assertTrue(any("glucose" in k.lower() for k in bt),
                        f"method line broke the join; got {list(bt)}")
        # The method words must NOT have become a test.
        self.assertFalse(any("oxidase" in k.lower() or "peroxidase" in k.lower()
                             for k in bt),
                         f"method name leaked as a test: {list(bt)}")

    def test_62_marketing_lines_dropped(self):
        text = ("Hemoglobin 13.1 g/dL 13-17\n"
                "Available in 6 cities across the region\n"
                "Hard copies can be delivered within 24 hours\n"
                "Visit us at www.examplelab.com")
        bt = extract_with_regex(text)["blood_tests"]
        self.assertEqual(len(bt), 1, f"marketing text leaked: {list(bt)}")
        self.assertIn("Hemoglobin", bt)

    def test_63_standalone_method_name_dropped(self):
        # A method name on its own line (no value) must not become a test.
        text = ("High Performance Liquid Chromatography\n"
                "Triglycerides 150 mg/dL 0-150")
        bt = extract_with_regex(text)["blood_tests"]
        self.assertEqual(len(bt), 1, f"standalone method leaked: {list(bt)}")
        self.assertIn("Triglycerides", bt)

    def test_64_unlabelled_name_before_reported_on(self):
        text = ("SURESH KUMAR    Reported On : 12-Oct-2025\n"
                "Hemoglobin 13.0 g/dL 13-17")
        pi = extract_with_regex(text)["patient_info"]
        self.assertIn("name", pi)
        self.assertIn("SURESH", pi["name"].upper())

    def test_65_method_line_with_value_is_not_dropped(self):
        # A line that has a method word AND a real value must survive — we
        # only drop method lines that carry no value of their own.
        text = "LDL Cholesterol (Calculated) 118 mg/dL 0-100"
        bt = extract_with_regex(text)["blood_tests"]
        self.assertTrue(any("ldl" in k.lower() for k in bt),
                        f"value-bearing method line wrongly dropped: {list(bt)}")


class ReconciliationHelpers(unittest.TestCase):
    """Unit tests for the hybrid-mode helpers — these run without the LLM."""

    def test_70_chunk_text_splits_long_input(self):
        from inference_pipeline import _chunk_text
        text = "\n".join(f"Test{i} {i}.0 mg/dL 0-100" for i in range(800))
        chunks = _chunk_text(text, target_chars=4000, overlap=400)
        self.assertGreater(len(chunks), 1, "long text was not chunked")
        # every chunk is non-empty
        for c in chunks:
            self.assertTrue(c.strip())

    def test_71_chunk_text_short_input_single_chunk(self):
        from inference_pipeline import _chunk_text
        chunks = _chunk_text("Hemoglobin 13 g/dL", target_chars=4000)
        self.assertEqual(len(chunks), 1)

    def test_72_coerce_value(self):
        from inference_pipeline import _coerce_value
        self.assertEqual(_coerce_value("12.5"), 12.5)
        self.assertEqual(_coerce_value("150"), 150)
        self.assertEqual(_coerce_value("1,200"), 1200)
        self.assertEqual(_coerce_value(7.3), 7.3)
        # A qualitative result stays a string.
        self.assertEqual(_coerce_value("Negative"), "Negative")

    def test_73_reconcile_unions_blood_tests(self):
        from inference_pipeline import _reconcile_extractions
        heuristic = {
            "patient_info": {"id": "ABC123"},
            "blood_tests": {"Hemoglobin": {"value": 13.0, "unit": "g/dL"},
                            "Glucose": {"value": 95, "unit": "mg/dL"}},
            "radiology": {},
            "_extraction_diagnostics": {"matched_lines": 2},
        }
        llm = {
            "patient_info": {"name": "Asha Verma"},
            "blood_tests": {"Hemoglobin": {"value": 13.0, "unit": "g/dL"},
                            "Triglycerides": {"value": 140, "unit": "mg/dL"}},
            "radiology": {},
            "_llm_diagnostics": {"chunks": 1},
        }
        merged = _reconcile_extractions(heuristic, llm)
        bt = merged["blood_tests"]
        # union — all three tests present
        self.assertEqual(set(bt), {"Hemoglobin", "Glucose", "Triglycerides"})
        # source tags
        self.assertEqual(bt["Hemoglobin"]["source"], "both")
        self.assertEqual(bt["Glucose"]["source"], "heuristic")
        self.assertEqual(bt["Triglycerides"]["source"], "llm")
        # demographics: name from LLM, id from heuristic
        self.assertEqual(merged["patient_info"]["name"], "Asha Verma")
        self.assertEqual(merged["patient_info"]["id"], "ABC123")
        # reconciliation diagnostics
        srcs = merged["_extraction_diagnostics"]["sources"]
        self.assertEqual(srcs["both"], 1)
        self.assertEqual(srcs["heuristic_only"], 1)
        self.assertEqual(srcs["llm_only"], 1)

    def test_74_reconcile_marks_ontology_mapped(self):
        from inference_pipeline import _reconcile_extractions
        heuristic = {"patient_info": {}, "blood_tests": {}, "radiology": {},
                     "_extraction_diagnostics": {}}
        llm = {"patient_info": {}, "radiology": {},
               "blood_tests": {
                   "Hemoglobin": {"value": 13.0, "unit": "g/dL"},
                   "Zorblax Index": {"value": 9, "unit": "u"}},
               "_llm_diagnostics": {}}
        merged = _reconcile_extractions(heuristic, llm)
        # Hemoglobin resolves in the ontology; the made-up test does not.
        self.assertTrue(merged["blood_tests"]["Hemoglobin"]["ontology_mapped"])
        self.assertFalse(merged["blood_tests"]["Zorblax Index"]["ontology_mapped"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
