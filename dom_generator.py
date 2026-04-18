"""
DOM Generator — Document Object Model for Medical Metadata
============================================================
Takes extracted key-value pairs from the inference pipeline and maps
them to the medical ontology tree, producing a pruned DOM.

This is ALGORITHMIC logic (not LLM-based), as per the mentor's guidance:
  "If you generate DOM from LLM, it may create all kinds of nonsense.
   Just implement an algorithm to create the tree."

Output formats: XML and JSON.
"""

import os
import re as _re
import json
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime

# Import our ontology
from medical_ontology import (
    ONTOLOGY_TREE, ALIAS_MAP, resolve_alias, prune_ontology, get_node
)


def _sanitize_xml_tag(name):
    """Sanitize a string to be a valid XML element tag name."""
    # Remove anything in parentheses: "ALT (SGPT)" -> "ALT"
    name = _re.sub(r'\s*\(.*?\)', '', name)
    # Replace non-alphanumeric chars with underscore
    name = _re.sub(r'[^a-zA-Z0-9_]', '_', name.strip())
    # Remove leading underscores/digits (XML tags can't start with these)
    name = _re.sub(r'^[^a-zA-Z]+', '', name)
    # Collapse multiple underscores
    name = _re.sub(r'_+', '_', name).strip('_')
    return name or "Unknown"


# ──────────────────────────────────────────────────────────────────────
#  STEP 1: MAP extracted values → ontology paths
# ──────────────────────────────────────────────────────────────────────

def map_to_ontology(extracted_data):
    """
    Map extracted key-value pairs to canonical ontology paths.

    Args:
        extracted_data: dict from inference_pipeline.extract_metadata()
            {
                "patient_info": {"name": ..., "age": ..., ...},
                "blood_tests": {"Hemoglobin": {"value": 12.8, "unit": "g/dL"}, ...},
                "radiology":   {"x-ray": {"findings": ..., "impression": ...}}
            }

    Returns:
        List of (ontology_path_tuple, value_dict) tuples.
    """
    mapped = []

    # ── Patient Demographics ──────────────────────────────────────
    if "patient_info" in extracted_data:
        pi = extracted_data["patient_info"]
        demo_map = {
            "name":   ("MedicalReport", "PatientDemographics", "PatientName"),
            "id":     ("MedicalReport", "PatientDemographics", "PatientID"),
            "age":    ("MedicalReport", "PatientDemographics", "Age"),
            "gender": ("MedicalReport", "PatientDemographics", "Gender"),
            "date":   ("MedicalReport", "PatientDemographics", "DateOfReport"),
        }
        for key, path in demo_map.items():
            if key in pi and pi[key]:
                mapped.append((path, {"value": pi[key]}))

    # ── Blood Test Results ────────────────────────────────────────
    if "blood_tests" in extracted_data:
        for test_name, info in extracted_data["blood_tests"].items():
            # Try to resolve the test name to an ontology path
            path = resolve_alias(test_name)

            if path is None:
                # Try harder: clean up the test name
                clean_name = test_name.strip()
                # Remove parenthetical content: "WBC (White Blood Cells)" → "WBC"
                clean_name_short = clean_name.split('(')[0].strip()
                # Try extracting parenthetical: "ALT (SGPT)" → "SGPT"
                paren_match = None
                if '(' in clean_name and ')' in clean_name:
                    paren_match = clean_name[clean_name.index('(')+1 : clean_name.index(')')].strip()

                # Try various forms
                for attempt in [clean_name, clean_name_short, paren_match]:
                    if attempt:
                        path = resolve_alias(attempt)
                        if path:
                            break

            if path:
                value = info.get("value")
                unit = info.get("unit", "")
                # Normalize Indian/lab-absolute units to the ontology's scaled units.
                # WBC / RBC in "cells/cumm" (= cells/µL) → x10^3/µL; platelets /cumm → x10^3/µL.
                unit_norm = unit.lower().replace(" ", "") if isinstance(unit, str) else ""
                if isinstance(value, (int, float)):
                    leaf = path[-1]
                    if leaf in ("WBC", "PlateletCount") and unit_norm in ("cells/cumm", "/cumm", "cumm", "cells/ul", "cells/µl"):
                        value = value / 1000.0
                        unit = "x10^3/uL"
                    elif leaf == "RBC" and unit_norm in ("mill/cumm", "million/cumm", "x10^6/ul", "x10^6/µl"):
                        # already in the right scale, just normalize the unit string
                        unit = "x10^6/uL"
                value_dict = {"value": value, "unit": unit} if unit else {"value": value}
                mapped.append((path, value_dict))
            else:
                # Log unknown terms so the ontology can be expanded deliberately
                try:
                    log_path = os.path.join(os.path.dirname(__file__), "unmapped_terms.log")
                    with open(log_path, "a", encoding="utf-8") as logf:
                        logf.write(
                            f"{datetime.now().isoformat()}\t{test_name}\t"
                            f"{info.get('value')}\t{info.get('unit', '')}\n"
                        )
                except OSError:
                    pass
                # Store under a generic "UnmappedTests" node so data isn't lost
                generic_path = ("MedicalReport", "UnmappedTests", _sanitize_xml_tag(test_name))
                mapped.append((generic_path, {"value": info.get("value"), "unit": info.get("unit", "")}))

    # ── Radiology ─────────────────────────────────────────────────
    if "radiology" in extracted_data:
        for modality, info in extracted_data["radiology"].items():
            path = resolve_alias(modality)
            if path:
                mapped.append((path, {
                    "findings": info.get("findings", ""),
                    "impression": info.get("impression", ""),
                }))

    return mapped


# ──────────────────────────────────────────────────────────────────────
#  STEP 2: BUILD DOM TREE from mapped data
# ──────────────────────────────────────────────────────────────────────

def build_dom(mapped_data, report_id=None):
    """
    Build an XML ElementTree DOM from mapped ontology data.

    The DOM structure mirrors the ontology tree, pruned to only include
    branches that have actual data from the report.

    Args:
        mapped_data: list of (ontology_path, value_dict) from map_to_ontology()
        report_id: optional identifier for this report

    Returns:
        xml.etree.ElementTree.Element (root of the DOM)
    """
    root = ET.Element("MedicalReport")
    root.set("xmlns", "http://openmdr.org/medical/metadata")
    root.set("version", "1.0")

    if report_id:
        root.set("reportId", str(report_id))
    root.set("generatedAt", datetime.now().isoformat())

    for path, value_dict in mapped_data:
        # Navigate / create the path in the DOM tree
        current = root
        for i, node_name in enumerate(path):
            if i == 0:
                # Skip "MedicalReport" — it's the root
                continue

            # Find or create child element
            child = current.find(node_name)
            if child is None:
                child = ET.SubElement(current, node_name)
            current = child

        # Set values on the leaf node
        for attr_key, attr_val in value_dict.items():
            if attr_val is not None and attr_val != "":
                if attr_key == "value":
                    current.text = str(attr_val)
                elif attr_key in ("findings", "impression"):
                    sub = ET.SubElement(current, attr_key.capitalize())
                    sub.text = str(attr_val)
                else:
                    current.set(attr_key, str(attr_val))

        # Add ontology metadata from the ontology tree
        ontology_node = get_node(path)
        if isinstance(ontology_node, dict):
            # 1. dataType — tells any parser how to cast the value ("numeric" or "text")
            if "type" in ontology_node:
                current.set("dataType", ontology_node["type"])

            # 2. unit — always write from ontology (overrides or fills if extractor missed it)
            if "unit" in ontology_node and ontology_node["unit"]:
                current.set("unit", str(ontology_node["unit"]))
                current.set("standardUnit", str(ontology_node["unit"]))

            # 3. Reference ranges (skip None bounds — means "unbounded on that side")
            if "ref_range" in ontology_node:
                ref = ontology_node["ref_range"]
                if isinstance(ref, tuple):
                    if ref[0] is not None:
                        current.set("refLow", str(ref[0]))
                    if ref[1] is not None:
                        current.set("refHigh", str(ref[1]))
                elif isinstance(ref, dict):
                    # Gender-specific ranges
                    for gender, (low, high) in ref.items():
                        if low is not None:
                            current.set(f"refLow_{gender}", str(low))
                        if high is not None:
                            current.set(f"refHigh_{gender}", str(high))

    return root


# ──────────────────────────────────────────────────────────────────────
#  STEP 3: SERIALIZE DOM to XML / JSON
# ──────────────────────────────────────────────────────────────────────

def dom_to_xml_string(root):
    """Convert an ElementTree root to a pretty-printed XML string."""
    rough_string = ET.tostring(root, encoding='unicode', xml_declaration=False)
    parsed = minidom.parseString(rough_string)
    return parsed.toprettyxml(indent="  ", encoding=None)


def save_dom_xml(root, filepath):
    """Save DOM as an XML file."""
    xml_str = dom_to_xml_string(root)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(xml_str)
    print(f"  Saved XML: {filepath}")


def dom_to_dict(element):
    """Recursively convert an ElementTree element to a nested dict."""
    result = {}

    # Attributes
    if element.attrib:
        result["@attributes"] = dict(element.attrib)

    # Text content
    if element.text and element.text.strip():
        text = element.text.strip()
        # Try to convert numeric values
        try:
            text = float(text)
            if text == int(text):
                text = int(text)
        except ValueError:
            pass
        result["@value"] = text

    # Children
    for child in element:
        child_dict = dom_to_dict(child)
        if child.tag in result:
            # Multiple children with same tag → make a list
            if not isinstance(result[child.tag], list):
                result[child.tag] = [result[child.tag]]
            result[child.tag].append(child_dict)
        else:
            result[child.tag] = child_dict

    # Simplify: if only value and no children/attributes, return just the value
    if len(result) == 1 and "@value" in result:
        return result["@value"]

    return result


def save_dom_json(root, filepath):
    """Save DOM as a JSON file."""
    data = {root.tag: dom_to_dict(root)}
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved JSON: {filepath}")


# ──────────────────────────────────────────────────────────────────────
#  FULL PIPELINE: extract → map → DOM → XML/JSON
# ──────────────────────────────────────────────────────────────────────

def generate_dom_from_extraction(extracted_data, report_id=None):
    """
    Full algorithmic pipeline: takes extracted data, maps to ontology,
    builds DOM tree.

    Args:
        extracted_data: dict from inference_pipeline
        report_id: optional identifier

    Returns:
        (dom_root, mapped_data)
    """
    mapped = map_to_ontology(extracted_data)
    dom = build_dom(mapped, report_id)
    return dom, mapped


def process_and_save(extracted_data, output_dir, report_name, report_id=None):
    """
    Generate DOM from extracted data and save as both XML and JSON.

    Returns:
        (xml_path, json_path, dom_root)
    """
    os.makedirs(output_dir, exist_ok=True)

    dom, mapped = generate_dom_from_extraction(extracted_data, report_id)

    base = os.path.splitext(report_name)[0]
    xml_path = os.path.join(output_dir, f"{base}.xml")
    json_path = os.path.join(output_dir, f"{base}.json")

    save_dom_xml(dom, xml_path)
    save_dom_json(dom, json_path)

    return xml_path, json_path, dom


# ──────────────────────────────────────────────────────────────────────
#  GENERATE READABLE HTML from DOM (for visual verification)
# ──────────────────────────────────────────────────────────────────────

def dom_to_html(root):
    """Generate a human-readable HTML representation of the DOM for testing."""
    html = []
    html.append("<!DOCTYPE html>")
    html.append("<html><head>")
    html.append("<meta charset='utf-8'>")
    html.append("<title>Medical Report - DOM Visualization</title>")
    html.append("<style>")
    html.append("""
        body { font-family: 'Segoe UI', Arial, sans-serif; margin: 20px;
               background: #f5f5f5; color: #333; }
        .report { background: white; padding: 30px; border-radius: 8px;
                  box-shadow: 0 2px 10px rgba(0,0,0,0.1); max-width: 800px;
                  margin: 0 auto; }
        h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
        h2 { color: #2980b9; margin-top: 25px; }
        h3 { color: #27ae60; }
        table { width: 100%; border-collapse: collapse; margin: 10px 0; }
        th { background: #3498db; color: white; padding: 10px; text-align: left; }
        td { padding: 8px 10px; border-bottom: 1px solid #eee; }
        tr:hover { background: #f0f7ff; }
        .abnormal { color: #e74c3c; font-weight: bold; }
        .normal { color: #27ae60; }
        .meta { color: #7f8c8d; font-size: 0.85em; }
    """)
    html.append("</style></head><body>")
    html.append("<div class='report'>")

    html.append(f"<h1>Medical Report Metadata (DOM)</h1>")
    report_id = root.get("reportId", "N/A")
    gen_time = root.get("generatedAt", "N/A")
    html.append(f"<p class='meta'>Report ID: {report_id} | Generated: {gen_time}</p>")

    def render_section(element, level=2):
        for child in element:
            tag = child.tag
            # Section headers
            if len(list(child)) > 0 and child.text is None:
                html.append(f"<h{min(level, 4)}>{_humanize(tag)}</h{min(level, 4)}>")
                if _has_table_children(child):
                    html.append("<table><tr><th>Parameter</th><th>Value</th>"
                                "<th>Unit</th><th>Status</th></tr>")
                    _render_table_rows(child)
                    html.append("</table>")
                else:
                    render_section(child, level + 1)
            elif child.text:
                # Leaf value
                val = child.text.strip()
                unit = child.get("standardUnit", child.get("unit", ""))
                status = _check_range(child)
                status_class = "abnormal" if status == "ABNORMAL" else "normal"
                html.append(f"<p><strong>{_humanize(tag)}:</strong> "
                            f"<span class='{status_class}'>{val}</span> {unit} "
                            f"{'⚠' if status == 'ABNORMAL' else '✓' if status == 'NORMAL' else ''}</p>")

    def _has_table_children(element):
        """Check if all children are leaf nodes (good for table display)."""
        for child in element:
            if child.text and len(list(child)) == 0:
                return True
        return False

    def _render_table_rows(element):
        for child in element:
            if len(list(child)) > 0:
                # Sub-sections like Findings, Impression
                for sub in child:
                    if sub.text:
                        html.append(f"<tr><td>{_humanize(child.tag)} - {_humanize(sub.tag)}</td>"
                                    f"<td colspan='3'>{sub.text}</td></tr>")
            elif child.text:
                val = child.text.strip()
                unit = child.get("standardUnit", child.get("unit", ""))
                status = _check_range(child)
                status_class = "abnormal" if status == "ABNORMAL" else "normal"
                status_icon = "⚠ ABNORMAL" if status == "ABNORMAL" else "✓ Normal" if status == "NORMAL" else ""
                html.append(f"<tr><td>{_humanize(child.tag)}</td>"
                            f"<td>{val}</td><td>{unit}</td>"
                            f"<td class='{status_class}'>{status_icon}</td></tr>")

    def _humanize(tag):
        """Convert CamelCase to human-readable."""
        return _re.sub(r'([a-z])([A-Z])', r'\1 \2', tag)

    def _check_range(element):
        """Check if value is within reference range."""
        try:
            val = float(element.text)
        except (ValueError, TypeError):
            return ""
        ref_low = element.get("refLow")
        ref_high = element.get("refHigh")
        if ref_low is not None or ref_high is not None:
            if ref_low is not None and val < float(ref_low):
                return "ABNORMAL"
            if ref_high is not None and val > float(ref_high):
                return "ABNORMAL"
            return "NORMAL"
        # Check gender-specific ranges (male fallback)
        ref_low_m = element.get("refLow_male")
        ref_high_m = element.get("refHigh_male")
        if ref_low_m is not None or ref_high_m is not None:
            if ref_low_m is not None and val < float(ref_low_m):
                return "ABNORMAL"
            if ref_high_m is not None and val > float(ref_high_m):
                return "ABNORMAL"
            return "NORMAL"
        return ""

    render_section(root)

    html.append("</div></body></html>")
    return "\n".join(html)


def save_dom_html(root, filepath):
    """Save DOM as a readable HTML file for visual verification."""
    html_str = dom_to_html(root)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html_str)
    print(f"  Saved HTML: {filepath}")


# ──────────────────────────────────────────────────────────────────────
#  STANDALONE TEST
# ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Quick test with sample extracted data
    sample_extraction = {
        "patient_info": {
            "name": "Ramesh Kumar",
            "id": "MR-2024-00147",
            "age": 52,
            "gender": "Male",
            "date": "2024-11-15",
        },
        "blood_tests": {
            "Hemoglobin":       {"value": 12.8, "unit": "g/dL"},
            "Hematocrit":       {"value": 38.2, "unit": "%"},
            "WBC":              {"value": 7.2,  "unit": "x10^3/uL"},
            "RBC":              {"value": 4.5,  "unit": "x10^6/uL"},
            "Platelet Count":   {"value": 210,  "unit": "x10^3/uL"},
            "Total Cholesterol": {"value": 245, "unit": "mg/dL"},
            "LDL":              {"value": 162,  "unit": "mg/dL"},
            "HDL":              {"value": 38,   "unit": "mg/dL"},
            "Triglycerides":    {"value": 225,  "unit": "mg/dL"},
        },
        "radiology": {},
    }

    dom, mapped = generate_dom_from_extraction(sample_extraction, "TEST-001")

    print("=" * 60)
    print("  DOM TREE (XML)")
    print("=" * 60)
    print(dom_to_xml_string(dom))

    print("\nMapped ontology paths:")
    for path, val in mapped:
        print(f"  {' > '.join(path)} = {val}")
