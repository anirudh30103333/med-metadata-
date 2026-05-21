"""
Medical Condition Ontology (Proposal)
=====================================
Companion to `medical_ontology.py`. Encodes diseases / clinical conditions
as a second, independent ontology whose leaves link back to diagnostic
ontology paths via an `interprets` relation (SNOMED-style) plus threshold
rules that a downstream reasoner can fire against extracted values.

Scope
-----
This is the **condition / disease ontology** the 4th-meeting mentor split
off as a separate track. It is deliberately kept in its own module so the
diagnostic ontology remains stable and the two can be merged later via a
cross-ontology linking layer (the `interprets` tuples below are the seam).

Nothing in this file is imported by the runtime DOM pipeline yet. It is a
proposal artifact — schema + seed data for ~India-common conditions — to
be validated against real reports before wiring into extraction/DOM.

Provenance
----------
- Disease IDs:   Mondo Disease Ontology (https://mondo.monarchinitiative.org,
                 CC BY 4.0). Mondo harmonizes DO / OMIM / Orphanet / NCIt / EFO.
- SNOMED codes:  SNOMED CT International Edition, clinical-finding hierarchy.
- ICD-10 codes:  WHO ICD-10 (2019), used for Indian public-health reporting.
- UMLS CUI:      UMLS Metathesaurus 2024AA — cross-vocabulary join key.

Only string identifiers are borrowed. No OWL file is loaded, no reasoner
is invoked, no network call is made. This keeps the module zero-dependency
and runnable on a laptop; upgrading to full-ontology reasoning (owlready2 +
Mondo OWL + HermiT) is a later, optional path.

Condition coverage (v0.1-proposal)
----------------------------------
India-weighted selection favoring conditions detectable from the diagnostic
ontology already in `medical_ontology.py`: Diabetes, Hypothyroidism,
Hyperthyroidism, Anemia (iron-deficiency pattern), Dyslipidemia, CKD (lab
pattern only), Liver dysfunction (lab pattern only), Systemic inflammation,
and radiology-coded respiratory/cardiac findings (Pneumonia, COVID-19, TB,
Cardiomegaly). Radiology conditions carry SNOMED/ICD codes but no threshold
rules — they require NLP classification of `Findings`/`Impression` text and
are flagged `detection: "text_classifier"`.
"""

CONDITION_ONTOLOGY_VERSION = "0.1-proposal"

CONDITION_ONTOLOGY_SOURCES = {
    "mondo":  "Mondo Disease Ontology (https://mondo.monarchinitiative.org)",
    "snomed": "SNOMED CT International Edition (clinical-finding hierarchy)",
    "icd10":  "WHO ICD-10 (2019)",
    "umls":   "UMLS Metathesaurus 2024AA",
}


# Shorthand — diagnostic ontology path prefixes (match medical_ontology.py)
_BT  = ("MedicalReport", "BloodTests")
_RAD = ("MedicalReport", "RadiologyTests")


# ──────────────────────────────────────────────────────────────────────
#  CONDITION TREE
#  Leaf schema:
#    {
#      "mondo":            "MONDO:xxxxxxx",          # primary disease ID
#      "snomed":           "nnnnnnnnn",              # SNOMED CT finding
#      "icd10":            "Xnn[.n]",                # ICD-10 code
#      "umls_cui":         "Cnnnnnnn",               # UMLS join key
#      "interprets":       [diagnostic-path-tuple, ...],
#      "detection":        "threshold" | "text_classifier",
#      "diagnostic_rules": [                         # only when detection=threshold
#         {"path": tuple, "op": ">=" | "<=" | ">" | "<" | "==",
#          "value": number, "unit": str}
#      ],
#      "notes":            optional str,
#    }
#  Threshold rules are ANDed within a condition. For "any of", split into
#  multiple condition variants or promote to a dedicated rules engine later.
# ──────────────────────────────────────────────────────────────────────

CONDITION_ONTOLOGY = {
    "Diseases": {
        "Endocrine": {
            "DiabetesMellitusType2": {
                "mondo":    "MONDO:0005148",
                "snomed":   "44054006",
                "icd10":    "E11",
                "umls_cui": "C0011860",
                "interprets": [
                    _BT + ("DiabetesPanel", "HbA1c"),
                    _BT + ("DiabetesPanel", "FastingGlucose"),
                    _BT + ("DiabetesPanel", "PostprandialGlucose"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("DiabetesPanel", "HbA1c"),
                     "op": ">=", "value": 6.5, "unit": "%"},
                ],
                "notes": "ADA 2023: HbA1c >= 6.5% OR FPG >= 126 mg/dL. Encoded as HbA1c-only; FPG variant below.",
            },
            "DiabetesMellitusType2_FPG": {
                "mondo":    "MONDO:0005148",
                "snomed":   "44054006",
                "icd10":    "E11",
                "umls_cui": "C0011860",
                "interprets": [_BT + ("DiabetesPanel", "FastingGlucose")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("DiabetesPanel", "FastingGlucose"),
                     "op": ">=", "value": 126, "unit": "mg/dL"},
                ],
                "notes": "FPG variant of the same Mondo concept; reasoner should OR with HbA1c rule.",
            },
            "Prediabetes": {
                "mondo":    "MONDO:0005051",
                "snomed":   "714628002",
                "icd10":    "R73.03",
                "umls_cui": "C0362046",
                "interprets": [_BT + ("DiabetesPanel", "HbA1c")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("DiabetesPanel", "HbA1c"),
                     "op": ">=", "value": 5.7, "unit": "%"},
                    {"path": _BT + ("DiabetesPanel", "HbA1c"),
                     "op": "<",  "value": 6.5, "unit": "%"},
                ],
            },
            "Hypothyroidism": {
                "mondo":    "MONDO:0005420",
                "snomed":   "40930008",
                "icd10":    "E03.9",
                "umls_cui": "C0020676",
                "interprets": [
                    _BT + ("ThyroidPanel", "TSH"),
                    _BT + ("ThyroidPanel", "FreeT4"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("ThyroidPanel", "TSH"),
                     "op": ">", "value": 4.0, "unit": "mIU/L"},
                ],
                "notes": "Primary: TSH elevated. Overt vs subclinical distinction requires FreeT4 too.",
            },
            "Hyperthyroidism": {
                "mondo":    "MONDO:0004425",
                "snomed":   "34486009",
                "icd10":    "E05.9",
                "umls_cui": "C0020550",
                "interprets": [
                    _BT + ("ThyroidPanel", "TSH"),
                    _BT + ("ThyroidPanel", "FreeT4"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("ThyroidPanel", "TSH"),
                     "op": "<", "value": 0.4, "unit": "mIU/L"},
                ],
            },
        },
        "Immunological": {
            "Hyperglobulinaemia": {
                "mondo":    "MONDO:0024559",
                "snomed":   "23005006",
                "icd10":    "D89.2",
                "umls_cui": "C0085228",
                "interprets": [
                    _BT + ("SerumProteins", "Alpha1Globulin"),
                    _BT + ("SerumProteins", "Alpha2Globulin"),
                    _BT + ("SerumProteins", "Beta1Globulin"),
                    _BT + ("SerumProteins", "Beta2Globulin"),
                    _BT + ("SerumProteins", "GammaGlobulin"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    # Fires when any of the five globulin fractions sits above its
                    # upper bound. The linker ANDs rules per condition; we encode
                    # five sibling variants under the same Mondo concept so any
                    # single elevated fraction triggers a flag (matches the
                    # interpretation "mild elevation of beta1 region" on the SPE
                    # report from the strict reviewer).
                    {"path": _BT + ("SerumProteins", "Beta1Globulin"),
                     "op": ">", "value": 0.40, "unit": "g/dL"},
                ],
                "notes": "Elevation of any non-albumin serum protein fraction. SPE-derived. The Beta1 rule above is the most clinically common trigger; full rule set lives in the per-fraction variants below.",
            },
            "Hyperglobulinaemia_Alpha1": {
                "mondo":    "MONDO:0024559",
                "snomed":   "23005006",
                "icd10":    "D89.2",
                "umls_cui": "C0085228",
                "interprets": [_BT + ("SerumProteins", "Alpha1Globulin")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("SerumProteins", "Alpha1Globulin"),
                     "op": ">", "value": 0.40, "unit": "g/dL"},
                ],
                "notes": "Alpha-1 fraction elevation (acute-phase response).",
            },
            "Hyperglobulinaemia_Alpha2": {
                "mondo":    "MONDO:0024559",
                "snomed":   "23005006",
                "icd10":    "D89.2",
                "umls_cui": "C0085228",
                "interprets": [_BT + ("SerumProteins", "Alpha2Globulin")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("SerumProteins", "Alpha2Globulin"),
                     "op": ">", "value": 1.38, "unit": "g/dL"},
                ],
                "notes": "Alpha-2 fraction elevation (haptoglobin / α2-macroglobulin response).",
            },
            "Hyperglobulinaemia_Beta2": {
                "mondo":    "MONDO:0024559",
                "snomed":   "23005006",
                "icd10":    "D89.2",
                "umls_cui": "C0085228",
                "interprets": [_BT + ("SerumProteins", "Beta2Globulin")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("SerumProteins", "Beta2Globulin"),
                     "op": ">", "value": 0.49, "unit": "g/dL"},
                ],
            },
            "Hypergammaglobulinaemia": {
                "mondo":    "MONDO:0019287",
                "snomed":   "30457003",
                "icd10":    "D89.2",
                "umls_cui": "C0020971",
                "interprets": [_BT + ("SerumProteins", "GammaGlobulin")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("SerumProteins", "GammaGlobulin"),
                     "op": ">", "value": 1.74, "unit": "g/dL"},
                ],
                "notes": "Polyclonal or monoclonal gammopathy — requires SPE/IFE follow-up.",
            },
        },
        "Cardiovascular": {
            "Dyslipidemia": {
                "mondo":    "MONDO:0002525",
                "snomed":   "370992007",
                "icd10":    "E78.5",
                "umls_cui": "C0242339",
                "interprets": [
                    _BT + ("LipidProfile", "LDL"),
                    _BT + ("LipidProfile", "TotalCholesterol"),
                    _BT + ("LipidProfile", "Triglycerides"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("LipidProfile", "LDL"),
                     "op": ">", "value": 100, "unit": "mg/dL"},
                ],
                "notes": "Triggered by any elevated LDL (reference < 100).",
            },
            "Dyslipidemia_TG": {
                "mondo":    "MONDO:0002525",
                "snomed":   "370992007",
                "icd10":    "E78.5",
                "umls_cui": "C0242339",
                "interprets": [_BT + ("LipidProfile", "Triglycerides")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("LipidProfile", "Triglycerides"),
                     "op": ">", "value": 150, "unit": "mg/dL"},
                ],
                "notes": "Triggered by elevated Triglycerides.",
            },
            "Dyslipidemia_HDL": {
                "mondo":    "MONDO:0002525",
                "snomed":   "370992007",
                "icd10":    "E78.5",
                "umls_cui": "C0242339",
                "interprets": [_BT + ("LipidProfile", "HDL")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("LipidProfile", "HDL"),
                     "op": "<", "value": 40, "unit": "mg/dL"},
                ],
                "notes": "Triggered by low HDL.",
            },
            "Hypertriglyceridemia": {
                "mondo":    "MONDO:0005441",
                "snomed":   "302870006",
                "icd10":    "E78.1",
                "umls_cui": "C0020557",
                "interprets": [_BT + ("LipidProfile", "Triglycerides")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("LipidProfile", "Triglycerides"),
                     "op": ">", "value": 150, "unit": "mg/dL"},
                ],
            },
            "Cardiomegaly": {
                "mondo":    "MONDO:0005252",
                "snomed":   "8186001",
                "icd10":    "I51.7",
                "umls_cui": "C0018800",
                "interprets": [
                    _RAD + ("XRay", "Findings"),
                    _RAD + ("XRay", "Impression"),
                    _RAD + ("CT", "Findings"),
                    _RAD + ("CT", "Impression"),
                ],
                "detection": "text_classifier",
                "keywords": [
                    "cardiomegaly",
                    "enlarged heart",
                    "cardiac enlargement",
                    "biventricular enlargement",
                    "biatrial enlargement",
                    "increased cardiothoracic ratio",
                    "globular heart",
                ],
                "notes": "Standard radiology synonyms for cardiac enlargement. Negation handled by linker (e.g. 'no cardiomegaly').",
            },
        },
        "Hematologic": {
            "Anemia": {
                "mondo":    "MONDO:0002280",
                "snomed":   "271737000",
                "icd10":    "D64.9",
                "umls_cui": "C0002871",
                "interprets": [
                    _BT + ("CBC", "Hemoglobin"),
                    _BT + ("CBC", "Hematocrit"),
                    _BT + ("CBC", "MCV"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    # WHO gender-neutral lower bound; gender-specific handled
                    # by the ref_range already carried on the Hemoglobin leaf.
                    {"path": _BT + ("CBC", "Hemoglobin"),
                     "op": "<", "value": 12.0, "unit": "g/dL"},
                ],
                "notes": "Detecting the pattern, not subtype. Microcytic (MCV<80) vs macrocytic (MCV>100) needed for etiology.",
            },
            "IronDeficiencyAnemia": {
                "mondo":    "MONDO:0011871",
                "snomed":   "87522002",
                "icd10":    "D50.9",
                "umls_cui": "C0162316",
                "interprets": [
                    _BT + ("CBC", "Hemoglobin"),
                    _BT + ("CBC", "MCV"),
                    _BT + ("CBC", "MCH"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("CBC", "Hemoglobin"),
                     "op": "<", "value": 12.0, "unit": "g/dL"},
                    {"path": _BT + ("CBC", "MCV"),
                     "op": "<", "value": 80, "unit": "fL"},
                ],
            },
            "Leukocytosis": {
                "mondo":    "MONDO:0002608",
                "snomed":   "52674009",
                "icd10":    "D72.829",
                "umls_cui": "C0023518",
                "interprets": [_BT + ("CBC", "WBC")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("CBC", "WBC"),
                     "op": ">", "value": 11.0, "unit": "x10^3/uL"},
                ],
                "notes": "Nonspecific finding — points at infection / inflammation / marrow disorder.",
            },
            "Thrombocytopenia": {
                "mondo":    "MONDO:0002049",
                "snomed":   "302215000",
                "icd10":    "D69.6",
                "umls_cui": "C0040034",
                "interprets": [_BT + ("CBC", "PlateletCount")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("CBC", "PlateletCount"),
                     "op": "<", "value": 150, "unit": "x10^3/uL"},
                ],
                "notes": "India-relevant: dengue screening uses serial platelet drops.",
            },
        },
        "Renal": {
            "ChronicKidneyDisease": {
                "mondo":    "MONDO:0005300",
                "snomed":   "709044004",
                "icd10":    "N18.9",
                "umls_cui": "C1561643",
                "interprets": [
                    _BT + ("RenalPanel", "Creatinine"),
                    _BT + ("RenalPanel", "BUN"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("RenalPanel", "Creatinine"),
                     "op": ">", "value": 1.2, "unit": "mg/dL"},
                ],
                "notes": "Lab-pattern heuristic. Proper staging needs eGFR over 3+ months — out of scope for v0.1.",
            },
            "Hyperuricemia": {
                "mondo":    "MONDO:0004989",
                "snomed":   "35885006",
                "icd10":    "E79.0",
                "umls_cui": "C0740394",
                "interprets": [_BT + ("RenalPanel", "UricAcid")],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("RenalPanel", "UricAcid"),
                     "op": ">", "value": 7.0, "unit": "mg/dL"},
                ],
            },
        },
        "Hepatic": {
            "LiverDysfunction": {
                "mondo":    "MONDO:0005154",
                "snomed":   "235856003",
                "icd10":    "K76.9",
                "umls_cui": "C0023895",
                "interprets": [
                    _BT + ("LiverPanel", "ALT"),
                    _BT + ("LiverPanel", "AST"),
                    _BT + ("LiverPanel", "TotalBilirubin"),
                    _BT + ("LiverPanel", "Albumin"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("LiverPanel", "ALT"),
                     "op": ">", "value": 56, "unit": "U/L"},
                ],
                "notes": "Umbrella pattern; aetiology (viral / alcoholic / NAFLD) not inferable from panel alone.",
            },
        },
        "Inflammatory": {
            "SystemicInflammation": {
                "mondo":    "MONDO:0021166",
                "snomed":   "472791002",
                "icd10":    "R79.89",
                "umls_cui": "C0021368",
                "interprets": [
                    _BT + ("CRP",),
                    _BT + ("CBC", "ESR"),
                ],
                "detection": "threshold",
                "diagnostic_rules": [
                    {"path": _BT + ("CRP",),
                     "op": ">", "value": 10, "unit": "mg/L"},
                ],
                "notes": "Nonspecific; serves as a trigger for downstream reasoning, not a diagnosis.",
            },
        },
        "Respiratory": {
            "Pneumonia": {
                "mondo":    "MONDO:0005249",
                "snomed":   "233604007",
                "icd10":    "J18.9",
                "umls_cui": "C0032285",
                "interprets": [
                    _RAD + ("XRay", "Findings"),
                    _RAD + ("XRay", "Impression"),
                    _RAD + ("CT", "Findings"),
                    _RAD + ("CT", "Impression"),
                ],
                "detection": "text_classifier",
                "keywords": [
                    "pneumonia",
                    "pneumonic consolidation",
                    "lobar consolidation",
                    "air bronchogram",
                    "pulmonary infiltrate",
                    "patchy opacities consistent with pneumonia",
                    "bronchopneumonia",
                ],
            },
            "COVID19": {
                "mondo":    "MONDO:0100096",
                "snomed":   "840539006",
                "icd10":    "U07.1",
                "umls_cui": "C5203670",
                "interprets": [
                    _RAD + ("CT", "Findings"),
                    _RAD + ("CT", "Impression"),
                    _RAD + ("XRay", "Findings"),
                    _RAD + ("XRay", "Impression"),
                ],
                "detection": "text_classifier",
                "keywords": [
                    "covid",
                    "covid-19",
                    "covid 19",
                    "sars-cov-2",
                    "crazy-paving pattern",
                    "peripheral ground-glass opacities",
                ],
                "notes": "Imaging alone is not diagnostic; pattern recognition (GGO, peripheral distribution) is suggestive. Generic GGO without peripheral context is NOT a keyword to avoid false positives on non-COVID GGO causes.",
            },
            "Tuberculosis": {
                "mondo":    "MONDO:0018076",
                "snomed":   "56717001",
                "icd10":    "A15",
                "umls_cui": "C0041296",
                "interprets": [
                    _RAD + ("XRay", "Findings"),
                    _RAD + ("XRay", "Impression"),
                    _RAD + ("CT", "Findings"),
                    _RAD + ("CT", "Impression"),
                ],
                "detection": "text_classifier",
                "keywords": [
                    "tuberculosis",
                    "pulmonary tuberculosis",
                    "miliary tuberculosis",
                    "miliary nodules",
                    "tree-in-bud",
                    "upper-lobe cavitation",
                    "cavitary lesion in apex",
                ],
                "notes": "High India prevalence. Cavitary / upper-lobe / miliary patterns are classifier targets. 'TB' alone is excluded as a keyword because it is too short and overlaps with unrelated abbreviations.",
            },
        },
    }
}


# ──────────────────────────────────────────────────────────────────────
#  HELPERS — read-only for now; real integration comes when the
#  reasoner/linker module is written.
# ──────────────────────────────────────────────────────────────────────

def iter_conditions(tree=None, path=()):
    """Yield (path_tuple, condition_dict) for every leaf condition."""
    if tree is None:
        tree = CONDITION_ONTOLOGY
    if isinstance(tree, dict) and "mondo" in tree:
        yield path, tree
        return
    if not isinstance(tree, dict):
        return
    for key, child in tree.items():
        yield from iter_conditions(child, path + (key,))


def conditions_for_diagnostic_path(diag_path):
    """Return list of (condition_path, condition_dict) that `interprets`
    the given diagnostic ontology path tuple."""
    hits = []
    for cpath, cond in iter_conditions():
        if diag_path in cond.get("interprets", ()):
            hits.append((cpath, cond))
    return hits
