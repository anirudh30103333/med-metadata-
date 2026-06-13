"""
OpenMDR Registry Server (port 8080)
===================================
A standalone Flask app providing the OpenMDR public registry interface.
Replaces the original Node.js + MongoDB + Elasticsearch microservices.
Reads directly from the openmdr_store.db SQLite database.
Always serves anonymized data.
"""

import os
from flask import Flask, render_template, request, abort
import json as _json
import xml.etree.ElementTree as _ET
from markupsafe import Markup

# Import from the main server module to reuse DB access
from openmdr_server import (
    list_all_records, read_record, search, get_record_count,
    get_abnormal_values, get_all_terms
)
from medical_conditions import iter_conditions
from dom_visualizer import render_svg
from anonymizer import anonymize_record, anonymize_results, anonymize_dom

app = Flask(__name__)

def _extract_conditions_from_xml(xml_str):
    conds = []
    if not xml_str:
        return conds
    try:
        root = _ET.fromstring(xml_str)
        
        # Strip namespaces to ensure .find() works correctly
        for el in root.iter():
            if isinstance(el.tag, str) and el.tag.startswith("{"):
                el.tag = el.tag.split("}", 1)[1]
                
        cond_el = root.find("Conditions")
        if cond_el is not None:
            for c in cond_el.findall("Condition"):
                conds.append({
                    "name": c.get("name"),
                    "mondo": c.get("mondo"),
                    "snomed": c.get("snomed")
                })
    except _ET.ParseError:
        pass
    return conds

def _stats():
    abn = len(get_abnormal_values())
    terms = len(get_all_terms())
    conds = sum(1 for _ in iter_conditions())
    recs = get_record_count()
    return {"records": recs, "terms": terms, "conditions": conds, "abnormals": abn}

@app.route('/')
def home():
    return render_template("registry/home.html", stats=_stats(), active="home")

@app.route('/browse')
def browse():
    records = list_all_records()
    all_abnormals = get_abnormal_values()
    abn_by_report = {}
    for a in all_abnormals:
        abn_by_report[a["report_id"]] = abn_by_report.get(a["report_id"], 0) + 1

    enriched = []
    for r in records:
        rec = read_record(r["report_id"])
        conds = _extract_conditions_from_xml((rec or {}).get("xml_content", ""))
        row = dict(r)
        row["abnormal_count"] = abn_by_report.get(r["report_id"], 0)
        row["condition_count"] = len(conds)
        enriched.append(row)
        
    enriched = anonymize_results(enriched)
    return render_template("registry/browse.html", reports=enriched, active="browse")

@app.route('/search')
def do_search():
    query = (request.args.get("q") or "").strip()
    term = request.args.get("term", "").strip()
    op = request.args.get("operator", "").strip()
    val = request.args.get("value", "").strip()
    gender = request.args.get("gender", "").strip()
    
    # Simple query parser: if 'q' is like "Hemoglobin < 13"
    if query and not term:
        import re
        match = re.match(r'^([a-zA-Z0-9_ \-]+?)\s*(<|<=|=|>=|>)\s*([0-9.]+)$', query)
        if match:
            term = match.group(1).strip()
            op = match.group(2)
            val = match.group(3)
        else:
            term = query # simple text search
            
    submitted = bool(term or gender)
    results = []
    if submitted:
        search_args = {}
        if term: search_args["term"] = term
        if op:   search_args["operator"] = op
        if val:
            try:    search_args["value"] = float(val)
            except ValueError: pass
        if gender: search_args["gender"] = gender
        results = search(**search_args)
        results = anonymize_results(results)
        
    return render_template(
        "registry/search.html",
        q_raw=query,
        q={"term": term, "operator": op or "<", "value": val, "gender": gender},
        submitted=submitted,
        results=results,
        active="search"
    )

@app.route('/report/<report_id>')
def report_detail(report_id):
    rec = read_record(report_id)
    if not rec:
        abort(404)
        
    rec = anonymize_record(dict(rec))
    
    extracted = {}
    if rec.get("json_content"):
        try:
            extracted = _json.loads(rec["json_content"])
        except (ValueError, TypeError):
            extracted = {}
            
    from anonymizer import anonymize_extraction_dict
    extracted = anonymize_extraction_dict(extracted, id_salt="default_salt")
            
    extracted_json = _json.dumps(extracted, indent=2, ensure_ascii=False)
    
    tree_svg = "<em>DOM not available.</em>"
    conditions = []
    if rec.get("xml_content"):
        try:
            dom_root = _ET.fromstring(rec["xml_content"])
            anonymize_dom(dom_root, id_salt="default_salt")
            for el in dom_root.iter():
                if isinstance(el.tag, str) and el.tag.startswith("{"):
                    el.tag = el.tag.split("}", 1)[1]
            tree_svg = render_svg(dom_root)
            conditions = _extract_conditions_from_xml(rec["xml_content"])
        except _ET.ParseError:
            pass

    return render_template(
        "registry/report.html",
        report=rec,
        extracted_json=extracted_json,
        tree_svg=Markup(tree_svg),
        conditions=conditions,
        active="browse"
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True, use_reloader=False)
