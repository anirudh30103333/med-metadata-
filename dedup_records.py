"""
One-shot dedup: collapses duplicate uploads of the same source report so the
dashboard gallery shows one representative card per unique patient + report
type, instead of many hash-suffixed copies of the same PDF.

How duplicates accumulate
-------------------------
Both the upload route in openmdr_server.py and the batch processor in main.py
append a six-character hash suffix to any report_id that already exists,
e.g. `medivision_lipid_suresh_4d92a9`. Re-uploading the same PDF for testing
during development, or processing the hash-suffixed sample_reports/ variants
(`report_002_thyroid_cbc_3d5381_fe44f8.txt`), therefore produces many
records that all describe the same underlying source.

What this script does
---------------------
1. Groups every row in metadata_records by (normalised patient_name,
   report_type). Names are case-folded and whitespace-collapsed so that
   "Mrs.JAYALAKSHMI" and "MRS. JAYALAKSHMI" group together.
2. Inside each group, keeps the record with the largest number of
   metadata_values rows (the richest extraction). Deletes the others.
3. Empty / None patient_name groups (typically extractions where the name
   field was missed entirely) collapse to a single representative.

Idempotent. Run it any time the gallery looks cluttered.
"""

import re
import sqlite3
import sys
from collections import defaultdict


DB_PATH = "openmdr_store.db"


def _normalise(name):
    """Case-fold and collapse whitespace so 'Mrs.JAYALAKSHMI' and
    'MRS. JAYALAKSHMI ' map to the same group key."""
    if not name:
        return ""
    return re.sub(r"\s+", " ", name).strip().casefold()


def main():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row

    rows = list(con.execute("""
        SELECT mr.id           AS record_pk,
               mr.report_id,
               mr.patient_name,
               mr.report_type,
               (SELECT COUNT(*) FROM metadata_values mv
                 WHERE mv.record_id = mr.id) AS value_count
          FROM metadata_records mr
    """))

    print(f"Before dedup: {len(rows)} records")

    # Group by (normalised name, report_type)
    groups = defaultdict(list)
    for r in rows:
        key = (_normalise(r["patient_name"]), r["report_type"] or "")
        groups[key].append(r)

    # Per group: sort by value_count desc, then by report_id (alphabetical) for
    # determinism, keep first, delete the rest.
    to_delete = []
    kept = []
    for key, group in groups.items():
        group.sort(key=lambda r: (-(r["value_count"] or 0), r["report_id"]))
        kept.append(group[0]["report_id"])
        for r in group[1:]:
            to_delete.append(r["report_id"])

    print(f"Will keep:   {len(kept)} representatives ({len(groups)} groups)")
    print(f"Will delete: {len(to_delete)} duplicates")
    print()

    # Per-group preview
    print("Groups (kept representative shown first):")
    for (name, rtype), group in sorted(groups.items(),
                                       key=lambda kv: -len(kv[1])):
        if len(group) <= 1:
            continue
        display = name or "<no name>"
        print(f"  {len(group):>2}x  [{rtype:<10}] {display}")
        for i, r in enumerate(group):
            mark = "KEEP " if i == 0 else "drop "
            print(f"        {mark} {r['report_id']} ({r['value_count']} values)")

    # Apply deletes — metadata_values is keyed by record_id (FK to
    # metadata_records.id), so resolve the integer PK first.
    for rid in to_delete:
        pk_row = con.execute(
            "SELECT id FROM metadata_records WHERE report_id = ?", (rid,)
        ).fetchone()
        if pk_row is None:
            continue
        record_pk = pk_row[0]
        con.execute("DELETE FROM metadata_values  WHERE record_id = ?", (record_pk,))
        con.execute("DELETE FROM metadata_records WHERE id        = ?", (record_pk,))
    con.commit()

    final = con.execute("SELECT COUNT(*) FROM metadata_records").fetchone()[0]
    print()
    print(f"After dedup:  {final} records")
    con.close()


if __name__ == "__main__":
    sys.exit(main())
