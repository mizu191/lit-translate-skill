#!/usr/bin/env python3
"""Verify a bilingual translation against its source.

Deterministic checks (recall-oriented; false positives are flagged for the
model, not treated as hard failures):
  - numbers: every number in source must appear in target, and vice versa.
  - citation markers: [n], [n,m], [n-m] must be preserved.
  - formulas: dollar-delimited / LaTeX-ish spans must be preserved.
  - negation & limit keywords present in source must be represented in target.
  - glossary: every locked term must map to exactly one translation across the
    whole document (more than one distinct translation => violation).

Input:
  aligned.json  : JSON list [{"id","source","target"}, ...]
  glossary.json : JSON list [{"term","translation"}, ...] (optional)
Output (stdout + written to OUTPUT.json):
  {"checks":[{"id","ok","issues":[...]}], "term_consistency":[...],
   "human_confirmation":[...], "summary":{"pass":n,"warn":m}}

Usage:
  python verify_translation.py ALIGNED.json [GLOSSARY.json] OUTPUT.json
"""
import json
import re
import sys

NUM = re.compile(r'-?\d+(?:[.,]\d+)*(?:[eE][+-]?\d+)?')
CITE = re.compile(r'\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]')
FORMULA = re.compile(r'\$[^$]*\$|\\[a-zA-Z]+(?:\{[^{}]*\})?')

# English negation/limit markers -> a required Chinese cue (at least one must appear)
NEG_CN = {
    'not': ('不', '未', '无', '非'),
    'no': ('不', '未', '无', '非'),
    'without': ('未', '没有', '无'),
    'unless': ('除非',),
    'neither': ('既不', '均不'),
    'nor': ('也不', '均不'),
    'only': ('仅', '只', '仅限'),
    'at most': ('至多', '最多', '不超过'),
    'at least': ('至少', '不少于'),
    'exclusively': ('仅', '专一', '独占'),
}
LIMIT_CN = {
    'all': ('所有', '全部', '均'),
    'each': ('每个', '每', '各'),
    'any': ('任何', '任一'),
    'some': ('一些', '部分', '某些'),
}


def normalize_num(s):
    return re.sub(r'[.,]', '', s).lower()


def find_numbers(text):
    return [m.group(0) for m in NUM.finditer(text or '')]


def find_cites(text):
    return [m.group(0) for m in CITE.finditer(text or '')]


def find_formulas(text):
    return [m.group(0) for m in FORMULA.finditer(text or '')]


def check_negation(src, tgt):
    src_l = (src or '').lower()
    issues = []
    for eng, cues in NEG_CN.items():
        if re.search(r'\b' + re.escape(eng) + r'\b', src_l):
            if not any(c in (tgt or '') for c in cues):
                issues.append(f"negation/limit '{eng}' missing in target")
    for eng, cues in LIMIT_CN.items():
        if re.search(r'\b' + re.escape(eng) + r'\b', src_l):
            if not any(c in (tgt or '') for c in cues):
                issues.append(f"quantifier '{eng}' may be dropped or altered")
    return issues


def main():
    if len(sys.argv) not in (3, 4):
        print("usage: python verify_translation.py ALIGNED.json [GLOSSARY.json] OUTPUT.json",
              file=sys.stderr)
        sys.exit(2)
    aligned_path = sys.argv[1]
    glossary_path = sys.argv[2] if len(sys.argv) == 4 else None
    output_path = sys.argv[-1]

    with open(aligned_path, encoding="utf-8") as f:
        aligned = json.load(f)
    if isinstance(aligned, dict):
        aligned = aligned.get("segments") or aligned.get("result") or []

    glossary = {}
    if glossary_path:
        with open(glossary_path, encoding="utf-8") as f:
            glist = json.load(f)
        for g in glist:
            if g.get("term") and g.get("translation"):
                glossary.setdefault(g["term"], g["translation"])

    checks = []
    human = []
    term_usage = {t: set() for t in glossary}

    for seg in aligned:
        src = seg.get("source") or seg.get("src") or ""
        tgt = seg.get("target") or seg.get("tgt") or seg.get("translation") or ""
        sid = seg.get("id", "?")
        issues = []

        src_nums = sorted(set(normalize_num(n) for n in find_numbers(src)))
        tgt_nums = sorted(set(normalize_num(n) for n in find_numbers(tgt)))
        missing = [n for n in src_nums if n not in tgt_nums]
        added = [n for n in tgt_nums if n not in src_nums]
        if missing or added:
            issues.append(f"number mismatch: missing={missing} added={added}")

        src_cites = find_cites(src)
        tgt_cites = find_cites(tgt)
        if src_cites and sorted(src_cites) != sorted(tgt_cites):
            issues.append(f"citation markers differ: src={src_cites} tgt={tgt_cites}")

        src_f = find_formulas(src)
        tgt_f = find_formulas(tgt)
        if src_f and sorted(src_f) != sorted(tgt_f):
            issues.append(f"formulas differ: src={src_f} tgt={tgt_f}")

        issues += check_negation(src, tgt)

        # term consistency
        src_l = (src or '').lower()
        for term, trans in glossary.items():
            if term.lower() in src_l and trans in (tgt or ''):
                term_usage[term].add(trans)

        if issues:
            checks.append({"id": sid, "ok": False, "issues": issues})
            human.append({"id": sid, "detail": "; ".join(issues)})
        else:
            checks.append({"id": sid, "ok": True, "issues": []})

    term_consistency = []
    for term, trans in glossary.items():
        used = term_usage[term]
        verdict = "ok" if len(used) <= 1 else "violation"
        term_consistency.append({
            "term": term,
            "locked_translation": glossary[term],
            "found_translations": sorted(used),
            "verdict": verdict,
        })
        if verdict == "violation":
            human.append({
                "id": f"glossary:{term}",
                "detail": f"term '{term}' rendered with multiple translations: {sorted(used)}",
            })

    summary = {"pass": sum(1 for c in checks if c["ok"]),
               "warn": sum(1 for c in checks if not c["ok"])}
    report = {
        "checks": checks,
        "term_consistency": term_consistency,
        "human_confirmation": human,
        "summary": summary,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"verification: {summary['pass']} ok, {summary['warn']} warn",
          file=sys.stderr)


if __name__ == "__main__":
    main()
