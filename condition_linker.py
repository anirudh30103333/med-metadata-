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

Scope (v0.2)
------------
- `detection: "threshold"` conditions: rules are ANDed within a condition.
- `detection: "text_classifier"` conditions: each condition declares a
  list of `keywords` (radiology synonyms). The linker scans every text
  leaf listed in the condition's `interprets` for any keyword with a
  word-boundary regex and a small negation lookback. A keyword whose
  preceding tokens contain a negation cue ("no cardiomegaly", "ruled
  out", "heart size is normal") does not count as a hit.
- Unit matching is not enforced: rules are written in the same units the
  diagnostic ontology uses, and `map_to_ontology` already normalizes
  extracted values into those units. If a rule's unit ever drifts from
  the ontology leaf's unit, that's a rule bug — not handled at runtime.
"""

import re
import xml.etree.ElementTree as ET

from medical_conditions import CONDITION_ONTOLOGY, iter_conditions


_OPS = {
    ">":  lambda a, b: a >  b,
    ">=": lambda a, b: a >= b,
    "<":  lambda a, b: a <  b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
}


# Negation cues for the text-classifier branch. A keyword hit is suppressed
# if any cue appears within _NEGATION_WINDOW word tokens of the match
# (before OR after) in the same sentence — covers "no cardiomegaly",
# "free of consolidation" (catches via "free"), "cardiomegaly ruled out"
# (catches via forward window), "no evidence of pneumonia" (catches via
# "no" — "evidence" / "signs" are not needed once "no" is in the cue list).
# "normal" alone is intentionally NOT a cue: "Adrenals normal. Cardiomegaly
# noted" would falsely negate if it were.
_NEGATION_CUES = (
    "no", "not", "without", "absent", "denies", "negative",
    "free", "ruled", "rule", "unremarkable",
)
_NEGATION_WINDOW = 6
_SENTENCE_END = re.compile(r"[.!?]")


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


def _collect_text_leaves(dom_root):
    """Return {ontology_path_tuple: text} for every non-empty text leaf
    under RadiologyTests.

    Path tuple shape matches the `interprets` entries in
    medical_conditions.py — e.g. ``("MedicalReport", "RadiologyTests",
    "CT", "Findings")``.
    """
    leaves = {}
    rad = dom_root.find("RadiologyTests")
    if rad is None:
        return leaves
    for modality in rad:
        for leaf in modality:
            text = (leaf.text or "").strip()
            if not text:
                continue
            path = ("MedicalReport", "RadiologyTests", modality.tag, leaf.tag)
            leaves[path] = text
    return leaves


def _find_keyword(text, keyword):
    """Case-insensitive, word-boundary search for ``keyword`` in ``text``.

    Returns ``(start, end, span)`` of the first match, or ``None``.
    """
    pat = re.compile(r"\b" + re.escape(keyword) + r"\b", re.IGNORECASE)
    m = pat.search(text)
    if not m:
        return None
    return (m.start(), m.end(), m.group(0))


def _sentence_around(text, start, end):
    """Return the sentence (clause between ``.`` / ``!`` / ``?`` boundaries)
    that contains the span [start, end)."""
    # Find the boundary BEFORE start
    pre = text[:start]
    last_pre = -1
    for m in _SENTENCE_END.finditer(pre):
        last_pre = m.end()
    lo = last_pre if last_pre >= 0 else 0
    # Find the boundary AFTER end
    nxt = _SENTENCE_END.search(text, end)
    hi = nxt.start() if nxt else len(text)
    return text[lo:hi], start - lo, end - lo


def _is_negated(text, match_start, match_end, window=_NEGATION_WINDOW):
    """True if a negation cue appears within ``window`` word tokens of the
    match, in the same sentence (before OR after)."""
    sentence, rel_start, rel_end = _sentence_around(text, match_start, match_end)
    back_tokens = re.findall(r"[A-Za-z\-]+", sentence[:rel_start])[-window:]
    fwd_tokens  = re.findall(r"[A-Za-z\-]+", sentence[rel_end:])[:window]
    haystack = " ".join(back_tokens + fwd_tokens).lower()
    if not haystack:
        return False
    for cue in _NEGATION_CUES:
        if re.search(r"\b" + re.escape(cue) + r"\b", haystack):
            return True
    return False


def _surrounding_phrase(text, start, end, context=40):
    """~80-char window around the match for human-readable evidence."""
    lo = max(0, start - context)
    hi = min(len(text), end + context)
    snippet = text[lo:hi].strip()
    if lo > 0:
        snippet = "…" + snippet
    if hi < len(text):
        snippet = snippet + "…"
    return snippet


def evaluate_conditions(dom_root):
    """Fire threshold + text-classifier rules against a built DOM.

    Returns a list of dicts, one per matched condition:
        {
          "condition_path": ("Diseases", "Endocrine", "DiabetesMellitusType2"),
          "condition":      <the full condition dict from CONDITION_ONTOLOGY>,
          "evidence":       [...],
          "detection":      "threshold" | "text_classifier",
        }

    Threshold evidence items are ``(rule_dict, observed_value)`` tuples.
    Text-classifier evidence items are dicts with ``leaf`` / ``keyword`` /
    ``phrase`` keys. ``attach_conditions`` handles both shapes.
    """
    numeric_values = _collect_numeric_leaves(dom_root)
    text_leaves    = _collect_text_leaves(dom_root)
    matches = []

    for cpath, cond in iter_conditions():
        detection = cond.get("detection")

        if detection == "threshold":
            rules = cond.get("diagnostic_rules") or []
            if not rules:
                continue
            evidence = []
            all_pass = True
            for rule in rules:
                observed = numeric_values.get(tuple(rule["path"]))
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
                    "detection":      "threshold",
                })

        elif detection == "text_classifier":
            keywords = cond.get("keywords") or []
            if not keywords:
                # Backward-compat: a text-classifier entry without keywords
                # is treated as not-yet-populated and silently skipped.
                continue
            interprets = cond.get("interprets") or []
            evidence = []
            for diag_path in interprets:
                diag_tuple = tuple(diag_path)
                text = text_leaves.get(diag_tuple)
                if not text:
                    continue
                for kw in keywords:
                    found = _find_keyword(text, kw)
                    if not found:
                        continue
                    if _is_negated(text, found[0], found[1]):
                        continue
                    evidence.append({
                        "leaf":    diag_tuple,
                        "keyword": kw,
                        "phrase":  _surrounding_phrase(text, found[0], found[1]),
                    })
                    break  # one positive hit per leaf is enough
            if evidence:
                matches.append({
                    "condition_path": cpath,
                    "condition":      cond,
                    "evidence":       evidence,
                    "detection":      "text_classifier",
                })

    return matches


def attach_conditions(dom_root, matches=None):
    """Materialize matched conditions as a `<Conditions>` child of the root.

    Each match becomes a `<Condition>` element carrying Mondo / SNOMED /
    ICD-10 / UMLS codes as attributes, plus one `<Evidence>` child per
    fired rule (threshold) or keyword hit (text_classifier). No-op when
    there are no matches.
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
        if m.get("detection"):
            el.set("detection", m["detection"])

        for ev_item in m["evidence"]:
            ev = ET.SubElement(el, "Evidence")
            if isinstance(ev_item, tuple):
                # threshold evidence: (rule_dict, observed_value)
                rule, observed = ev_item
                ev.set("leaf",     "/".join(rule["path"]))
                ev.set("op",       rule["op"])
                ev.set("threshold", str(rule["value"]))
                ev.set("observed", str(observed))
                if rule.get("unit"):
                    ev.set("unit", rule["unit"])
            else:
                # text-classifier evidence: dict with leaf/keyword/phrase
                ev.set("leaf",    "/".join(ev_item["leaf"]))
                ev.set("keyword", ev_item["keyword"])
                ev.set("phrase",  ev_item["phrase"])

    return dom_root


if __name__ == "__main__":
    # Smoke test: threshold + text-classifier branches.
    from dom_generator import generate_dom_from_extraction, dom_to_xml_string

    # ── (1) Threshold: HbA1c=7.2 should fire DiabetesMellitusType2 ────
    threshold_sample = {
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
    dom, _ = generate_dom_from_extraction(threshold_sample, "LINK-TEST")
    matches = evaluate_conditions(dom)
    attach_conditions(dom, matches)

    print(f"[Threshold] {len(matches)} condition(s) matched:")
    for m in matches:
        print(f"  - {m['condition_path'][-1]:<28} "
              f"mondo={m['condition']['mondo']}  "
              f"(evidence: {len(m['evidence'])} item(s))")

    # ── (2) Text positive: literal "Cardiomegaly" in CT findings ──────
    positive_sample = {
        "patient_info": {"name": "Test Patient", "age": 78, "gender": "Female"},
        "blood_tests":  {},
        "radiology": {
            "ct": {
                "findings": (
                    "Chest base: Peri-bronchovascular consolidations and "
                    "ground-glass opacities noted in visualized right middle "
                    "and lower lobes. Cardiomegaly with biventricular and "
                    "biatrial enlargement noted. Few fibrotic bands noted in "
                    "left lower lobe."
                ),
                "impression": "Findings suggestive of cardiac enlargement.",
            }
        },
    }
    dom_pos, _ = generate_dom_from_extraction(positive_sample, "LINK-TXT-POS")
    matches_pos = evaluate_conditions(dom_pos)
    attach_conditions(dom_pos, matches_pos)
    print(f"\n[Text positive] {len(matches_pos)} condition(s) matched:")
    for m in matches_pos:
        kw_hits = ", ".join(
            ev["keyword"] for ev in m["evidence"]
            if isinstance(ev, dict) and ev.get("keyword")
        )
        print(f"  - {m['condition_path'][-1]:<28} keyword(s)=[{kw_hits}]")

    # ── (3) Text negation: "No cardiomegaly" should NOT fire ─────────
    negation_sample = {
        "patient_info": {"name": "Test Patient", "age": 40, "gender": "Male"},
        "blood_tests":  {},
        "radiology": {
            "ct": {
                "findings": "No cardiomegaly. Heart size is normal. Lungs clear.",
            }
        },
    }
    dom_neg, _ = generate_dom_from_extraction(negation_sample, "LINK-TXT-NEG")
    matches_neg = evaluate_conditions(dom_neg)
    cardio_neg = [m for m in matches_neg
                  if m["condition_path"][-1] == "Cardiomegaly"]
    print(f"\n[Text negation] Cardiomegaly fired? "
          f"{'YES (BUG)' if cardio_neg else 'no (correct)'}")

    # ── (4) Different condition: pneumonia from prose ────────────────
    pneumonia_sample = {
        "patient_info": {"name": "Test Patient", "age": 60, "gender": "Female"},
        "blood_tests":  {},
        "radiology": {
            "xray": {
                "findings": (
                    "Patchy opacities in the right middle lobe consistent "
                    "with pneumonia. Air bronchogram visible."
                ),
            }
        },
    }
    dom_pn, _ = generate_dom_from_extraction(pneumonia_sample, "LINK-TXT-PN")
    matches_pn = evaluate_conditions(dom_pn)
    pn_fired = [m for m in matches_pn
                if m["condition_path"][-1] == "Pneumonia"]
    print(f"\n[Text pneumonia] Pneumonia fired? "
          f"{'yes (correct)' if pn_fired else 'NO (BUG)'}")

    print()
    print("-" * 60)
    print("DOM with text-positive Cardiomegaly attached:")
    print("-" * 60)
    print(dom_to_xml_string(dom_pos))
