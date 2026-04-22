"""
Condition Linker — diagnostic DOM -> condition inferences
=========================================================
Bridges `medical_ontology.py` (diagnostic) and `medical_conditions.py`
(proposal). Walks a built DOM, fires threshold rules from
`CONDITION_ONTOLOGY`, and attaches a `<Conditions>` branch under the
DOM root listing the conditions whose rules matched.

Why this lives in its own module
--------------------------------
- Keeps `dom_generator.build_dom` unchanged — the 4th-meeting invariant
  "DOM is a subtree of the diagnostic ontology, extended only at the
  bottom" still holds for the primary pass. Condition attachment is a
  separate, explicit post-pass so the diagnostic DOM is still verifiable
  as a strict ontology subtree in isolation.
- The condition ontology is still a proposal (v0.1). If the mentor asks
  us to swap Mondo for SNOMED-as-primary, or to delete the threshold
  engine entirely, nothing in the diagnostic pipeline changes.

Scope (v0.1)
------------
- Only `detection: "threshold"` conditions are evaluated. Rules are ANDed
  within a condition.
- `detection: "text_classifier"` conditions (Pneumonia, COVID-19, TB,
  Cardiomegaly) are skipped with a noted reason — they need an NLP pass
  over radiology Findings/Impression leaves that is out of scope here.
- Unit matching is not enforced: rules are written in the same units the
  diagnostic ontology uses, and `map_to_ontology` already normalizes
  extracted values into those units. If a rule's unit ever drifts from
  the ontology leaf's unit, that's a rule bug — not handled at runtime.
"""

import xml.etree.ElementTree as ET

from medical_conditions import CONDITION_ONTOLOGY, iter_conditions


_OPS = {
    ">":  lambda a, b: a >  b,
    ">=": lambda a, b: a >= b,
    "<":  lambda a, b: a <  b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
}


def _collect_numeric_leaves(dom_root):
    """Return {ontology_path_tuple: float_value} for every numeric leaf."""
    values = {}

    def walk(element, path):
        children = list(element)
        if not children:
            text = (element.text or "").strip()
            if not text:
                return
            try:
                values[path] = float(text)
            except ValueError:
                pass  # non-numeric leaf — not a threshold target
            return
        for child in children:
            walk(child, path + (child.tag,))

    walk(dom_root, (dom_root.tag,))
    return values


def evaluate_conditions(dom_root):
    """Fire threshold rules against a built DOM.

    Returns a list of dicts, one per matched condition:
        {
          "condition_path": ("Diseases","Endocrine","DiabetesMellitusType2"),
          "condition":      <the full condition dict from CONDITION_ONTOLOGY>,
          "evidence":       [(rule_dict, observed_value), ...],
        }
    """
    values = _collect_numeric_leaves(dom_root)
    matches = []

    for cpath, cond in iter_conditions():
        if cond.get("detection") != "threshold":
            continue
        rules = cond.get("diagnostic_rules") or []
        if not rules:
            continue

        evidence = []
        all_pass = True
        for rule in rules:
            observed = values.get(tuple(rule["path"]))
            if observed is None:
                all_pass = False
                break
            op = _OPS.get(rule["op"])
            if op is None or not op(observed, rule["value"]):
                all_pass = False
                break
            evidence.append((rule, observed))

        if all_pass:
            matches.append({
                "condition_path": cpath,
                "condition":      cond,
                "evidence":       evidence,
            })

    return matches


def attach_conditions(dom_root, matches=None):
    """Materialize matched conditions as a `<Conditions>` child of the root.

    Each match becomes a `<Condition>` element carrying Mondo / SNOMED /
    ICD-10 / UMLS codes as attributes, plus one `<Evidence>` child per
    rule that fired. No-op when there are no matches.
    """
    if matches is None:
        matches = evaluate_conditions(dom_root)
    if not matches:
        return dom_root

    # Prevent double-attach on re-runs.
    existing = dom_root.find("Conditions")
    if existing is not None:
        dom_root.remove(existing)

    cont = ET.SubElement(dom_root, "Conditions")
    for m in matches:
        cond = m["condition"]
        el = ET.SubElement(cont, "Condition")
        el.set("name",  m["condition_path"][-1])
        el.set("mondo", cond["mondo"])
        if cond.get("snomed"):   el.set("snomed",   cond["snomed"])
        if cond.get("icd10"):    el.set("icd10",    cond["icd10"])
        if cond.get("umls_cui"): el.set("umls_cui", cond["umls_cui"])
        el.set("category", "/".join(m["condition_path"][:-1]))

        for rule, observed in m["evidence"]:
            ev = ET.SubElement(el, "Evidence")
            ev.set("leaf",     "/".join(rule["path"]))
            ev.set("op",       rule["op"])
            ev.set("threshold", str(rule["value"]))
            ev.set("observed", str(observed))
            if rule.get("unit"):
                ev.set("unit", rule["unit"])

    return dom_root


if __name__ == "__main__":
    # Smoke test: synthesize a minimal DOM with an abnormal HbA1c and
    # verify the DiabetesMellitusType2 condition fires.
    from dom_generator import generate_dom_from_extraction, dom_to_xml_string

    sample = {
        "patient_info": {"name": "Test Patient", "age": 55, "gender": "Male"},
        "blood_tests": {
            "HbA1c":           {"value": 7.2,  "unit": "%"},
            "Fasting Glucose": {"value": 145,  "unit": "mg/dL"},
            "Hemoglobin":      {"value": 11.0, "unit": "g/dL"},
            "TSH":             {"value": 6.5,  "unit": "mIU/L"},
            "LDL":             {"value": 155,  "unit": "mg/dL"},
        },
        "radiology": {},
    }
    dom, _ = generate_dom_from_extraction(sample, "LINK-TEST")
    matches = evaluate_conditions(dom)
    attach_conditions(dom, matches)

    print(f"{len(matches)} condition(s) matched:")
    for m in matches:
        print(f"  - {m['condition_path'][-1]:<28} "
              f"mondo={m['condition']['mondo']}  "
              f"(evidence: {len(m['evidence'])} rule(s))")
    print()
    print(dom_to_xml_string(dom))
