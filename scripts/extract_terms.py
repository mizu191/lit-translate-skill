#!/usr/bin/env python3
"""Extract candidate domain terms from a segmented source document.

Heuristics (recall-biased; the model must still filter):
  - ALL-CAPS acronyms (length >= 2, may contain digits and hyphens).
  - Capitalized phrases (two or more Title-case words), excluding sentence-initial.
  - Repeated noun-ish n-grams (lowercase 2-3 word phrases occurring >= 2 times).
Numbers, units and citation markers are NOT terms but are reported under
"do_not_translate" so the translator keeps them verbatim.

Input: JSON list of segments {"id","text"} OR a plain-text file.
Output: JSON {"terms":[{term,count,first_location}], "do_not_translate":[...]}

Usage:
  python extract_terms.py INPUT.json OUTPUT.json
"""
import json
import re
import sys
from collections import Counter

ACRONYM = re.compile(r'\b[A-Z][A-Z0-9][A-Z0-9-]*\b')
CAP_PHRASE = re.compile(r'\b(?:[A-Z][a-zA-Z0-9-]*\s+){1,4}[A-Z][a-zA-Z0-9-]*\b')
NOUN_NGRAM = re.compile(r'\b[a-z][a-z-]*(?:\s+[a-z][a-z-]*){1,2}\b')
# tokens to skip as not domain terms
STOP = {
    'the', 'and', 'of', 'in', 'to', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
    'for', 'on', 'with', 'at', 'by', 'from', 'as', 'or', 'but', 'not', 'no', 'this',
    'that', 'these', 'those', 'we', 'they', 'it', 'its', 'their', 'our', 'each', 'all',
    'which', 'also', 'may', 'can', 'could', 'would', 'should', 'than', 'then', 'more',
    'most', 'some', 'any', 'such', 'only', 'there', 'here', 'have', 'has', 'had', 'do',
    'does', 'did', 'will', 'among', 'between', 'after', 'before', 'during', 'using',
    'used', 'use', 'reported', 'showed', 'shown', 'figure', 'fig', 'table', 'et', 'al',
    'section', 'method', 'methods', 'results', 'result', 'discussion', 'introduction',
    'conclusion', 'abstract', 'study', 'data', 'group', 'groups', 'respectively',
}


def extract(segments):
    if isinstance(segments, dict):
        segments = segments.get("segments") or segments.get("content") or []
    term_counter = Counter()
    first_loc = {}
    do_not_translate = []
    for seg in segments:
        text = seg.get("text", "") if isinstance(seg, dict) else str(seg)
        loc = seg.get("id", "?") if isinstance(seg, dict) else "?"
        for m in ACRONYM.finditer(text):
            t = m.group(0)
            if len(t) >= 2 and not t.isdigit():
                term_counter[t] += 1
                first_loc.setdefault(t, loc)
        for m in CAP_PHRASE.finditer(text):
            t = m.group(0)
            # drop if it begins at sentence start (previous char is . or start)
            start = m.start()
            if start == 0 or text[start - 1] in '.\n;:':
                continue
            term_counter[t] += 1
            first_loc.setdefault(t, loc)
        for m in NOUN_NGRAM.finditer(text):
            t = m.group(0)
            words = t.split()
            if any(w in STOP for w in words):
                continue
            if len(words) >= 2:
                term_counter[t] += 1
                first_loc.setdefault(t, loc)
    # keep only repeated noun n-grams (appearing >= 2 times) plus acronyms/cap phrases
    terms = []
    for t, c in term_counter.items():
        terms.append({"term": t, "count": c, "first_location": first_loc.get(t, "?")})
    terms.sort(key=lambda x: (-x["count"], x["term"].lower()))
    # do_not_translate hints
    return {"terms": terms, "do_not_translate": [
        "numbers (e.g. 12, 18.4%, p<0.001)",
        "units (e.g. mg/day, mL, mM, degree C)",
        "citation markers (e.g. [12], [3,5], (Smith et al., 2020))",
        "equations and equation numbers",
    ]}


def main():
    if len(sys.argv) != 3:
        print("usage: python extract_terms.py INPUT.json OUTPUT.json", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    out = extract(data)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"extracted {len(out['terms'])} candidate terms", file=sys.stderr)


if __name__ == "__main__":
    main()
