#!/usr/bin/env python3
"""Check source vs English back-translation for reviewable divergences.

Usage:
  python backtranslation_check.py ALIGNED.json BACK_TRANSLATION.json GLOSSARY.json|- OUTPUT.json

ALIGNED.json uses id/source. BACK_TRANSLATION.json is
[{"id":"input-b001","back_translation":"..."}, ...]. The script detects numeric,
citation, formula, negation and locked-term divergences; the model must still
write the actual semantic difference and correction list in extras.json.
"""
import json
import re
import sys
from collections import Counter

NUM = re.compile(r'(?<![A-Za-z])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?\s*[%％]?')
CITE = re.compile(r'\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]')
FORMULA = re.compile(r'\$\$[^$]+\$\$|\$[^$]*\$|\\[a-zA-Z]+(?:\{[^{}]*\})?')
NEG = ['not', 'no', 'never', 'without', 'unless', 'neither', 'nor', 'only', 'at most', 'at least']


def norm_num(value):
    return re.sub(r'[\s,]', '', value).replace('％', '%').lstrip('+').lower()


def rows(data, back=False):
    if isinstance(data, dict):
        data = data.get('segments') or data.get('result') or data.get('back_translation') or []
    out = {}
    for i, item in enumerate(data if isinstance(data, list) else []):
        if not isinstance(item, dict):
            continue
        text = item.get('back_translation') if back else item.get('source')
        text = text or item.get('text') or item.get('target') or ''
        out[str(item.get('id', f'index-{i}'))] = text
    return out


def contains_term(text, form):
    form = (form or '').strip()
    if not form:
        return False
    return bool(re.search(r'(?<![A-Za-z0-9-])' + re.escape(form) + r'(?![A-Za-z0-9-])', text.lower()))


def normalize_glossary(data):
    if isinstance(data, dict):
        for key in ('glossary', 'terms'):
            if isinstance(data.get(key), list):
                return data[key]
        return [{'term': str(k), 'translation': str(v)} for k, v in data.items()
                if isinstance(v, (str, int, float))]
    return data if isinstance(data, list) else []


def main():
    if len(sys.argv) != 5:
        print('usage: python backtranslation_check.py ALIGNED.json BACK_TRANSLATION.json GLOSSARY.json|- OUTPUT.json', file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding='utf-8') as f:
        original = rows(json.load(f))
    with open(sys.argv[2], encoding='utf-8') as f:
        back = rows(json.load(f), back=True)
    glossary = []
    if sys.argv[3] != '-':
        with open(sys.argv[3], encoding='utf-8') as f:
            glossary = normalize_glossary(json.load(f))

    checks = []
    for sid, src in original.items():
        tgt = back.get(sid)
        issues = []
        if tgt is None:
            issues.append('missing back-translation for segment')
            tgt = ''
        src_nums = Counter(norm_num(n) for n in re.findall(NUM, src))
        tgt_nums = Counter(norm_num(n) for n in re.findall(NUM, tgt))
        if src_nums != tgt_nums:
            issues.append(f"numbers differ: source={dict(src_nums)} back={dict(tgt_nums)}")
        if Counter(re.findall(CITE, src)) != Counter(re.findall(CITE, tgt)):
            issues.append('citation markers differ')
        if Counter(re.findall(FORMULA, src)) != Counter(re.findall(FORMULA, tgt)):
            issues.append('formula spans differ')
        for marker in NEG:
            a = len(re.findall(r'\b' + re.escape(marker) + r'\b', src.lower()))
            b = len(re.findall(r'\b' + re.escape(marker) + r'\b', tgt.lower()))
            if a != b:
                issues.append(f"negation/limit '{marker}' count differs: source={a} back={b}")
        for g in glossary:
            forms = [g.get('term', '')] + list(g.get('source_aliases') or [])
            forms = [x for x in forms if x]
            if any(contains_term(src, x) for x in forms) and not any(contains_term(tgt, x) for x in forms):
                issues.append(f"locked source term '{g.get('term')}' is absent or replaced in back-translation")
        checks.append({'id': sid, 'ok': not issues, 'issues': issues})
    for sid in sorted(set(back) - set(original)):
        checks.append({'id': sid, 'ok': False, 'issues': ['back-translation has no matching source segment']})
    summary = {'source_segments': len(original), 'back_segments': len(back),
               'pass': sum(1 for c in checks if c['ok']),
               'warn': sum(1 for c in checks if not c['ok'])}
    report = {'summary': summary, 'checks': checks,
              'note': 'These are surface-level divergence signals; semantic differences and corrections require model review.'}
    with open(sys.argv[4], 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({'summary': summary, 'report': sys.argv[4]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
