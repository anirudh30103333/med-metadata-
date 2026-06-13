import os
import xml.etree.ElementTree as ET
from inference_pipeline import extract_metadata
from dom_generator import generate_dom_from_extraction, dom_to_xml_string

def strip_ns(tag):
    if tag.startswith('{'):
        return tag.split('}', 1)[1]
    return tag

def elements_equal(e1, e2, path=""):
    """Recursively compare two XML elements."""
    t1 = strip_ns(e1.tag)
    t2 = strip_ns(e2.tag)
    if t1 != t2:
        return False, f"Tag mismatch at {path}: expected {t1}, got {t2}"
    
    current_path = f"{path}/{t1}" if path else t1

    def norm(s):
        if s is None:
            return ""
        return s.strip()

    if norm(e1.text) != norm(e2.text):
        return False, f"Text mismatch at {current_path}: expected '{norm(e1.text)}', got '{norm(e2.text)}'"
    
    if norm(e1.tail) != norm(e2.tail):
        return False, f"Tail mismatch at {current_path}: expected '{norm(e1.tail)}', got '{norm(e2.tail)}'"
    
    def norm_attr(attr):
        d = dict(attr)
        d.pop("generatedAt", None)
        d.pop("xmlns", None)
        return d

    if norm_attr(e1.attrib) != norm_attr(e2.attrib):
        return False, f"Attributes mismatch at {current_path}: expected {norm_attr(e1.attrib)}, got {norm_attr(e2.attrib)}"
    
    if len(e1) != len(e2):
        return False, f"Children count mismatch at {current_path}: expected {len(e1)}, got {len(e2)}"
    
    for c1, c2 in zip(e1, e2):
        eq, msg = elements_equal(c1, c2, current_path)
        if not eq:
            return False, msg
            
    return True, ""

def test_ground_truth():
    print("Running §5.1 Manual Ground-Truth Comparison...")
    
    reports = [
        "report_001_cbc_lipid.txt",
        "report_002_thyroid_cbc.txt",
        "report_003_renal_liver_diabetes.txt",
        "report_004_normal_checkup.txt",
    ]
    
    total = len(reports)
    passed = 0
    
    for report in reports:
        print(f"\nTesting {report}...")
        
        # 1. Load ground truth XML
        gt_path = os.path.join("ground_truth", os.path.splitext(report)[0] + ".xml")
        gt_tree = ET.parse(gt_path)
        gt_root = gt_tree.getroot()
        
        # 2. Run pipeline
        src_path = os.path.join("sample_reports", report)
        with open(src_path, "r", encoding="utf-8") as f:
            text = f.read()
            
        extracted = extract_metadata(text, use_llm=False)
        if "_extraction_diagnostics" in extracted:
            del extracted["_extraction_diagnostics"]
            
        gen_root, _ = generate_dom_from_extraction(extracted)
        
        # 3. Compare
        eq, msg = elements_equal(gt_root, gen_root)
        if eq:
            print(f"  [PASS] {report} DOM matches ground truth perfectly.")
            passed += 1
        else:
            print(f"  [FAIL] {report} DOM mismatch: {msg}")
            
    print(f"\nSummary: {passed}/{total} ground truth tests passed.")
    assert passed == total, "Ground truth tests failed!"

if __name__ == "__main__":
    test_ground_truth()
