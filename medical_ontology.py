"""
Medical Ontology Tree (Diagnostic)
==================================
Defines a hierarchical ontology of medical *diagnostic* tests — blood panels,
radiology modalities, and patient demographics. Used by the DOM generator to
map extracted values from reports to canonical terms.

Provenance
----------
- Blood-test leaf names and codes:  LOINC 2.78 (loinc.org), `LONG_COMMON_NAME`
  vocabulary. Each numeric leaf carries a `loinc` code.
- Radiology modality names and codes: SNOMED CT International Edition
  (procedure hierarchy, parent 71388002 "Procedure"). Each modality carries
  a `snomed` code.
- Reference ranges: generic adult ranges from Tietz Textbook of Clinical
  Chemistry and Molecular Diagnostics (6th ed., 2018). These are display
  defaults — production deployments should override with lab-specific ranges.
- Panel groupings (CBC, LipidProfile, ThyroidPanel, ...) are project-local
  containers, not LOINC panels. Panel-level LOINC codes are attached via
  `panel_loinc` where a direct LOINC panel exists.

Scope (per 4th-meeting plan)
----------------------------
This file is the **diagnostic ontology only**. The integration with a separate
**medical-condition / disease ontology** is owned by the other sub-team and
will be merged later. When that integrated ontology lands, this module's
`ONTOLOGY_TREE` will be extended (conditions attach below diagnostic leaves
via the integrated ontology's linking rules); `resolve_alias`, `get_node`,
and `prune_ontology` signatures will not change.

Invariants
----------
- Every leaf dict MUST have `type` ("numeric" or "text") and `unit`
  (explicit `None` allowed for text leaves and radiology findings).
- Numeric leaves SHOULD have `ref_range`: either a `(low, high)` tuple (with
  `None` meaning unbounded on that side) or a dict of gender -> (low, high).
- Numeric leaves SHOULD carry a `loinc` code (LOINC 2.78).
- Radiology leaves intentionally carry no `ref_range` — findings are free text.
- Radiology modality nodes SHOULD carry a `snomed` code (procedure concept).
"""

ONTOLOGY_VERSION = "0.1-diagnostic"  # bumped when ONTOLOGY_TREE changes
ONTOLOGY_SOURCES = {
    "loinc":  "LOINC 2.78 (https://loinc.org)",
    "snomed": "SNOMED CT International Edition (https://browser.ihtsdotools.org)",
    "ranges": "Tietz Textbook of Clinical Chemistry, 6th ed. (2018)",
}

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
                "_panel_loinc": "58410-2",
                "Hemoglobin":     {"type": "numeric", "unit": "g/dL",     "ref_range": {"male": (13.0, 17.0), "female": (12.0, 15.5)}, "loinc": "718-7"},
                "Hematocrit":     {"type": "numeric", "unit": "%",        "ref_range": (36.0, 54.0), "loinc": "4544-3"},
                "WBC":            {"type": "numeric", "unit": "x10^3/uL", "ref_range": (4.5, 11.0),  "loinc": "6690-2"},
                "RBC":            {"type": "numeric", "unit": "x10^6/uL", "ref_range": (4.0, 6.0),   "loinc": "789-8"},
                "PlateletCount":  {"type": "numeric", "unit": "x10^3/uL", "ref_range": (150, 400),   "loinc": "777-3"},
                "Neutrophils":    {"type": "numeric", "unit": "%",        "ref_range": (40, 70),     "loinc": "770-8"},
                "Lymphocytes":    {"type": "numeric", "unit": "%",        "ref_range": (20, 40),     "loinc": "736-9"},
                "Monocytes":      {"type": "numeric", "unit": "%",        "ref_range": (2, 8),       "loinc": "5905-5"},
                "Eosinophils":    {"type": "numeric", "unit": "%",        "ref_range": (1, 4),       "loinc": "713-8"},
                "Basophils":      {"type": "numeric", "unit": "%",        "ref_range": (0, 1),       "loinc": "706-2"},
                "MCV":            {"type": "numeric", "unit": "fL",       "ref_range": (80, 100),    "loinc": "787-2"},
                "MCH":            {"type": "numeric", "unit": "pg",       "ref_range": (27, 33),     "loinc": "785-6"},
                "MCHC":           {"type": "numeric", "unit": "g/dL",     "ref_range": (32, 36),     "loinc": "786-4"},
                "ESR":            {"type": "numeric", "unit": "mm/hr",    "ref_range": (0, 20),      "loinc": "4537-7"},
                "MPV":            {"type": "numeric", "unit": "fL",       "ref_range": (7.5, 11.5),  "loinc": "32623-1"},
                "PCT":            {"type": "numeric", "unit": "%",        "ref_range": (0.17, 0.35), "loinc": "51637-7"},
                "AbsoluteBasophilCount": {"type": "numeric", "unit": "x10^3/uL", "ref_range": (0.0, 0.1), "loinc": "704-7"},
                "NLR":            {"type": "numeric", "unit": None,       "ref_range": (1.0, 3.0),   "loinc": None},
            },
            "LipidProfile": {
                "_panel_loinc": "57698-3",
                "TotalCholesterol": {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 200),   "loinc": "2093-3"},
                "LDL":              {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 100),   "loinc": "13457-7"},
                "HDL":              {"type": "numeric", "unit": "mg/dL", "ref_range": (40, None), "loinc": "2085-9"},
                "Triglycerides":    {"type": "numeric", "unit": "mg/dL", "ref_range": (0, 150),   "loinc": "2571-8"},
                "VLDL":             {"type": "numeric", "unit": "mg/dL", "ref_range": (5, 40),    "loinc": "13458-5"},
            },
            "ThyroidPanel": {
                "_panel_loinc": "55204-1",
                "TSH":    {"type": "numeric", "unit": "mIU/L", "ref_range": (0.4, 4.0),  "loinc": "3016-3"},
                "T3":     {"type": "numeric", "unit": "ng/dL", "ref_range": (80, 200),   "loinc": "3053-6"},
                "T4":     {"type": "numeric", "unit": "ug/dL", "ref_range": (5.0, 12.0), "loinc": "3026-2"},
                "FreeT3": {"type": "numeric", "unit": "pg/mL", "ref_range": (2.0, 4.4),  "loinc": "3051-0"},
                "FreeT4": {"type": "numeric", "unit": "ng/dL", "ref_range": (0.8, 1.8),  "loinc": "3024-7"},
            },
            "RenalPanel": {
                "Creatinine":  {"type": "numeric", "unit": "mg/dL", "ref_range": (0.6, 1.2), "loinc": "2160-0"},
                "BUN":         {"type": "numeric", "unit": "mg/dL", "ref_range": (7, 20),    "loinc": "3094-0"},
                "UricAcid":    {"type": "numeric", "unit": "mg/dL", "ref_range": (3.0, 7.0), "loinc": "3084-1"},
            },
            "LiverPanel": {
                "_panel_loinc": "24325-3",
                "ALT":                 {"type": "numeric", "unit": "U/L",   "ref_range": (7, 56),     "loinc": "1742-6"},
                "AST":                 {"type": "numeric", "unit": "U/L",   "ref_range": (10, 40),    "loinc": "1920-8"},
                "AlkalinePhosphatase": {"type": "numeric", "unit": "U/L",   "ref_range": (44, 147),   "loinc": "6768-6"},
                "GGT":                 {"type": "numeric", "unit": "U/L",   "ref_range": (8, 61),     "loinc": "2324-2"},
                "TotalBilirubin":      {"type": "numeric", "unit": "mg/dL", "ref_range": (0.1, 1.2),  "loinc": "1975-2"},
                "DirectBilirubin":     {"type": "numeric", "unit": "mg/dL", "ref_range": (0.0, 0.3),  "loinc": "1968-7"},
                "IndirectBilirubin":   {"type": "numeric", "unit": "mg/dL", "ref_range": (0.1, 1.0),  "loinc": "1971-1"},
                "Albumin":             {"type": "numeric", "unit": "g/dL",  "ref_range": (3.5, 5.5),  "loinc": "1751-7"},
                "Globulin":            {"type": "numeric", "unit": "g/dL",  "ref_range": (2.0, 3.5),  "loinc": "2336-6"},
                "ASTALTRatio":         {"type": "numeric", "unit": None,    "ref_range": (0.0, 2.0),  "loinc": "16325-3"},
            },
            "DiabetesPanel": {
                "FastingGlucose":      {"type": "numeric", "unit": "mg/dL", "ref_range": (70, 100), "loinc": "1558-6"},
                "HbA1c":               {"type": "numeric", "unit": "%",     "ref_range": (4.0, 5.6),"loinc": "4548-4"},
                "PostprandialGlucose": {"type": "numeric", "unit": "mg/dL", "ref_range": (70, 140), "loinc": "1521-4"},
            },
            "SerumProteins": {
                "_panel_loinc": "13929-5",
                "TotalProtein":   {"type": "numeric", "unit": "g/dL", "ref_range": (6.4, 8.1),  "loinc": "2885-2"},
                "Alpha1Globulin": {"type": "numeric", "unit": "g/dL", "ref_range": (0.20, 0.40),"loinc": "2865-4"},
                "Alpha2Globulin": {"type": "numeric", "unit": "g/dL", "ref_range": (0.46, 1.38),"loinc": "2868-8"},
                "Beta1Globulin":  {"type": "numeric", "unit": "g/dL", "ref_range": (0.14, 0.40),"loinc": "2871-2"},
                "Beta2Globulin":  {"type": "numeric", "unit": "g/dL", "ref_range": (0.16, 0.49),"loinc": "2874-6"},
                "GammaGlobulin":  {"type": "numeric", "unit": "g/dL", "ref_range": (0.74, 1.74),"loinc": "2880-3"},
                "AGRatio":        {"type": "numeric", "unit": None,   "ref_range": (0.90, 2.00),"loinc": "1759-0"},
            },
            "LipidRatios": {
                "NonHDL":              {"type": "numeric", "unit": "mg/dL", "ref_range": (None, 130), "loinc": "43396-1"},
                "TriglycerideHDLRatio":{"type": "numeric", "unit": None,    "ref_range": (0, 3.75),   "loinc": "70204-3"},
                "HDLLDLRatio":         {"type": "numeric", "unit": None,    "ref_range": (0.40, None),"loinc": None},
                "LDLHDLRatio":         {"type": "numeric", "unit": None,    "ref_range": (None, 3.75),"loinc": "11054-4"},
                "CholesterolHDLRatio": {"type": "numeric", "unit": None,    "ref_range": (3.0, 5.0),  "loinc": "9830-1"},
            },
            "VitaminsHormones": {
                "VitaminB12":   {"type": "numeric", "unit": "pg/mL", "ref_range": (200, 900),  "loinc": "2132-9"},
                "VitaminD":     {"type": "numeric", "unit": "ng/mL", "ref_range": (30, 100),   "loinc": "1989-3"},
                "Testosterone": {"type": "numeric", "unit": "ng/dL",
                                 "ref_range": {"male": (280, 1100), "female": (15, 70)},       "loinc": "2986-8"},
            },
            "CRP": {"type": "numeric", "unit": "mg/L", "ref_range": (0, 10), "loinc": "1988-5"},
        },
        "UrineTests": {
            "Urinalysis": {
                "_panel_loinc": "24356-8",
                "UrineColour":       {"type": "text",    "unit": None,                                  "loinc": "5778-6"},
                "UrineAppearance":   {"type": "text",    "unit": None,                                  "loinc": "5767-9"},
                "UrinePH":           {"type": "numeric", "unit": None,    "ref_range": (4.5, 8.0),      "loinc": "5803-2"},
                "SpecificGravity":   {"type": "numeric", "unit": None,    "ref_range": (1.005, 1.030),  "loinc": "5811-5"},
                "UrineProtein":      {"type": "text",    "unit": None,                                  "loinc": "5804-0"},
                "UrineGlucose":      {"type": "text",    "unit": None,                                  "loinc": "5792-7"},
                "UrineKetones":      {"type": "text",    "unit": None,                                  "loinc": "5797-6"},
                "UrineBlood":        {"type": "text",    "unit": None,                                  "loinc": "5794-3"},
                "UrineLeukocytes":   {"type": "text",    "unit": None,                                  "loinc": "5799-2"},
                "UrineNitrite":      {"type": "text",    "unit": None,                                  "loinc": "5802-4"},
                "Urobilinogen":      {"type": "numeric", "unit": "mg/dL", "ref_range": (0.1, 1.0),      "loinc": "5818-0"},
                "UrineBilirubin":    {"type": "text",    "unit": None,                                  "loinc": "5770-3"},
            },
        },
        "RadiologyTests": {
            # Each modality is an internal node with Findings/Impression leaves,
            # so every DOM node is an ontology term (4th-meeting invariant).
            # SNOMED codes on the modality node point at the procedure concept.
            "XRay":       {"_snomed": "363680008", "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
            "CT":         {"_snomed": "77477000",  "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
            "MRI":        {"_snomed": "113091000", "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
            "ECG":        {"_snomed": "29303009",  "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
            "DEXA":       {"_snomed": "312681000", "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
            "Ultrasound": {"_snomed": "16310003",  "Findings": {"type": "text", "unit": None}, "Impression": {"type": "text", "unit": None}},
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
    "mpv":              ("MedicalReport", "BloodTests", "CBC", "MPV"),
    "m.p.v.":           ("MedicalReport", "BloodTests", "CBC", "MPV"),
    "mean platelet volume": ("MedicalReport", "BloodTests", "CBC", "MPV"),
    "pct":              ("MedicalReport", "BloodTests", "CBC", "PCT"),
    "plateletcrit":     ("MedicalReport", "BloodTests", "CBC", "PCT"),
    "platelet hematocrit":  ("MedicalReport", "BloodTests", "CBC", "PCT"),
    "platelet haematocrit": ("MedicalReport", "BloodTests", "CBC", "PCT"),
    "abc":              ("MedicalReport", "BloodTests", "CBC", "AbsoluteBasophilCount"),
    "absolute basophil count": ("MedicalReport", "BloodTests", "CBC", "AbsoluteBasophilCount"),
    "nlr":              ("MedicalReport", "BloodTests", "CBC", "NLR"),
    "neutrophil lymphocyte ratio":  ("MedicalReport", "BloodTests", "CBC", "NLR"),
    "neutrophil-lymphocyte ratio":  ("MedicalReport", "BloodTests", "CBC", "NLR"),
    "neutrophil to lymphocyte ratio": ("MedicalReport", "BloodTests", "CBC", "NLR"),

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
    "alanine transaminase":   ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
    "alanine aminotransferase": ("MedicalReport", "BloodTests", "LiverPanel", "ALT"),
    "ast":              ("MedicalReport", "BloodTests", "LiverPanel", "AST"),
    "sgot":             ("MedicalReport", "BloodTests", "LiverPanel", "AST"),
    "aspartate aminotransferase": ("MedicalReport", "BloodTests", "LiverPanel", "AST"),
    "alkaline phosphatase": ("MedicalReport", "BloodTests", "LiverPanel", "AlkalinePhosphatase"),
    "alp":              ("MedicalReport", "BloodTests", "LiverPanel", "AlkalinePhosphatase"),
    "ggt":              ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "g.g.t.":           ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "gamma glutamyl transferase":     ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "gamma-glutamyl transferase":     ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "gamma glutamyl transpeptidase":  ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "gamma-glutamyl transpeptidase":  ("MedicalReport", "BloodTests", "LiverPanel", "GGT"),
    "total bilirubin":  ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "bilirubin":        ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "bilirubin total":  ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "bilirubin, total": ("MedicalReport", "BloodTests", "LiverPanel", "TotalBilirubin"),
    "direct bilirubin": ("MedicalReport", "BloodTests", "LiverPanel", "DirectBilirubin"),
    "bilirubin direct": ("MedicalReport", "BloodTests", "LiverPanel", "DirectBilirubin"),
    "bilirubin, direct": ("MedicalReport", "BloodTests", "LiverPanel", "DirectBilirubin"),
    "conjugated bilirubin": ("MedicalReport", "BloodTests", "LiverPanel", "DirectBilirubin"),
    "indirect bilirubin": ("MedicalReport", "BloodTests", "LiverPanel", "IndirectBilirubin"),
    "bilirubin indirect": ("MedicalReport", "BloodTests", "LiverPanel", "IndirectBilirubin"),
    "bilirubin, indirect": ("MedicalReport", "BloodTests", "LiverPanel", "IndirectBilirubin"),
    "unconjugated bilirubin": ("MedicalReport", "BloodTests", "LiverPanel", "IndirectBilirubin"),
    "albumin":          ("MedicalReport", "BloodTests", "LiverPanel", "Albumin"),
    "globulin":         ("MedicalReport", "BloodTests", "LiverPanel", "Globulin"),
    "serum globulin":   ("MedicalReport", "BloodTests", "LiverPanel", "Globulin"),
    "ast/alt ratio":    ("MedicalReport", "BloodTests", "LiverPanel", "ASTALTRatio"),
    "ast / alt ratio":  ("MedicalReport", "BloodTests", "LiverPanel", "ASTALTRatio"),
    "sgot/sgpt ratio":  ("MedicalReport", "BloodTests", "LiverPanel", "ASTALTRatio"),
    "de ritis ratio":   ("MedicalReport", "BloodTests", "LiverPanel", "ASTALTRatio"),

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

    # Serum proteins (SPE — Serum Protein Electrophoresis)
    "total protein":     ("MedicalReport", "BloodTests", "SerumProteins", "TotalProtein"),
    "protein, total":    ("MedicalReport", "BloodTests", "SerumProteins", "TotalProtein"),
    "protein total":     ("MedicalReport", "BloodTests", "SerumProteins", "TotalProtein"),
    "serum protein":     ("MedicalReport", "BloodTests", "SerumProteins", "TotalProtein"),
    "alpha 1 globulin":  ("MedicalReport", "BloodTests", "SerumProteins", "Alpha1Globulin"),
    "alpha1 globulin":   ("MedicalReport", "BloodTests", "SerumProteins", "Alpha1Globulin"),
    "α1 globulin":       ("MedicalReport", "BloodTests", "SerumProteins", "Alpha1Globulin"),
    "alpha 2 globulin":  ("MedicalReport", "BloodTests", "SerumProteins", "Alpha2Globulin"),
    "alpha2 globulin":   ("MedicalReport", "BloodTests", "SerumProteins", "Alpha2Globulin"),
    "α2 globulin":       ("MedicalReport", "BloodTests", "SerumProteins", "Alpha2Globulin"),
    "beta 1 globulin":   ("MedicalReport", "BloodTests", "SerumProteins", "Beta1Globulin"),
    "beta1 globulin":    ("MedicalReport", "BloodTests", "SerumProteins", "Beta1Globulin"),
    "β1 globulin":       ("MedicalReport", "BloodTests", "SerumProteins", "Beta1Globulin"),
    "beta 2 globulin":   ("MedicalReport", "BloodTests", "SerumProteins", "Beta2Globulin"),
    "beta2 globulin":    ("MedicalReport", "BloodTests", "SerumProteins", "Beta2Globulin"),
    "β2 globulin":       ("MedicalReport", "BloodTests", "SerumProteins", "Beta2Globulin"),
    "gamma globulin":    ("MedicalReport", "BloodTests", "SerumProteins", "GammaGlobulin"),
    "γ globulin":        ("MedicalReport", "BloodTests", "SerumProteins", "GammaGlobulin"),
    "a : g ratio":       ("MedicalReport", "BloodTests", "SerumProteins", "AGRatio"),
    "a:g ratio":         ("MedicalReport", "BloodTests", "SerumProteins", "AGRatio"),
    "a/g ratio":         ("MedicalReport", "BloodTests", "SerumProteins", "AGRatio"),
    "albumin/globulin ratio": ("MedicalReport", "BloodTests", "SerumProteins", "AGRatio"),

    # Lipid ratios (often present in modern lipid panels)
    "non-hdl":                    ("MedicalReport", "BloodTests", "LipidRatios", "NonHDL"),
    "non-hdl cholesterol":        ("MedicalReport", "BloodTests", "LipidRatios", "NonHDL"),
    "non-high density lipoprotein": ("MedicalReport", "BloodTests", "LipidRatios", "NonHDL"),
    "non-high density lipoprotein (non-hdl)": ("MedicalReport", "BloodTests", "LipidRatios", "NonHDL"),
    "triglyceride/hdl ratio":     ("MedicalReport", "BloodTests", "LipidRatios", "TriglycerideHDLRatio"),
    "triglyceride / hdl ratio":   ("MedicalReport", "BloodTests", "LipidRatios", "TriglycerideHDLRatio"),
    "tg/hdl":                     ("MedicalReport", "BloodTests", "LipidRatios", "TriglycerideHDLRatio"),
    "tg/hdl ratio":               ("MedicalReport", "BloodTests", "LipidRatios", "TriglycerideHDLRatio"),
    "hdl/ldl ratio":              ("MedicalReport", "BloodTests", "LipidRatios", "HDLLDLRatio"),
    "hdl / ldl ratio":            ("MedicalReport", "BloodTests", "LipidRatios", "HDLLDLRatio"),
    "ldl/hdl ratio":              ("MedicalReport", "BloodTests", "LipidRatios", "LDLHDLRatio"),
    "ldl / hdl ratio":            ("MedicalReport", "BloodTests", "LipidRatios", "LDLHDLRatio"),
    "cholesterol : hdl ratio":    ("MedicalReport", "BloodTests", "LipidRatios", "CholesterolHDLRatio"),
    "cholesterol:hdl ratio":      ("MedicalReport", "BloodTests", "LipidRatios", "CholesterolHDLRatio"),
    "cholesterol/hdl ratio":      ("MedicalReport", "BloodTests", "LipidRatios", "CholesterolHDLRatio"),
    "total/hdl":                  ("MedicalReport", "BloodTests", "LipidRatios", "CholesterolHDLRatio"),

    # Vitamins & hormones
    "vitamin b12":      ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminB12"),
    "vitamin b-12":     ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminB12"),
    "b12":              ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminB12"),
    "cyanocobalamin":   ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminB12"),
    "vitamin b12 (cyanocobalamin)": ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminB12"),
    "vitamin d":        ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "vitamin d (25-hydroxy)": ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "vitamin d3":       ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "25-hydroxy vitamin d": ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "25 hydroxy vitamin d": ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "25-hydroxyvitamin d":  ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "25-oh vitamin d":  ("MedicalReport", "BloodTests", "VitaminsHormones", "VitaminD"),
    "testosterone":     ("MedicalReport", "BloodTests", "VitaminsHormones", "Testosterone"),
    "total testosterone": ("MedicalReport", "BloodTests", "VitaminsHormones", "Testosterone"),
    "serum testosterone": ("MedicalReport", "BloodTests", "VitaminsHormones", "Testosterone"),

    # Verbose lipid-panel names (real PDFs often spell these out in full)
    "cholesterol, total":         ("MedicalReport", "BloodTests", "LipidProfile", "TotalCholesterol"),
    "high-density lipoprotein (hdl) cholesterol": ("MedicalReport", "BloodTests", "LipidProfile", "HDL"),
    "low-density lipoprotein (ldl) cholesterol":  ("MedicalReport", "BloodTests", "LipidProfile", "LDL"),
    "very low-density lipoprotein (vldl) cholesterol": ("MedicalReport", "BloodTests", "LipidProfile", "VLDL"),
    "non-high density lipoprotein (non-hdl) cholesterol": ("MedicalReport", "BloodTests", "LipidRatios", "NonHDL"),
    "cholesterol / high-density lipoprotein (hdl) ratio": ("MedicalReport", "BloodTests", "LipidRatios", "CholesterolHDLRatio"),
    "low-density lipoprotein / high-density lipoprotein (ldl/hdl) ratio": ("MedicalReport", "BloodTests", "LipidRatios", "LDLHDLRatio"),
    "high-density lipoprotein / low-density lipoprotein (hdl/ldl) ratio": ("MedicalReport", "BloodTests", "LipidRatios", "HDLLDLRatio"),

    # Urinalysis
    "urine colour":     ("MedicalReport", "UrineTests", "Urinalysis", "UrineColour"),
    "urine color":      ("MedicalReport", "UrineTests", "Urinalysis", "UrineColour"),
    "colour":           ("MedicalReport", "UrineTests", "Urinalysis", "UrineColour"),
    "appearance":       ("MedicalReport", "UrineTests", "Urinalysis", "UrineAppearance"),
    "urine appearance": ("MedicalReport", "UrineTests", "Urinalysis", "UrineAppearance"),
    "ph":               ("MedicalReport", "UrineTests", "Urinalysis", "UrinePH"),
    "urine ph":         ("MedicalReport", "UrineTests", "Urinalysis", "UrinePH"),
    "specific gravity": ("MedicalReport", "UrineTests", "Urinalysis", "SpecificGravity"),
    "urine protein":    ("MedicalReport", "UrineTests", "Urinalysis", "UrineProtein"),
    "urine glucose":    ("MedicalReport", "UrineTests", "Urinalysis", "UrineGlucose"),
    "ketones":          ("MedicalReport", "UrineTests", "Urinalysis", "UrineKetones"),
    "urine ketones":    ("MedicalReport", "UrineTests", "Urinalysis", "UrineKetones"),
    "urine blood":      ("MedicalReport", "UrineTests", "Urinalysis", "UrineBlood"),
    "blood (urine)":    ("MedicalReport", "UrineTests", "Urinalysis", "UrineBlood"),
    "leukocytes":       ("MedicalReport", "UrineTests", "Urinalysis", "UrineLeukocytes"),
    "leucocytes":       ("MedicalReport", "UrineTests", "Urinalysis", "UrineLeukocytes"),
    "pus cells":        ("MedicalReport", "UrineTests", "Urinalysis", "UrineLeukocytes"),
    "nitrite":          ("MedicalReport", "UrineTests", "Urinalysis", "UrineNitrite"),
    "nitrites":         ("MedicalReport", "UrineTests", "Urinalysis", "UrineNitrite"),
    "urobilinogen":     ("MedicalReport", "UrineTests", "Urinalysis", "Urobilinogen"),
    "urine bilirubin":  ("MedicalReport", "UrineTests", "Urinalysis", "UrineBilirubin"),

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


def _iter_children(node):
    """Yield (key, child) for real ontology children, skipping metadata keys
    like `_panel_loinc`, `_snomed`, etc., which decorate internal nodes but
    are not themselves ontology terms."""
    if not isinstance(node, dict):
        return
    for key, child in node.items():
        if isinstance(key, str) and key.startswith("_"):
            continue
        yield key, child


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
        for key, child in _iter_children(node):
            _walk(child, path + [key])
    _walk(ONTOLOGY_TREE, [])
    return leaves


def get_all_leaf_paths():
    """Return every ontology leaf as a full path tuple (ontology order)."""
    paths = []
    def _walk(node, path):
        if isinstance(node, dict) and "type" in node:
            paths.append(tuple(path))
            return
        for key, child in _iter_children(node):
            _walk(child, path + [key])
    _walk(ONTOLOGY_TREE, [])
    return paths


def prune_ontology(found_terms):
    """
    Return a pruned copy of ONTOLOGY_TREE containing exactly the branches
    leading to `found_terms`. Child order in the pruned tree follows the
    ontology's own declaration order, NOT the caller's insertion order —
    this guarantees the DOM is a true structural subtree of the ontology
    regardless of extraction ordering.
    """
    wanted = {tuple(p) for p in found_terms}

    def _walk(node, path):
        # Leaf in the ontology
        if isinstance(node, dict) and "type" in node:
            return dict(node) if path in wanted else None

        if not isinstance(node, dict):
            return None

        out = {}
        for key, child in _iter_children(node):  # ontology order, skip meta
            child_path = path + (key,)
            # Keep a node if it is a wanted path, or any descendant is wanted
            if child_path in wanted and not (isinstance(child, dict) and "type" not in child):
                out[key] = dict(child) if isinstance(child, dict) else child
                continue
            if child_path in wanted or any(w[:len(child_path)] == child_path for w in wanted):
                sub = _walk(child, child_path)
                if sub is not None:
                    out[key] = sub
        return out if out else None

    pruned = {}
    for top_key, top_node in ONTOLOGY_TREE.items():
        sub = _walk(top_node, (top_key,))
        if sub is not None:
            pruned[top_key] = sub
    return pruned


def get_aliases_for_path(path_tuple):
    """Return all aliases that map to a given ontology path."""
    return [alias for alias, p in ALIAS_MAP.items() if p == path_tuple]


def print_ontology_tree(node=None, indent=0, name=""):
    """Pretty-print the ontology tree. ASCII-only for cross-platform consoles."""
    if node is None:
        node = ONTOLOGY_TREE
        name = "Medical Ontology"
    prefix = "  " * indent
    if isinstance(node, dict) and "type" in node:
        unit = node.get("unit", "")
        print(f"{prefix}|-- {name} [{unit or 'text'}]")
    elif isinstance(node, dict):
        print(f"{prefix}{'`-- ' if indent > 0 else ''}{name}")
        for key, child in _iter_children(node):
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
