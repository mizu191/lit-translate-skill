#!/usr/bin/env python3
"""Assemble /app/output/result.json from bilingual segments and metadata.

Inputs (positional):
  case_id           : string copied from /input/case.json
  ALIGNED.json      : JSON list [{"id","source","target","evidence",...}]
  GLOSSARY.json     : JSON list [{"term","translation","first_location","note"}]
  STATUS            : success | partial | unable | refused
  [UNCERTAINTY.json]: JSON list of uncertainty items (optional)
  [CONTRACT.json]   : the case output_contract object (optional; extra fields merged)

Also writes /app/output/bilingual.md (human-readable aligned table).

Usage:
  python make_result.py CASE_ID ALIGNED.json GLOSSARY.json STATUS [UNCERTAINTY.json] [CONTRACT.json]
"""
import json
import os
import sys


def main():
    argv = sys.argv[1:]
    if len(argv) < 4:
        print("usage: python make_result.py CASE_ID ALIGNED.json GLOSSARY.json STATUS "
              "[UNCERTAINTY.json] [CONTRACT.json]", file=sys.stderr)
        sys.exit(2)

    case_id = argv[0]
    with open(argv[1], encoding="utf-8") as f:
        aligned = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        glossary = json.load(f)
    status = argv[3]

    uncertainty = []
    if len(argv) >= 5 and os.path.exists(argv[4]):
        with open(argv[4], encoding="utf-8") as f:
            uncertainty = json.load(f)

    contract = {}
    if len(argv) >= 6 and os.path.exists(argv[5]):
        with open(argv[5], encoding="utf-8") as f:
            contract = json.load(f)

    evidence = []
    for seg in aligned:
        ev = seg.get("evidence") or {"page": seg.get("page"), "block": seg.get("block")}
        evidence.append({"id": seg.get("id"), **ev})

    result = {
        "case_id": case_id,
        "status": status,
        "status_reason": "" if status == "success" else "see uncertainty",
        "result": aligned,
        "evidence": evidence,
        "uncertainty": uncertainty,
        "glossary": glossary,
        "change_log": [],
    }

    # merge output_contract fields (preserve the contract's own field names)
    if isinstance(contract, dict):
        for k, v in contract.items():
            result.setdefault(k, v if v is not None else None)

    out_dir = os.environ.get("OUT_DIR", "/app/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "result.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    # human-readable bilingual.md
    lines = ["# 双语对照翻译", "", f"case_id: {case_id}", f"status: {status}", ""]
    lines.append("| id | source | target | evidence |")
    lines.append("|---|---|---|---|")
    for seg in aligned:
        src = (seg.get("source") or "").replace("|", "\\|").replace("\n", " ")
        tgt = (seg.get("target") or "").replace("|", "\\|").replace("\n", " ")
        ev = seg.get("evidence") or {}
        evs = f"p{ev.get('page','?')}-{ev.get('block','?')}"
        lines.append(f"| {seg.get('id','?')} | {src} | {tgt} | {evs} |")
    with open(os.path.join(out_dir, "bilingual.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"wrote {out_path} with {len(aligned)} segments", file=sys.stderr)


if __name__ == "__main__":
    main()
