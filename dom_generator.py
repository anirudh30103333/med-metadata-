"""
DOM Generator — Document Object Model for Medical Metadata
============================================================
Takes extracted key-value pairs from the inference pipeline and maps
them to the medical ontology tree, producing a pruned DOM that is a
**strict subtree of the ontology**, extended only at the bottom.

Algorithmic (not LLM-based), per the mentor's 3rd-meeting guidance:
  "If you generate DOM from LLM, it may create all kinds of nonsense.
   Just implement an algorithm to create the tree."

4th-meeting invariants enforced by build_dom:
  1. Every DOM node's tag comes from an ontology term.
  2. The DOM's non-Extensions subtree is a strict subtree of the ontology.
  3. Terms not in the ontology attach only as leaves under <Extensions>.
  4. Each leaf carries a value-dict (value + unit + ref_range + status).

Output formats: XML and JSON.
"""

import os
import re as _re
import json
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime
import copy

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


def _normalize_gender(g):
    if not g:
        return None
    g = str(g).strip().lower()
    if g in ("m", "male"):
        return "male"
    if g in ("f", "female"):
        return "female"
    return None


def _compute_status(value, ref_range, ref_range_gendered, gender):
    """Return "normal" | "abnormal" | "unknown" for a leaf value.

    Handles unbounded ranges (None low or high) and gender-specific ranges.
    """
    if not isinstance(value, (int, float)):
        return "unknown"
    rng = None
    if ref_range_gendered and gender and gender in ref_range_gendered:
        rng = ref_range_gendered[gender]
    elif ref_range is not None:
        rng = ref_range
    if rng is None:
        return "unknown"
    low, high = rng
    if low is not None and value < low:
        return "abnormal"
    if high is not None and value > high:
        return "abnormal"
    return "normal"


def _enrich_value_dict(base, ontology_node, gender):
    """Attach ref_range / ref_range_gendered / status to a leaf value dict.

    Status is only computed for numeric leaves — text leaves (demographics,
    radiology findings) do not carry a status field.
    """
    enriched = dict(base)
    leaf_type = None
    if isinstance(ontology_node, dict):
        leaf_type = ontology_node.get("type")
        ref = ontology_node.get("ref_range")
        if isinstance(ref, tuple):
            enriched["ref_range"] = list(ref)
        elif isinstance(ref, dict):
            enriched["ref_range_gendered"] = {g: list(rng) for g, rng in ref.items()}
        if not enriched.get("unit") and ontology_node.get("unit"):
            enriched["unit"] = ontology_node["unit"]
    if leaf_type == "numeric":
        enriched["status"] = _compute_status(
            enriched.get("value"),
            enriched.get("ref_range"),
            enriched.get("ref_range_gendered"),
            gender,
        )
    return enriched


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
    pi = extracted_data.get("patient_info") or {}
    gender = _normalize_gender(pi.get("gender"))

    # ── Patient Demographics ──────────────────────────────────────
    demo_map = {
        "name":   ("MedicalReport", "PatientDemographics", "PatientName"),
        "id":     ("MedicalReport", "PatientDemographics", "PatientID"),
        "age":    ("MedicalReport", "PatientDemographics", "Age"),
        "gender": ("MedicalReport", "PatientDemographics", "Gender"),
        "date":   ("MedicalReport", "PatientDemographics", "DateOfReport"),
    }
    for key, path in demo_map.items():
        if key in pi and pi[key]:
            base = {"value": pi[key]}
            mapped.append((path, _enrich_value_dict(base, get_node(path), gender)))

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
                base = {"value": value, "unit": unit} if unit else {"value": value}
                mapped.append((path, _enrich_value_dict(base, get_node(path), gender)))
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
                # Attach under a per-branch <Extensions> leaf so "additional
                # only at the bottom" holds LOCALLY to the branch the term
                # came from. The Extensions sentinel carries its home branch
                # as path[1:-1]; build_dom recognises it and routes accordingly.
                generic_path = (
                    "MedicalReport", "Extensions",
                    "BloodTests", _sanitize_xml_tag(test_name),
                )
                base = {"value": info.get("value"), "unit": info.get("unit", "")}
                mapped.append((generic_path, base))

    # ── Radiology ─────────────────────────────────────────────────
    # Each modality is an ontology sub-tree with Findings + Impression leaves,
    # so we emit one (path, value) pair per leaf — never any non-ontology tag.
    if "radiology" in extracted_data:
        for modality, info in extracted_data["radiology"].items():
            modality_path = resolve_alias(modality)
            if not modality_path:
                continue
            for sub_key, ont_key in (("findings", "Findings"),
                                     ("impression", "Impression")):
                text = info.get(sub_key)
                if not text:
                    continue
                leaf_path = modality_path + (ont_key,)
                base = {"value": text}
                mapped.append((leaf_path, _enrich_value_dict(base, get_node(leaf_path), gender)))

    return mapped


# ──────────────────────────────────────────────────────────────────────
#  STEP 2: BUILD DOM TREE from mapped data
# ──────────────────────────────────────────────────────────────────────

def build_dom(mapped_data, report_id=None):
    """
    Build a DOM XML tree as a strict subtree of the medical ontology.

    Algorithm (4th-meeting mentor spec — recursive, explicit):

      Phase A — Locate + collect:
        Split mapped_data into resolved (ontology-backed paths) and
        extensions (terms routed to the Extensions sentinel by
        map_to_ontology because they had no ontology match).

      Phase B — Prune:
        Call prune_ontology(resolved_paths) to produce a nested-dict
        subtree containing exactly the ancestors + leaves of every
        resolved term. This is THE subtree that becomes the DOM.

      Phase C — Recursively materialize:
        Walk the pruned subtree with _materialize(). For every
        non-leaf node create a matching XML element. For every leaf
        attach the extracted value-dict (value + unit + ref_range +
        status) as text + attributes. Every DOM node by construction
        comes from an ontology term.

      Phase D — Extensions at the bottom:
        If any terms didn't resolve, attach a single <Extensions>
        element directly under the root with one leaf per extension.
        Per mentor: "additional only at the bottom."
    """
    root = ET.Element("MedicalReport")
    root.set("xmlns", "http://openmdr.org/medical/metadata")
    root.set("version", "1.0")
    if report_id:
        root.set("reportId", str(report_id))
    root.set("generatedAt", datetime.now().isoformat())

    # Phase A — partition resolved paths from Extensions. Extensions carry
    # their home branch (e.g. "BloodTests") as path[2]; we group them so
    # each branch gets its own <Extensions> child, not one flat root bucket.
    resolved = []
    extensions_by_branch = {}  # branch_name -> [(tag, value_dict), ...]
    for path, value_dict in mapped_data:
        if len(path) >= 2 and path[1] == "Extensions":
            branch = path[2] if len(path) >= 4 else "Other"
            extensions_by_branch.setdefault(branch, []).append((path[-1], value_dict))
        else:
            resolved.append((tuple(path), value_dict))

    # Phase B — prune the ontology to the subtree covering resolved paths
    values_by_path = {p: v for p, v in resolved}
    subtree = prune_ontology([list(p) for p in values_by_path.keys()])

    # Phase C — recursively materialize the pruned subtree into XML
    inner = subtree.get("MedicalReport", {}) if isinstance(subtree, dict) else {}
    _materialize(inner, root, values_by_path, ("MedicalReport",))

    # Phase D — extensions attach only at the bottom, one per branch,
    # preserving mentor's "additional only at the bottom" locally.
    for branch, items in extensions_by_branch.items():
        parent = root.find(branch)
        if parent is None:
            parent = ET.SubElement(root, branch)
        ext_el = ET.SubElement(parent, "Extensions")
        for tag, value_dict in items:
            leaf = ET.SubElement(ext_el, _sanitize_xml_tag(tag))
            _write_leaf_value(leaf, value_dict, ontology_node=None)

    return root


def _materialize(subtree_node, dom_parent, values_by_path, path_so_far):
    """Recursively walk a pruned ontology subtree and build XML under dom_parent.

    Leaves in the pruned tree are identified by the presence of 'type' in
    their metadata dict (ontology leaf convention). Internal nodes only
    contain child-name -> child-dict mappings.
    """
    if not isinstance(subtree_node, dict):
        return

    if "type" in subtree_node:  # leaf metadata reached
        _write_leaf_value(
            dom_parent,
            values_by_path.get(path_so_far, {}),
            ontology_node=subtree_node,
        )
        return

    for child_key, child_node in subtree_node.items():
        child_el = ET.SubElement(dom_parent, child_key)
        _materialize(child_node, child_el, values_by_path, path_so_far + (child_key,))


def _write_leaf_value(element, value_dict, ontology_node):
    """Write a leaf's value-dict onto an XML element as text + attributes."""
    value_dict = value_dict or {}

    val = value_dict.get("value")
    if val is not None and val != "":
        element.text = str(val)

    # Radiology-style sub-elements
    for sub_key in ("findings", "impression"):
        sub_val = value_dict.get(sub_key)
        if sub_val:
            sub = ET.SubElement(element, sub_key.capitalize())
            sub.text = str(sub_val)

    unit = value_dict.get("unit") or (ontology_node.get("unit") if isinstance(ontology_node, dict) else None)
    if unit:
        element.set("unit", str(unit))
        element.set("standardUnit", str(unit))

    if isinstance(ontology_node, dict):
        if "type" in ontology_node:
            element.set("dataType", ontology_node["type"])
        ref = ontology_node.get("ref_range")
        if isinstance(ref, tuple):
            if ref[0] is not None:
                element.set("refLow", str(ref[0]))
            if ref[1] is not None:
                element.set("refHigh", str(ref[1]))
        elif isinstance(ref, dict):
            for g, (low, high) in ref.items():
                if low is not None:
                    element.set(f"refLow_{g}", str(low))
                if high is not None:
                    element.set(f"refHigh_{g}", str(high))

    status = value_dict.get("status")
    if status:
        element.set("status", status)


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


def _as_num_or_none(s):
    if s is None:
        return None
    try:
        v = float(s)
        return int(v) if v == int(v) else v
    except (ValueError, TypeError):
        return s


_INTERNAL_ATTRS = {"dataType", "standardUnit"}
# Root-only metadata attributes — emitted under a dedicated "_meta" key in
# JSON rather than the generic "@attributes" bucket, so demographics /
# BloodTests / RadiologyTests remain the real top-level entries.
_ROOT_META_ATTRS = {"xmlns", "version", "reportId", "generatedAt"}


def dom_to_dict(element, _is_root=True):
    """Convert an ElementTree element to a clean nested dict.

    Leaves (elements with no children and optional text + attrs) collapse
    into a flat value-dict shaped like:

        {"value": 14.5, "unit": "g/dL",
         "ref_range": [13.0, 17.0], "status": "normal"}

    Gender-specific ranges become `ref_range_gendered: {"male": [...], ...}`.
    Text-only leaves with no attrs collapse to the raw value. This matches
    the mentor's "value itself is a dictionary" intent and leaves room for
    additional keys (e.g. medical conditions) without a schema change.
    """
    # Dedicated rendering for the condition-linker branch — flatten to
    # a clean list of condition dicts rather than the generic nested form.
    if element.tag == "Conditions":
        conds = []
        for c in element.findall("Condition"):
            entry = {
                "name":     c.get("name"),
                "category": c.get("category"),
                "codes": {
                    "mondo":    c.get("mondo"),
                    "snomed":   c.get("snomed"),
                    "icd10":    c.get("icd10"),
                    "umls_cui": c.get("umls_cui"),
                },
                "evidence": [
                    {k: v for k, v in {
                        "leaf":      ev.get("leaf"),
                        "op":        ev.get("op"),
                        "threshold": _as_num_or_none(ev.get("threshold")),
                        "observed":  _as_num_or_none(ev.get("observed")),
                        "unit":      ev.get("unit"),
                        "keyword":   ev.get("keyword"),
                        "phrase":    ev.get("phrase"),
                    }.items() if v is not None}
                    for ev in c.findall("Evidence")
                ],
            }
            entry["codes"] = {k: v for k, v in entry["codes"].items() if v}
            conds.append(entry)
        return conds

    has_children = len(list(element)) > 0

    if not has_children:
        text = (element.text or "").strip()
        val = None
        if text:
            try:
                v = float(text)
                val = int(v) if v == int(v) else v
            except ValueError:
                val = text

        attrs = {k: v for k, v in element.attrib.items() if k not in _INTERNAL_ATTRS}

        if not attrs:
            return val if val is not None else ""

        out = {}
        if val is not None:
            out["value"] = val
        if "unit" in attrs:
            out["unit"] = attrs.pop("unit")

        low = attrs.pop("refLow", None)
        high = attrs.pop("refHigh", None)
        if low is not None or high is not None:
            out["ref_range"] = [_as_num_or_none(low), _as_num_or_none(high)]

        gendered = {}
        for g in ("male", "female"):
            gl = attrs.pop(f"refLow_{g}", None)
            gh = attrs.pop(f"refHigh_{g}", None)
            if gl is not None or gh is not None:
                gendered[g] = [_as_num_or_none(gl), _as_num_or_none(gh)]
        if gendered:
            out["ref_range_gendered"] = gendered

        if "status" in attrs:
            out["status"] = attrs.pop("status")
        if attrs:
            out["attributes"] = attrs
        return out

    # Internal element — recurse
    result = {}
    kept = {k: v for k, v in element.attrib.items() if k not in _INTERNAL_ATTRS}
    if _is_root:
        meta = {k: kept.pop(k) for k in list(kept) if k in _ROOT_META_ATTRS}
        if meta:
            result["_meta"] = meta
    if kept:
        result["@attributes"] = kept

    for child in element:
        child_dict = dom_to_dict(child, _is_root=False)
        if child.tag in result:
            if not isinstance(result[child.tag], list):
                result[child.tag] = [result[child.tag]]
            result[child.tag].append(child_dict)
        else:
            result[child.tag] = child_dict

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

    # Post-pass: attach inferred conditions. Kept as an explicit call so
    # the diagnostic DOM returned by build_dom stays a strict ontology
    # subtree in isolation — the <Conditions> branch is layered on after.
    from condition_linker import attach_conditions
    attach_conditions(dom)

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

def dom_to_html(root, anonymize=False):
    """Generate a human-readable HTML representation of the DOM for testing."""
    if anonymize:
        from anonymizer import anonymize_dom
        # clone the root to avoid mutating the original
        root = copy.deepcopy(root)
        anonymize_dom(root, id_salt="default_salt")
        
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
        .conditions { background: #fff6f6; border-left: 4px solid #c0392b;
                      padding: 12px 18px; margin: 20px 0; border-radius: 4px; }
        .conditions h2 { color: #c0392b; margin-top: 0; }
        .cond-name { font-weight: bold; color: #c0392b; }
        .cond-codes { color: #7f8c8d; font-size: 0.85em; font-family: monospace; }
        .cond-evidence { margin: 6px 0 6px 20px; font-size: 0.9em; color: #555; }
    """)
    html.append("</style></head><body>")
    html.append("<div class='report'>")

    html.append(f"<h1>Medical Report Metadata (DOM)</h1>")
    report_id = root.get("reportId", "N/A")
    gen_time = root.get("generatedAt", "N/A")
    html.append(f"<p class='meta'>Report ID: {report_id} | Generated: {gen_time}</p>")

    def render_conditions(cond_el):
        """Dedicated block for the post-pass <Conditions> branch."""
        conds = cond_el.findall("Condition")
        if not conds:
            return
        html.append("<div class='conditions'>")
        html.append("<h2>Diagnosed Conditions (inferred)</h2>")
        html.append("<table><tr><th>Condition</th><th>Codes</th>"
                    "<th>Evidence</th></tr>")
        for c in conds:
            name = c.get("name", "")
            code_bits = []
            for attr, label in (("mondo", "Mondo"), ("snomed", "SNOMED"),
                                ("icd10", "ICD-10"), ("umls_cui", "UMLS")):
                v = c.get(attr)
                if v:
                    code_bits.append(f"{label}:{v}")
            codes_html = "<br>".join(code_bits)
            ev_bits = []
            for ev in c.findall("Evidence"):
                leaf = ev.get("leaf", "").split("/")[-1]
                ev_bits.append(
                    f"{leaf} {ev.get('op','')} {ev.get('threshold','')} "
                    f"(observed {ev.get('observed','')}"
                    f"{' ' + ev.get('unit') if ev.get('unit') else ''})"
                )
            ev_html = "<br>".join(ev_bits)
            html.append(f"<tr><td class='cond-name'>{_humanize(name)}</td>"
                        f"<td class='cond-codes'>{codes_html}</td>"
                        f"<td class='cond-evidence'>{ev_html}</td></tr>")
        html.append("</table></div>")

    def render_section(element, level=2):
        for child in element:
            tag = child.tag
            if tag == "Conditions":
                render_conditions(child)
                continue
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


def save_dom_html(root, filepath, anonymize=False):
    """Save DOM as a readable HTML file for visual verification."""
    html_str = dom_to_html(root, anonymize=anonymize)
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
