"""
Medical Ontology Tree
=====================
Defines a hierarchical ontology of medical diagnostic tests.
Used by the DOM generator to map extracted values from reports
to standard medical terms.

Based on standard medical terminologies (LOINC / SNOMED-CT inspired).
"""

# ──────────────────────────────────────────────────────────────────────
#  ONTOLOGY TREE — nested dict structure
#  Leaf nodes have: {"unit": ..., "type": "numeric"|"text", "ref_range": ...}
# ──────────────────────────────────────────────────────────────────────

ONTOLOGY_TREE = {
    "MedicalReport": {
        "PatientDemographics": {
            "PatientID":    {"type": "text",    "unit": None},
            "PatientName":  {"type": "text",    "unit": None},
            "Age":          {"type": "numeric", "unit": "years"},
            "Gender":       {"type": "text",    "unit": None},
            "DateOfReport": {"type": "text",    "unit": None},
        },
        "BloodTests": {
            "CBC": {
                "Hemoglobin":     {"type": "numeric", "unit": "g/dL",     "ref_range": {"male": (13.0, 17.0), "female": (12.0, 15.5)}},
                "Hematocrit":     {"type": "numeric", "unit": "%",        "ref_range": (36.0, 54.0)},
                "WBC":            {"type": "numeric", "unit": "x10^3/uL", "ref_range": (4.5, 11.0)},
                "RBC":            {"type": "numeric", "unit": "x10^6/uL", "ref_range": (4.0, 6.0)},
                "PlateletCount":  {"type": "numeric", "unit": "x10^3/uL", "ref_range": (150, 400)},
                "Neutrophils":    {"type": "numeric", "unit": "%",        "ref_range": (40, 70)},
                "Lymphocytes":    {"type": "numeric", "unit": "%",        "ref_range": (20, 40)},
                "Monocytes":      {"type": "numeric", "unit": "%",        "ref_range": (2, 8)},
                "Eosinophils":    {"type": "numeric", "unit": "%",        "ref_range": (1, 4)},
                "Basophils":      {"type": "numeric", "unit": "%",        "ref_range": (0, 1)},
                "MCV":            {"type": "numeric", "unit": "fL",       "ref_range": (80, 100)},
                "MCH":            {"type": "numeric", "unit": "pg",       "ref_range": (27, 33)},
                "MCHC":           {"type": "numeric", "unit": "g/dL",     "ref_range": (32, 36)},
                "ESR":            {"type": "numeric", "unit": "mm/hr",    "ref_range": (0, 20)},
            },
            "LipidProfile": {
                "TotalCholesterol": {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 200)},
                "LDL":              {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 100)},
                "HDL":              {"type": "numeric", "unit": "mg/dL", "ref_range": (40, None)},
                "Triglycerides":    {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 150)},
                "VLDL":             {"type": "numeric", "unit": "mg/dL", "ref_range": (5, 40)},
            },
            "ThyroidPanel": {
                "TSH":  {"type": "numeric", "unit": "mIU/L",  "ref_range": (0.4, 4.0)},
                "T3":   {"type": "numeric", "unit": "ng/dL",  "ref_range": (80, 200)},
                "T4":   {"type": "numeric", "unit": "ug/dL",  "ref_range": (5.0, 12.0)},
                "FreeT3": {"type": "numeric", "unit": "pg/mL", "ref_range": (2.0, 4.4)},
                "FreeT4": {"type": "numeric", "unit": "ng/dL", "ref_range": (0.8, 1.8)},
            },
            "RenalPanel": {
                "Creatinine":  {"type": "numeric", "unit": "mg/dL",  "ref_range": (0.6, 1.2)},
                "BUN":         {"type": "numeric", "unit": "mg/dL",  "ref_range": (7, 20)},
                "UricAcid":    {"type": "numeric", "unit": "mg/dL",  "ref_range": (3.0, 7.0)},
            },
            "LiverPanel": {
                "ALT":            {"type": "numeric", "unit": "U/L",   "ref_range": (7, 56)},
                "AST":            {"type": "numeric", "unit": "U/L",   "ref_range": (10, 40)},
                "AlkalinePhosphatase": {"type": "numeric", "unit": "U/L", "ref_range": (44, 147)},
                "TotalBilirubin": {"type": "numeric", "unit": "mg/dL", "ref_range": (0.1, 1.2)},
                "Albumin":        {"type": "numeric", "unit": "g/dL",  "ref_range": (3.5, 5.5)},
            },
            "DiabetesPanel": {
                "FastingGlucose":  {"type": "numeric", "unit": "mg/dL", "ref_range": (70, 100)},
                "HbA1c":           {"type": "numeric", "unit": "%",     "ref_range": (4.0, 5.6)},
                "PostprandialGlucose": {"type": "numeric", "unit": "mg/dL", "ref_range": (70, 140)},
            },
            "CRP": {"type": "numeric", "unit": "mg/L", "ref_range": (0, 10)},
        },
        "RadiologyTests": {
            "XRay":  {"type": "text", "unit": None, "findings": True},
            "CT":    {"type": "text", "unit": None, "findings": True},
            "MRI":   {"type": "text", "unit": None, "findings": True},
            "ECG":   {"type": "text", "unit": None, "findings": True},
            "DEXA":  {"type": "text", "unit": None, "findings": True},
            "Ultrasound": {"type": "text", "unit": None, "findings": True},
        },
    }
}


# ──────────────────────────────────────────────────────────────────────
#  ALIAS MAP — maps common variations / abbreviations to canonical
#  ontology paths.  Key = lowercase alias, Value = ontology path tuple.
# ──────────────────────────────────────────────────────────────────────

ALIAS_MAP = {
    # Patient demographics
    "patient id":       ("MedicalReport", "PatientDemographics", "PatientID"),
    "patient name":     ("MedicalReport", "PatientDemographics", "PatientName"),
    "name":             ("MedicalReport", "PatientDemographics", "PatientName"),
    "age":              ("MedicalReport", "PatientDemographics", "Age"),
    "gender":           ("MedicalReport", "PatientDemographics", "Gender"),
    "sex":              ("MedicalReport", "PatientDemographics", "Gender"),
    "date":             ("MedicalReport", "PatientDemographics", "DateOfReport"),
    "date of report":   ("MedicalReport", "PatientDemographics", "DateOfReport"),
    "report date":      ("MedicalReport", "PatientDemographics", "DateOfReport"),

    # CBC
    "hemoglobin":       ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "hgb":              ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "hb":               ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "haemoglobin":      ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "hb (haemoglobin)": ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "haemoglobin (hb)": ("MedicalReport", "BloodTests", "CBC", "Hemoglobin"),
    "hematocrit":       ("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "hct":              ("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "pcv":              ("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "haematocrit (pcv)":("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "haematocrit":      ("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "pcv / haematocrit":("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "haematocrit / pcv":("MedicalReport", "BloodTests", "CBC", "Hematocrit"),
    "wbc":              ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "tlc":              ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "t.l.c.":           ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "total leucocyte count": ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "total wbc count":  ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "white blood cell":        ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "white blood cell count":  ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "white blood cells":       ("MedicalReport", "BloodTests", "CBC", "WBC"),
    "rbc":              ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "r.b.c.":           ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "r.b.c. count":     ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "rbc count":        ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "red blood cell":   ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "red blood cell count":    ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "red blood cells":         ("MedicalReport", "BloodTests", "CBC", "RBC"),
    "platelet":         ("MedicalReport", "BloodTests", "CBC", "PlateletCount"),
    "platelet count":   ("MedicalReport", "BloodTests", "CBC", "PlateletCount"),
    "platelets":        ("MedicalReport", "BloodTests", "CBC", "PlateletCount"),
    "neutrophils":      ("MedicalReport", "BloodTests", "CBC", "Neutrophils"),
    "neutrophil":       ("MedicalReport", "BloodTests", "CBC", "Neutrophils"),
    "lymphocytes":      ("MedicalReport", "BloodTests", "CBC", "Lymphocytes"),
    "lymphocyte":       ("MedicalReport", "BloodTests", "CBC", "Lymphocytes"),
    "monocytes":        ("MedicalReport", "BloodTests", "CBC", "Monocytes"),
    "monocyte":         ("MedicalReport", "BloodTests", "CBC", "Monocytes"),
    "eosinophils":      ("MedicalReport", "BloodTests", "CBC", "Eosinophils"),
    "eosinophil":       ("MedicalReport", "BloodTests", "CBC", "Eosinophils"),
    "basophils":        ("MedicalReport", "BloodTests", "CBC", "Basophils"),
    "basophil":         ("MedicalReport", "BloodTests", "CBC", "Basophils"),
    "mcv":              ("MedicalReport", "BloodTests", "CBC", "MCV"),
    "m.c.v.":           ("MedicalReport", "BloodTests", "CBC", "MCV"),
    "mean corpuscular volume":  ("MedicalReport", "BloodTests", "CBC", "MCV"),
    "mch":              ("MedicalReport", "BloodTests", "CBC", "MCH"),
    "m.c.h.":           ("MedicalReport", "BloodTests", "CBC", "MCH"),
    "mean corpuscular hemoglobin": ("MedicalReport", "BloodTests", "CBC", "MCH"),
    "mchc":             ("MedicalReport", "BloodTests", "CBC", "MCHC"),
    "m.c.h.c.":         ("MedicalReport", "BloodTests", "CBC", "MCHC"),
    "esr":              ("MedicalReport", "BloodTests", "CBC", "ESR"),
    "e.s.r.":           ("MedicalReport", "BloodTests", "CBC", "ESR"),
    "esr (westergren)": ("MedicalReport", "BloodTests", "CBC", "ESR"),
    "erythrocyte sedimentation rate": ("MedicalReport", "BloodTests", "CBC", "ESR"),

    # Lipid profile
    "total cholesterol":        ("MedicalReport", "BloodTests", "LipidProfile", "TotalCholesterol"),
    "cholesterol":              ("MedicalReport", "BloodTests", "LipidProfile", "TotalCholesterol"),
    "serum cholesterol":        ("MedicalReport", "BloodTests", "LipidProfile", "TotalCholesterol"),
    "ldl":                      ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
    "ldl cholesterol":          ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
    "ldl-cholesterol":          ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
    "low density lipoprotein":  ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
    "hdl":                      ("MedicalReport", "BloodTests", "LipidProfile", "HDL"),
    "hdl cholesterol":          ("MedicalReport", "BloodTests", "LipidProfile", "HDL"),
    "hdl-cholesterol":          ("MedicalReport", "BloodTests", "LipidProfile", "HDL"),
    "high density lipoprotein": ("MedicalReport", "BloodTests", "LipidProfile", "HDL"),
    "triglycerides":            ("MedicalReport", "BloodTests", "LipidProfile", "Triglycerides"),
    "triglyceride":             ("MedicalReport", "BloodTests", "LipidProfile", "Triglycerides"),
    "serum triglycerides":      ("MedicalReport", "BloodTests", "LipidProfile", "Triglycerides"),
    "vldl":                     ("MedicalReport", "BloodTests", "LipidProfile", "VLDL"),
    "vldl cholesterol":         ("MedicalReport", "BloodTests", "LipidProfile", "VLDL"),
    "vldl-cholesterol":         ("MedicalReport", "BloodTests", "LipidProfile", "VLDL"),

    # Thyroid
    "tsh":              ("MedicalReport", "BloodTests", "ThyroidPanel", "TSH"),
    "serum tsh":        ("MedicalReport", "BloodTests", "ThyroidPanel", "TSH"),
    "thyroid stimulating hormone": ("MedicalReport", "BloodTests", "ThyroidPanel", "TSH"),
    "t3":               ("MedicalReport", "BloodTests", "ThyroidPanel", "T3"),
    "serum t3":         ("MedicalReport", "BloodTests", "ThyroidPanel", "T3"),
    "serum t3 (total)": ("MedicalReport", "BloodTests", "ThyroidPanel", "T3"),
    "t4":               ("MedicalReport", "BloodTests", "ThyroidPanel", "T4"),
    "serum t4":         ("MedicalReport", "BloodTests", "ThyroidPanel", "T4"),
    "serum t4 (total)": ("MedicalReport", "BloodTests", "ThyroidPanel", "T4"),
    "free t3":          ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT3"),
    "free t3 (ft3)":    ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT3"),
    "ft3":              ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT3"),
    "free t4":          ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT4"),
    "free t4 (ft4)":    ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT4"),
    "ft4":              ("MedicalReport", "BloodTests", "ThyroidPanel", "FreeT4"),

    # Renal
    "creatinine":           ("MedicalReport", "BloodTests", "RenalPanel", "Creatinine"),
    "serum creatinine":     ("MedicalReport", "BloodTests", "RenalPanel", "Creatinine"),
    "bun":                  ("MedicalReport", "BloodTests", "RenalPanel", "BUN"),
    "blood urea nitrogen":  ("MedicalReport", "BloodTests", "RenalPanel", "BUN"),
    "blood urea nitrogen (bun)": ("MedicalReport", "BloodTests", "RenalPanel", "BUN"),
    "uric acid":            ("MedicalReport", "BloodTests", "RenalPanel", "UricAcid"),
    "serum uric acid":      ("MedicalReport", "BloodTests", "RenalPanel", "UricAcid"),

    # Liver
    "alt":              ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
    "sgpt":             ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
    "ast":              ("MedicalReport", "BloodTests", "LiverPanel", "AST"),
    "sgot":             ("MedicalReport", "BloodTests", "LiverPanel", "AST"),
    "alkaline phosphatase": ("MedicalReport", "BloodTests", "LiverPanel", "AlkalinePhosphatase"),
    "alp":              ("MedicalReport", "BloodTests", "LiverPanel", "AlkalinePhosphatase"),
    "total bilirubin":  ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "bilirubin":        ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "albumin":          ("MedicalReport", "BloodTests", "LiverPanel", "Albumin"),

    # Diabetes
    "fasting glucose":   ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
    "glucose":           ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
    "blood sugar":       ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
    "fasting blood sugar": ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
    "fbs":               ("MedicalReport", "BloodTests", "DiabetesPanel", "FastingGlucose"),
    "hba1c":             ("MedicalReport", "BloodTests", "DiabetesPanel", "HbA1c"),
    "glycated hemoglobin": ("MedicalReport", "BloodTests", "DiabetesPanel", "HbA1c"),
    "postprandial glucose": ("MedicalReport", "BloodTests", "DiabetesPanel", "PostprandialGlucose"),
    "pp glucose":        ("MedicalReport", "BloodTests", "DiabetesPanel", "PostprandialGlucose"),
    "ppbs":              ("MedicalReport", "BloodTests", "DiabetesPanel", "PostprandialGlucose"),

    # Inflammation
    "crp":               ("MedicalReport", "BloodTests", "CRP"),
    "c-reactive protein": ("MedicalReport", "BloodTests", "CRP"),
    "c reactive protein": ("MedicalReport", "BloodTests", "CRP"),

    # Radiology
    "x-ray":    ("MedicalReport", "RadiologyTests", "XRay"),
    "xray":     ("MedicalReport", "RadiologyTests", "XRay"),
    "x ray":    ("MedicalReport", "RadiologyTests", "XRay"),
    "ct":       ("MedicalReport", "RadiologyTests", "CT"),
    "ct scan":  ("MedicalReport", "RadiologyTests", "CT"),
    "cat scan": ("MedicalReport", "RadiologyTests", "CT"),
    "mri":      ("MedicalReport", "RadiologyTests", "MRI"),
    "ecg":      ("MedicalReport", "RadiologyTests", "ECG"),
    "ekg":      ("MedicalReport", "RadiologyTests", "ECG"),
    "electrocardiogram": ("MedicalReport", "RadiologyTests", "ECG"),
    "dexa":     ("MedicalReport", "RadiologyTests", "DEXA"),
    "dxa":      ("MedicalReport", "RadiologyTests", "DEXA"),
    "ultrasound": ("MedicalReport", "RadiologyTests", "Ultrasound"),
    "usg":      ("MedicalReport", "RadiologyTests", "Ultrasound"),
}


# ──────────────────────────────────────────────────────────────────────
#  HELPER FUNCTIONS
# ──────────────────────────────────────────────────────────────────────

def get_ontology_tree():
    """Return the full ontology tree."""
    return ONTOLOGY_TREE


def get_node(path_tuple):
    """
    Navigate to a node in the ontology tree given a path tuple.
    E.g. ("MedicalReport", "BloodTests", "CBC", "Hemoglobin")
    """
    node = ONTOLOGY_TREE
    for key in path_tuple:
        if isinstance(node, dict) and key in node:
            node = node[key]
        else:
            return None
    return node


def resolve_alias(term):
    """
    Given a term (case-insensitive), resolve it to the canonical
    ontology path.  Returns the path tuple or None.
    """
    return ALIAS_MAP.get(term.strip().lower())


def get_all_leaf_terms():
    """Return a flat list of all leaf term names in the ontology."""
    leaves = []
    def _walk(node, path):
        if isinstance(node, dict) and "type" in node:
            leaves.append(path[-1])
            return
        if isinstance(node, dict):
            for key, child in node.items():
                _walk(child, path + [key])
    _walk(ONTOLOGY_TREE, [])
    return leaves


def prune_ontology(found_terms):
    """
    Given a set of found ontology path tuples, return a pruned copy
    of the ontology tree that only contains the branches leading to
    those terms.

    Args:
        found_terms: list of ontology path tuples
                     e.g. [("MedicalReport","BloodTests","CBC","Hemoglobin"), ...]

    Returns:
        A pruned dict (same nested structure but only relevant branches).
    """
    pruned = {}
    for path in found_terms:
        node = pruned
        full_node = ONTOLOGY_TREE
        for i, key in enumerate(path):
            if isinstance(full_node, dict) and key in full_node:
                full_node = full_node[key]
            else:
                break
            if key not in node:
                # If this is the leaf (last element), copy the leaf metadata
                if i == len(path) - 1:
                    node[key] = dict(full_node) if isinstance(full_node, dict) else full_node
                else:
                    node[key] = {}
            node = node[key]
    return pruned


def get_aliases_for_path(path_tuple):
    """Return all aliases that map to a given ontology path."""
    return [alias for alias, p in ALIAS_MAP.items() if p == path_tuple]


def print_ontology_tree(node=None, indent=0, name=""):
    """Pretty-print the ontology tree."""
    if node is None:
        node = ONTOLOGY_TREE
        name = "Medical Ontology"
    prefix = "  " * indent
    if isinstance(node, dict) and "type" in node:
        # Leaf node
        unit = node.get("unit", "")
        print(f"{prefix}├── {name} [{unit or 'text'}]")
    elif isinstance(node, dict):
        print(f"{prefix}{'└── ' if indent > 0 else ''}{name}")
        for i, (key, child) in enumerate(node.items()):
            print_ontology_tree(child, indent + 1, key)


# ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  MEDICAL ONTOLOGY TREE")
    print("=" * 60)
    print_ontology_tree()
    print()
    print(f"Total leaf terms: {len(get_all_leaf_terms())}")
    print(f"Total aliases:    {len(ALIAS_MAP)}")
    print()
    # Demo: resolve some aliases
    for term in ["Hemoglobin", "HgB", "LDL", "TSH", "x-ray", "glucose"]:
        path = resolve_alias(term)
        print(f"  '{term}' -> {' > '.join(path) if path else '(not found)'}")
