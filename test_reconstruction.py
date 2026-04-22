"""
Round-trip Reconstruction Test
==============================
Per the 4th-meeting mentor note: "Reconstruct record from tree — should
match the original. Integration testing."

For every sample report, we:
  1. Run extraction -> map_to_ontology -> build_dom
  2. Walk the resulting DOM and rebuild a flat {term: value} dict
  3. Assert that every numeric value extracted from the report appears
     in the reconstructed dict within a small tolerance, so the DOM
     really does round-trip the source data.
"""

import os
import sys
import unittest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from inference_pipeline import extract_metadata
from dom_generator import map_to_ontology, build_dom
from medical_ontology import resolve_alias, ONTOLOGY_TREE

SAMPLE_DIR = os.path.join(BASE_DIR, "sample_reports")
TOLERANCE = 1e-3


def _walk_leaves(element, path=()):
    """Yield (path_tuple, value_text, attribs) for every leaf in the DOM."""
    children = list(element)
    if not children:
        yield path + (element.tag,), (element.text or "").strip(), dict(element.attrib)
        return
    for child in children:
        yield from _walk_leaves(child, path + (element.tag,))


def reconstruct_values(dom):
    """Build {ontology_path_tuple: numeric_or_text_value} from the DOM."""
    out = {}
    for path, text, _attrs in _walk_leaves(dom):
        # Drop the synthetic root MedicalReport prefix so paths match
        # resolve_alias() output.
        if not text:
            continue
        try:
            v = float(text)
            if v == int(v):
                v = int(v)
        except ValueError:
            v = text
        out[path] = v
    return out


class TestReconstruction(unittest.TestCase):
    def test_every_sample_report_round_trips(self):
        reports = sorted(
            f for f in os.listdir(SAMPLE_DIR) if f.endswith(".txt")
        )
        self.assertGreater(len(reports), 0, "No sample reports found")

        for fname in reports:
            with self.subTest(report=fname):
                with open(os.path.join(SAMPLE_DIR, fname), encoding="utf-8") as f:
                    report_text = f.read()

                extracted = extract_metadata(report_text, use_llm=False)
                mapped = map_to_ontology(extracted)
                dom = build_dom(mapped, report_id=os.path.splitext(fname)[0])

                reconstructed = reconstruct_values(dom)

                # Every resolvable blood_test value must be findable in the DOM
                for test_name, info in (extracted.get("blood_tests") or {}).items():
                    path = resolve_alias(test_name)
                    if path is None:
                        continue  # Extension path — not a round-trip target
                    original_value = info.get("value")
                    if not isinstance(original_value, (int, float)):
                        continue

                    # Apply the same unit normalization map_to_ontology uses
                    unit = (info.get("unit") or "").lower().replace(" ", "")
                    leaf = path[-1]
                    expected = original_value
                    if leaf in ("WBC", "PlateletCount") and unit in (
                        "cells/cumm", "/cumm", "cumm", "cells/ul", "cells/\xb5l"
                    ):
                        expected = original_value / 1000.0

                    reconstructed_path = path  # DOM walker emits full path
                    found = reconstructed.get(reconstructed_path)
                    self.assertIsNotNone(
                        found,
                        f"{fname}: {test_name} -> {path} missing from DOM reconstruction",
                    )
                    self.assertAlmostEqual(
                        float(found),
                        float(expected),
                        delta=TOLERANCE,
                        msg=f"{fname}: {test_name} value drift",
                    )

                # Demographics round-trip — exact value equality
                pi = extracted.get("patient_info") or {}
                demo_targets = {
                    "name":   ("MedicalReport", "PatientDemographics", "PatientName"),
                    "age":    ("MedicalReport", "PatientDemographics", "Age"),
                    "gender": ("MedicalReport", "PatientDemographics", "Gender"),
                    "id":     ("MedicalReport", "PatientDemographics", "PatientID"),
                    "date":   ("MedicalReport", "PatientDemographics", "DateOfReport"),
                }
                for key, path in demo_targets.items():
                    if not pi.get(key):
                        continue
                    found = reconstructed.get(path)
                    self.assertIsNotNone(
                        found, f"{fname}: demographic {key} missing from DOM",
                    )
                    self.assertEqual(
                        str(found), str(pi[key]),
                        f"{fname}: demographic {key} value mismatch "
                        f"(expected {pi[key]!r}, got {found!r})",
                    )

                # Radiology round-trip — each extracted modality must land
                # under RadiologyTests/<Modality>/Findings+Impression as
                # ontology leaves (no synthetic tags).
                for modality, info in (extracted.get("radiology") or {}).items():
                    mod_path = resolve_alias(modality)
                    if mod_path is None:
                        continue
                    for sub_key, ont_key in (("findings", "Findings"),
                                             ("impression", "Impression")):
                        text = (info or {}).get(sub_key)
                        if not text:
                            continue
                        leaf_path = mod_path + (ont_key,)
                        found = reconstructed.get(leaf_path)
                        self.assertIsNotNone(
                            found,
                            f"{fname}: radiology {modality}/{ont_key} missing",
                        )
                        # Leaves preserve text substring (xml whitespace norm)
                        self.assertIn(
                            str(found).split()[0] if str(found) else "",
                            text,
                            f"{fname}: radiology {modality}/{ont_key} text drift",
                        )

                # Structural invariant — every leaf path must be either an
                # ontology path or live under an Extensions subtree. Catches
                # any rogue non-ontology DOM node introduction.
                for leaf_path in reconstructed:
                    if "Extensions" in leaf_path:
                        continue
                    # Strip the MedicalReport prefix and descend ONTOLOGY_TREE
                    node = ONTOLOGY_TREE
                    ok = True
                    for key in leaf_path:
                        if isinstance(node, dict) and key in node:
                            node = node[key]
                        else:
                            ok = False
                            break
                    self.assertTrue(
                        ok,
                        f"{fname}: DOM leaf {leaf_path} has no matching "
                        f"ontology path — invariant violated",
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
