#!/usr/bin/env python3
"""Deterministic, recall-oriented checks for a bilingual translation.

The report is evidence for review, not a semantic proof. Every warning must be
resolved by the agent or copied into result.json's uncertainty list.

Usage:
  python verify_translation.py ALIGNED.json [GLOSSARY.json|-] OUTPUT.json

ALIGNED.json: [{"id","source","target","evidence":{...}}, ...]
GLOSSARY.json: [{"term","translation","source_aliases":[],
                 "forbidden_translations":[],"keep_original":false}, ...]
"""
import json
import re
import sys
from collections import Counter

NUM = re.compile(r'(?<![A-Za-z])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+-]?\d+)?\s*[%％]?')
CITE = re.compile(r'\[\s*\d+(?:\s*[-–,]\s*\d+)*\s*\]')
FORMULA = re.compile(r'\$\$[^$]+\$\$|\$[^$]*\$|\\[a-zA-Z]+(?:\{[^{}]*\})?')
FIGTAB = re.compile(r'\b(Fig(?:ure)?|Table)\.?\s+([S]?\d+[A-Za-z]?)\b', re.I)
CJK = re.compile(r'[\u3400-\u9fff]')

# Number-adjacent units; values are acceptable target-language renderings.
UNITS = {
    'mg/day': ('mg/day', 'mg/天', 'mg/日', '毫克/天', '毫克/日'),
    'mg/kg': ('mg/kg', '毫克/千克'), 'mg/mL': ('mg/mL', '毫克/毫升'),
    'µmol/L': ('µmol/L', 'μmol/L'), 'mmol/L': ('mmol/L',),
    'MHz': ('MHz', '兆赫'), 'GHz': ('GHz',), 'kHz': ('kHz',), 'Hz': ('Hz', '赫兹'),
    'mL': ('mL', 'ml', '毫升'), 'µL': ('µL', 'μL', '微升'), 'μL': ('μL', 'µL', '微升'),
    'mmol': ('mmol', '毫摩尔'), 'µmol': ('µmol', 'μmol', '微摩尔'),
    'mol': ('mol', '摩尔'), 'mM': ('mM',), 'nM': ('nM',), 'µM': ('µM', 'μM'),
    'mg': ('mg', '毫克'), 'kg': ('kg', '千克'), 'µg': ('µg', 'μg', '微克'),
    'ng': ('ng', '纳克'), 'g': ('g', '克'),
    'nm': ('nm', '纳米'), 'µm': ('µm', 'μm', '微米'), 'μm': ('μm', 'µm', '微米'),
    'mm': ('mm', '毫米'), 'cm': ('cm', '厘米'), 'km': ('km', '千米'), 'm': ('m', '米'),
    'kPa': ('kPa', '千帕'), 'MPa': ('MPa', '兆帕'), 'Pa': ('Pa', '帕'),
    'mV': ('mV', '毫伏'), 'kV': ('kV', '千伏'), 'V': ('V', '伏'),
    'mA': ('mA', '毫安'), 'A': ('A', '安'), 'kW': ('kW', '千瓦'), 'W': ('W', '瓦'),
    'min': ('min', '分钟'), 'ms': ('ms', '毫秒'), 'h': ('h', '小时'),
    's': ('s', '秒'), 'K': ('K', '开尔文'), '°C': ('°C', '℃', '摄氏度'),
    '℃': ('℃', '°C', '摄氏度'), 'rpm': ('rpm', '转/分钟'), 'bar': ('bar', '巴'),
}
UNIT_PATTERN = re.compile(
    r'(?P<num>[-+]?\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>' +
    '|'.join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + r')(?![A-Za-z])'
)

NEG_CN = {
    'not': ('不', '未', '无', '非'), 'no': ('不', '未', '无', '非'),
    'without': ('未', '没有', '无'), 'unless': ('除非',),
    'neither': ('既不', '均不'), 'nor': ('也不', '均不'),
    'only': ('仅', '只', '仅限'), 'at most': ('至多', '最多', '不超过'),
    'at least': ('至少', '不少于'), 'exclusively': ('仅', '专一', '独占'),
}
LIMIT_CN = {
    'all': ('所有', '全部', '均'), 'each': ('每个', '每', '各'),
    'any': ('任何', '任一'), 'some': ('一些', '部分', '某些'),
}


def norm_num(value):
    return re.sub(r'[\s,]', '', value).replace('％', '%').lstrip('+').lower()


def as_segments(data):
    if isinstance(data, dict):
        data = data.get('segments') or data.get('result') or data.get('translation') or []
    return data if isinstance(data, list) else []


def contains_term(text, form):
    """Match a source term with word boundaries instead of raw substring inclusion."""
    form = (form or '').strip()
    if not form:
        return False
    return bool(re.search(r'(?<![A-Za-z0-9-])' + re.escape(form) + r'(?![A-Za-z0-9-])', text.lower()))


def normalize_glossary(data):
    """Accept a term list, {glossary:[...]}, {terms:[...]}, or term->translation map."""
    if isinstance(data, dict):
        for key in ('glossary', 'terms'):
            if isinstance(data.get(key), list):
                return data[key]
        return [{'term': str(k), 'translation': str(v)} for k, v in data.items()
                if isinstance(v, (str, int, float))]
    return data if isinstance(data, list) else []


def check_negation(src, tgt):
    # These cues are for English -> Chinese only; skip Chinese -> English.
    if not CJK.search(tgt or ''):
        return []
    src_l = (src or '').lower()
    issues = []
    for eng, cues in {**NEG_CN, **LIMIT_CN}.items():
        if re.search(r'\b' + re.escape(eng) + r'\b', src_l) and not any(c in tgt for c in cues):
            issues.append(f"negation/quantifier '{eng}' has no expected Chinese cue")
    return issues


def check_units(src, tgt):
    issues = []
    for match in UNIT_PATTERN.finditer(src or ''):
        number = norm_num(match.group('num'))
        unit = match.group('unit')
        if number not in [norm_num(n) for n in re.findall(NUM, tgt or '')]:
            continue  # the number check already reports this
        if not any(alias in (tgt or '') for alias in UNITS[unit]):
            issues.append(f"unit '{unit}' attached to {number} is not preserved")
    return issues


def main():
    if len(sys.argv) not in (3, 4):
        print('usage: python verify_translation.py ALIGNED.json [GLOSSARY.json|-] OUTPUT.json', file=sys.stderr)
        sys.exit(2)
    aligned_path = sys.argv[1]
    glossary_path = sys.argv[2] if len(sys.argv) == 4 and sys.argv[2] != '-' else None
    output_path = sys.argv[-1]
    with open(aligned_path, encoding='utf-8') as f:
        aligned = as_segments(json.load(f))
    glossary = []
    if glossary_path:
        with open(glossary_path, encoding='utf-8') as f:
            glossary = normalize_glossary(json.load(f))

    checks = []
    human = []
    issue_counts = Counter()
    ids = [str(seg.get('id', '?')) for seg in aligned]
    duplicates = sorted(k for k, v in Counter(ids).items() if v > 1)
    term_rows = [{
        'term': g.get('term', ''), 'locked_translation': g.get('translation', ''),
        'occurrences': 0, 'covered': 0, 'missing_ids': [], 'forbidden_ids': [],
    } for g in glossary if g.get('term') and g.get('translation')]

    for index, seg in enumerate(aligned):
        src = seg.get('source') or seg.get('src') or ''
        tgt = seg.get('target') or seg.get('tgt') or seg.get('translation') or ''
        sid = str(seg.get('id', f'index-{index}'))
        issues = []

        if not tgt.strip():
            issues.append('empty target')
        elif re.sub(r'\W', '', src) == re.sub(r'\W', '', tgt) and len(src) > 20:
            issues.append('target is identical to source; possible untranslated segment')
        if not seg.get('evidence') and seg.get('page') is None and seg.get('block') is None:
            issues.append('missing source evidence/location')

        src_nums = Counter(norm_num(n) for n in re.findall(NUM, src))
        tgt_nums = Counter(norm_num(n) for n in re.findall(NUM, tgt))
        missing_nums = list((src_nums - tgt_nums).elements())
        added_nums = list((tgt_nums - src_nums).elements())
        if missing_nums or added_nums:
            issues.append(f"number mismatch: missing={missing_nums} added={added_nums}")
        issues += check_units(src, tgt)

        if Counter(re.findall(CITE, src)) != Counter(re.findall(CITE, tgt)):
            issues.append(f"citation markers differ: src={re.findall(CITE, src)} tgt={re.findall(CITE, tgt)}")
        if Counter(re.findall(FORMULA, src)) != Counter(re.findall(FORMULA, tgt)):
            issues.append('formula/LaTeX spans differ')
        for kind, number in re.findall(FIGTAB, src):
            is_fig = kind.lower().startswith('fig')
            zh = '图' if is_fig else '表'
            if not re.search(re.escape(number) + r'(?!\d)', tgt) or (zh not in tgt and kind.lower() not in tgt.lower()):
                issues.append(f"figure/table reference {kind} {number} may be altered")
        issues += check_negation(src, tgt)

        src_l = src.lower()
        for g, row in zip([g for g in glossary if g.get('term') and g.get('translation')], term_rows):
            forms = [g['term']] + list(g.get('source_aliases') or [])
            if not any(contains_term(src_l, form) for form in forms):
                continue
            row['occurrences'] += 1
            if g['translation'] in tgt:
                row['covered'] += 1
            else:
                row['missing_ids'].append(sid)
                issues.append(f"locked term '{g['term']}' lacks required translation '{g['translation']}'")
            for forbidden in g.get('forbidden_translations') or []:
                if forbidden in tgt:
                    row['forbidden_ids'].append(sid)
                    issues.append(f"term '{g['term']}' uses forbidden translation '{forbidden}'")

        for issue in issues:
            issue_counts[issue.split(':')[0].split(';')[0]] += 1
        checks.append({'id': sid, 'ok': not issues, 'issues': issues})
        if issues:
            human.append({'id': sid, 'detail': '; '.join(issues)})

    term_consistency = []
    for row in term_rows:
        verdict = 'ok'
        if row['forbidden_ids']:
            verdict = 'violation'
        elif row['missing_ids']:
            verdict = 'incomplete'
        row['verdict'] = verdict
        term_consistency.append(row)
        if verdict != 'ok':
            human.append({'id': f"glossary:{row['term']}",
                          'detail': f"coverage {row['covered']}/{row['occurrences']}; missing={row['missing_ids']}; forbidden={row['forbidden_ids']}"})
    for duplicate in duplicates:
        human.append({'id': duplicate, 'detail': 'duplicate segment id'})

    total_occurrences = sum(r['occurrences'] for r in term_rows)
    covered = sum(r['covered'] for r in term_rows)
    summary = {
        'segments': len(aligned),
        'pass': sum(1 for c in checks if c['ok']),
        'warn': sum(1 for c in checks if not c['ok']),
        'duplicate_ids': duplicates,
        'glossary_occurrences': total_occurrences,
        'glossary_covered': covered,
        'glossary_coverage': round(covered / total_occurrences, 4) if total_occurrences else None,
        'human_confirmation_count': len(human),
    }
    report = {'checks': checks, 'term_consistency': term_consistency,
              'human_confirmation': human, 'issue_counts': dict(issue_counts), 'summary': summary}
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({'summary': summary, 'report': output_path}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
