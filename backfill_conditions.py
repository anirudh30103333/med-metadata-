"""
One-shot backfill: re-run the condition linker against every stored record.

Why this exists
---------------
The Flask server's long-running Python process caches `condition_linker`
in `sys.modules` at startup. After the v0.2 text-classifier extension
was added to `condition_linker.py`, any record stored while the OLD
server process was still running has stored XML with no `<Conditions>`
block (or with only the old threshold conditions). This script runs in
a fresh Python process — so it picks up the latest `condition_linker`
— walks every record in `metadata_records`, re-parses the stored XML
into a DOM, re-evaluates conditions, and writes the updated XML back to
both the database and the on-disk `output/xml` / `output/json` mirrors.

Run it any time the condition ontology or linker logic changes:

    python backfill_conditions.py

Idempotent: re-running on already-conditioned XML produces the same
result because `attach_conditions` drops any pre-existing `<Conditions>`
child before adding the fresh one.
"""

import json
import os
import sqlite3
import sys
import xml.etree.ElementTree as ET

from condition_linker import evaluate_conditions, attach_conditions


DB_PATH       = os.path.join(os.path.dirname(__file__), "openmdr_store.db")
OUT_XML_DIR   = os.path.join(os.path.dirname(__file__), "output", "xml")
OUT_JSON_DIR  = os.path.join(os.path.dirname(__file__), "output", "json")


def _strip_namespace(xml_str):
    """Remove the default xmlns so ElementTree round-trips cleanly without
    `ns0:` prefix pollution on every tag."""
    return xml_str.replace(
        ' xmlns="http://openmdr.org/medical/metadata"', ""
    )


def _restore_namespace(xml_str):
    """Re-add the default xmlns on the root <MedicalReport> tag so the
    stored XML is schema-compliant after we serialize it back out."""
    return xml_str.replace(
        "<MedicalReport ",
        '<MedicalReport xmlns="http://openmdr.org/medical/metadata" ',
        1,
    )


def reprocess_one(report_id, xml_content):
    """Return (new_xml_str, n_threshold, n_text_classifier).

    Raises on parse failure so the caller can log and skip the record.
    """
    stripped = _strip_namespace(xml_content)
    root = ET.fromstring(stripped)

    matches = evaluate_conditions(root)
    attach_conditions(root, matches)

    new_xml = ET.tostring(root, encoding="unicode", xml_declaration=True)
    new_xml = _restore_namespace(new_xml)

    n_thresh = sum(1 for m in matches if m.get("detection") == "threshold")
    n_text   = sum(1 for m in matches if m.get("detection") == "text_classifier")
    return new_xml, n_thresh, n_text


def main():
    if not os.path.isfile(DB_PATH):
        print(f"ERROR: database not found at {DB_PATH}", file=sys.stderr)
        return 1

    os.makedirs(OUT_XML_DIR,  exist_ok=True)
    os.makedirs(OUT_JSON_DIR, exist_ok=True)

    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    rows = list(con.execute(
        "SELECT report_id, xml_content, json_content FROM metadata_records "
        "ORDER BY report_id"
    ))
    print(f"Backfilling conditions across {len(rows)} record(s)...\n")

    total_t = 0
    total_x = 0
    changed = 0
    failed  = 0

    for r in rows:
        rid = r["report_id"]
        xml_in = r["xml_content"] or ""
        if not xml_in.strip():
            print(f"  [skip ] {rid:<50}  empty XML")
            continue
        try:
            new_xml, n_t, n_x = reprocess_one(rid, xml_in)
        except ET.ParseError as exc:
            print(f"  [FAIL ] {rid:<50}  parse error: {exc}")
            failed += 1
            continue

        if new_xml != xml_in:
            con.execute(
                "UPDATE metadata_records SET xml_content = ? WHERE report_id = ?",
                (new_xml, rid),
            )
            changed += 1

            # Mirror to disk so the dashboard's iframe / download links
            # stay consistent with the DB.
            try:
                with open(os.path.join(OUT_XML_DIR, f"{rid}.xml"),
                          "w", encoding="utf-8") as fp:
                    fp.write(new_xml)
            except OSError as exc:
                print(f"           (warning: could not write XML mirror: {exc})")

        total_t += n_t
        total_x += n_x
        flag = f"  <- TEXT_CLASSIFIER x {n_x}" if n_x else ""
        print(f"  [ ok  ] {rid:<50}  threshold={n_t}  text={n_x}{flag}")

    con.commit()
    con.close()

    print()
    print(f"Done. {changed} record(s) updated, {failed} failed.")
    print(f"      Threshold conditions fired across all records: {total_t}")
    print(f"      Text-classifier conditions fired across all records: {total_x}")

    if changed:
        print()
        print("Refresh the dashboard report pages to see the new Conditions tab.")
        print("(No need to restart the server — it reads stored XML on each page render.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
