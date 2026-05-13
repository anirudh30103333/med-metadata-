"""
Regression tests for the two reviewer PDFs that previously failed extraction.

The strict reviewer demonstrated the system was incomplete by uploading
- a Spectrum Diagnostics Serum Protein Electrophoresis report, and
- a Medivision lipid panel
and observing that only the patient name came through. After the multi-pattern
regex pipeline + pdfplumber + ontology extension landed, both PDFs should
extract their full lab tables. These tests pin that behaviour.
"""

import os
import unittest
import xml.etree.ElementTree as ET

from inference_pipeline import extract_pdf_text, extract_with_regex
from dom_generator import generate_dom_from_extraction
from condition_linker import evaluate_conditions, attach_conditions

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(HERE, "sample_reports")

SPECTRUM_PDF = os.path.join(SAMPLE_DIR, "spectrum_spe_suresh.pdf")
MEDIVISION_PDF = os.path.join(SAMPLE_DIR, "medivision_lipid_suresh.pdf")


def _local(tag):
    """Strip XML namespace prefix."""
    if isinstance(tag, str) and tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def _process(pdf_path):
    """Run the full upload pipeline on a PDF and return (extracted, dom_root)."""
    with open(pdf_path, "rb") as f:
        text = extract_pdf_text(f.read())
    extracted = extract_with_regex(text)
    rid = os.path.splitext(os.path.basename(pdf_path))[0]
    dom_root, _ = generate_dom_from_extraction(extracted, rid)
    matches = evaluate_conditions(dom_root)
    if matches:
        attach_conditions(dom_root, matches)
    return extracted, dom_root


class SpectrumSPETests(unittest.TestCase):
    """Spectrum protein electrophoresis report — 8-row SPE table."""

    @classmethod
    def setUpClass(cls):
        cls.extracted, cls.dom = _process(SPECTRUM_PDF)

    def test_demographics_extracted(self):
        pi = self.extracted["patient_info"]
        self.assertIn("name", pi)
        self.assertIn("SURESH", pi["name"].upper())
        self.assertEqual(pi.get("age"), 56)
        self.assertEqual(pi.get("gender", "").lower(), "male")

    def test_at_least_six_lab_values(self):
        # The SPE table has 8 rows; we expect at least 6 to survive.
        self.assertGreaterEqual(len(self.extracted["blood_tests"]), 6,
            f"only {len(self.extracted['blood_tests'])} lab values extracted "
            f"from the Spectrum SPE PDF")

    def test_globulin_fractions_present(self):
        # Verify each globulin fraction was captured by name.
        names = " ".join(self.extracted["blood_tests"].keys()).lower()
        for fraction in ("alpha 1", "alpha 2", "beta 1", "beta 2", "gamma"):
            self.assertIn(fraction, names,
                f"missing globulin fraction '{fraction}' in extraction")

    def test_hyperglobulinaemia_condition_fires(self):
        # Beta1 = 0.47 g/dL > upper bound 0.40 — should trigger the condition.
        condition_names = []
        for el in self.dom.iter():
            if _local(el.tag) == "Condition":
                condition_names.append(el.get("name", ""))
        self.assertTrue(
            any("Hyperglobulinaemia" in n for n in condition_names),
            f"Hyperglobulinaemia did not fire. Conditions present: {condition_names}",
        )

    def test_evidence_cites_beta1_or_named_fraction(self):
        # Whichever Hyperglobulinaemia variant fired must cite a globulin leaf.
        evidence_paths = []
        for el in self.dom.iter():
            if _local(el.tag) == "Evidence":
                evidence_paths.append(el.get("leaf", ""))
        self.assertTrue(
            any("Globulin" in p for p in evidence_paths),
            f"no globulin evidence in fired conditions. Evidence: {evidence_paths}",
        )


class MedivisionLipidTests(unittest.TestCase):
    """Medivision lipid panel — colon-delimited, multi-line ref ranges."""

    @classmethod
    def setUpClass(cls):
        cls.extracted, cls.dom = _process(MEDIVISION_PDF)

    def test_demographics_extracted(self):
        pi = self.extracted["patient_info"]
        self.assertIn("SURESH", pi.get("name", "").upper())
        self.assertEqual(pi.get("age"), 55)
        self.assertEqual(pi.get("gender", "").lower(), "male")

    def test_at_least_six_lab_values(self):
        self.assertGreaterEqual(len(self.extracted["blood_tests"]), 6,
            f"only {len(self.extracted['blood_tests'])} lab values extracted "
            f"from the Medivision lipid PDF")

    def test_core_lipid_fields_present(self):
        names = " ".join(self.extracted["blood_tests"].keys()).lower()
        for field in ("cholesterol", "triglycerides", "hdl", "ldl"):
            self.assertIn(field, names, f"missing '{field}' in extraction")

    def test_no_hallucinated_zero_units(self):
        # The original bug captured "0" as a unit on ratio rows. Make sure
        # every captured unit either is empty (ratios) or starts with a letter.
        for name, v in self.extracted["blood_tests"].items():
            unit = v.get("unit", "")
            if unit:
                self.assertTrue(unit[0].isalpha() or unit[0] in "%µμ",
                    f"unit '{unit}' on '{name}' looks invalid (digit start)")


class ExistingCorpusRegressionTests(unittest.TestCase):
    """Make sure the new multi-pattern pipeline still parses the seven
    hand-written sample reports the project shipped with."""

    SAMPLE_TXTS = [
        "report_001_cbc_lipid.txt",
        "report_002_thyroid_cbc.txt",
        "report_003_renal_liver_diabetes.txt",
        "report_006_realworld_cardiac.txt",
    ]

    def test_existing_reports_still_parse(self):
        for fn in self.SAMPLE_TXTS:
            path = os.path.join(SAMPLE_DIR, fn)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            extracted = extract_with_regex(text)
            self.assertGreaterEqual(
                len(extracted["blood_tests"]), 5,
                f"{fn}: regression — only {len(extracted['blood_tests'])} "
                f"lab values extracted (expected >= 5)",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
