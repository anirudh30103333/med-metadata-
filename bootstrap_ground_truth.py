import json
import os
from inference_pipeline import extract_metadata
from dom_generator import generate_dom_from_extraction, dom_to_xml_string
import xml.etree.ElementTree as ET

# List of 4 reports for XML ground truth
xml_reports = [
    "report_001_cbc_lipid.txt",
    "report_002_thyroid_cbc.txt",
    "report_003_renal_liver_diabetes.txt",
    "report_004_normal_checkup.txt",
]

# List of 10 reports for JSON ground truth labels
json_reports = [
    "report_001_cbc_lipid.txt",
    "report_002_thyroid_cbc.txt",
    "report_003_renal_liver_diabetes.txt",
    "report_004_normal_checkup.txt",
    "report_005_xray_cbc.txt",
    "report_006_realworld_cardiac.txt",
    "report_007_realworld_thyroid_female.txt",
    "spectrum_spe_suresh.txt",
    "medivision_lipid_suresh.txt",
    "16887.txt",
]

# Generate JSON Labels (10 files)
for report_name in json_reports:
    file_path = os.path.join("sample_reports", report_name)
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    extracted = extract_metadata(text, use_llm=False)
    # Remove diagnostics from ground truth
    if "_extraction_diagnostics" in extracted:
        del extracted["_extraction_diagnostics"]
    
    out_name = os.path.splitext(report_name)[0] + ".json"
    out_path = os.path.join("ground_truth_labels", out_name)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(extracted, f, indent=2)

# Generate XML DOMs (4 files)
for report_name in xml_reports:
    file_path = os.path.join("sample_reports", report_name)
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    extracted = extract_metadata(text, use_llm=False)
    if "_extraction_diagnostics" in extracted:
        del extracted["_extraction_diagnostics"]
        
    xml_root, _ = generate_dom_from_extraction(extracted)
    
    out_name = os.path.splitext(report_name)[0] + ".xml"
    out_path = os.path.join("ground_truth", out_name)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(dom_to_xml_string(xml_root))

print("Ground truth bootstrapped.")
