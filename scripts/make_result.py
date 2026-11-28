#!/usr/bin/env python3
"""Assemble result.json and bilingual.md without inventing contract values.

Usage:
  python make_result.py CASE_ID_OR_CASE_JSON ALIGNED.json GLOSSARY.json STATUS \
      [UNCERTAINTY.json|-] [VERIFY.json|-] [EXTRAS.json|-]

EXTRAS.json contains real task-specific results such as answer, back_translation,
differences, corrections, or change_log. CASE_ID_OR_CASE_JSON may be a literal id
or the original case.json. OUT_DIR overrides /app/output for local testing.
"""
import json
import os
import shutil
import sys

CONTRACT_META = {'type', 'title', 'description', '$schema', 'additionalProperties',
                 'properties', 'required', 'fields', 'items', 'definitions'}


def load_json(path, default):
    if not path or path == '-' or not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def segments_of(data):
    if isinstance(data, dict):
        data = data.get('segments') or data.get('result') or data.get('translation') or []
    return data if isinstance(data, list) else []


def normalize_glossary(data):
    if isinstance(data, dict):
        for key in ('glossary', 'terms'):
            if isinstance(data.get(key), list):
                return data[key]
        return [{'term': str(k), 'translation': str(v)} for k, v in data.items()
                if isinstance(v, (str, int, float))]
    return data if isinstance(data, list) else []


def parse_contract(contract):
    if isinstance(contract, str):
        try:
            return json.loads(contract)
        except json.JSONDecodeError:
            return {}
    return contract


def contract_fields(contract):
    contract = parse_contract(contract)
    if not contract:
        return []
    if isinstance(contract, list):
        return [x if isinstance(x, str) else x.get('name') for x in contract
                if isinstance(x, str) or (isinstance(x, dict) and x.get('name'))]
    if not isinstance(contract, dict):
        return []
    if isinstance(contract.get('properties'), dict):
        required = contract.get('required')
        return list(required) if isinstance(required, list) else list(contract['properties'])
    if isinstance(contract.get('fields'), dict):
        return list(contract['fields'])
    if isinstance(contract.get('fields'), list):
        return [x if isinstance(x, str) else x.get('name') for x in contract['fields']
                if isinstance(x, str) or (isinstance(x, dict) and x.get('name'))]
    if isinstance(contract.get('required'), list):
        return list(contract['required'])
    return [k for k in contract if k not in CONTRACT_META]


def expected_type(contract, field):
    contract = parse_contract(contract)
    if not isinstance(contract, dict):
        return None
    spec = None
    if isinstance(contract.get('properties'), dict):
        spec = contract['properties'].get(field)
    elif isinstance(contract.get('fields'), dict):
        spec = contract['fields'].get(field)
    elif field in contract:
        spec = contract[field]
    if isinstance(spec, dict):
        return spec.get('type')
    if isinstance(spec, str) and spec.lower() in {'string', 'str', 'text', 'array', 'object'}:
        return {'str': 'string', 'text': 'string'}.get(spec.lower(), spec.lower())
    return None


def copy_artifact(path, out_dir, target_name):
    if not path or path == '-' or not os.path.exists(path):
        return None
    target = os.path.join(out_dir, target_name)
    if os.path.abspath(path) != os.path.abspath(target):
        shutil.copyfile(path, target)
    return target_name


def main():
    argv = sys.argv[1:]
    if len(argv) < 4:
        print('usage: python make_result.py CASE_ID_OR_CASE_JSON ALIGNED.json GLOSSARY.json STATUS '
              '[UNCERTAINTY.json|-] [VERIFY.json|-] [EXTRAS.json|-]', file=sys.stderr)
        sys.exit(2)

    case_arg = argv[0]
    case = load_json(case_arg, None) if os.path.exists(case_arg) else None
    if isinstance(case, dict):
        case_id = case.get('case_id') or case.get('caseId') or case.get('id') or ''
        contract = parse_contract(case.get('output_contract') or case.get('outputContract') or {})
    else:
        case_id, contract = case_arg, {}
    if not case_id:
        print('ERROR: case_id is empty', file=sys.stderr)
        sys.exit(2)

    aligned = segments_of(load_json(argv[1], []))
    glossary = normalize_glossary(load_json(argv[2], []))
    status = argv[3]
    if status not in {'success', 'partial', 'unable', 'refused'}:
        print('ERROR: STATUS must be success|partial|unable|refused', file=sys.stderr)
        sys.exit(2)
    uncertainty = load_json(argv[4] if len(argv) >= 5 else '-', [])
    verification = load_json(argv[5] if len(argv) >= 6 else '-', {})
    extras = load_json(argv[6] if len(argv) >= 7 else '-', {})
    if not isinstance(extras, dict):
        print('ERROR: EXTRAS.json must be an object', file=sys.stderr)
        sys.exit(2)

    evidence = []
    for seg in aligned:
        ev = seg.get('evidence') or {k: seg.get(k) for k in ('page', 'block', 'source') if seg.get(k) is not None}
        evidence.append({'id': seg.get('id'), **ev})
    source_text = '\n\n'.join(seg.get('source', '') for seg in aligned)
    target_text = '\n\n'.join(seg.get('target', '') for seg in aligned)

    result = {
        'case_id': case_id, 'status': status,
        'status_reason': '' if status == 'success' else 'see status_reason and uncertainty',
        'result': aligned, 'evidence': evidence, 'uncertainty': uncertainty,
        'glossary': glossary, 'verification': verification, 'change_log': [], 'artifacts': {},
    }
    # Only actual task results are merged; no schema/example text is used as data.
    for key, value in extras.items():
        result[key] = value

    known = {
        'case_id': case_id, 'status': result['status'],
        'result': aligned, 'translation': aligned, 'translations': aligned,
        'segments': aligned, 'paragraphs': aligned, 'bilingual': aligned,
        'source_text': source_text, 'source': source_text,
        'target_text': target_text, 'translated_text': target_text,
        'evidence': evidence, 'sources': evidence, 'source_locations': evidence,
        'uncertainty': uncertainty, 'uncertainties': uncertainty, 'limitations': uncertainty,
        'glossary': glossary, 'terms': glossary, 'terminology': glossary,
        'verification': verification, 'verification_report': verification,
        'change_log': result.get('change_log', []),
    }
    for field in contract_fields(contract):
        if field in result:
            continue
        if field in known:
            value = known[field]
            if expected_type(contract, field) == 'string' and not isinstance(value, str):
                if field in {'translation', 'translations', 'target_text', 'translated_text'}:
                    value = target_text
                elif field in {'source', 'source_text'}:
                    value = source_text
                else:
                    value = json.dumps(value, ensure_ascii=False)
            result[field] = value
        else:
            result[field] = None
            uncertainty.append({'type': 'missing_contract_field',
                                'detail': f"output_contract field '{field}' was not populated; manual completion required"})
    if any(u.get('type') == 'missing_contract_field' for u in uncertainty if isinstance(u, dict)) and result['status'] == 'success':
        result['status'] = 'partial'
        result['status_reason'] = 'one or more required output_contract fields could not be populated'

    out_dir = os.environ.get('OUT_DIR', '/app/output')
    os.makedirs(out_dir, exist_ok=True)
    result['metrics'] = {
        'segment_count': len(aligned), 'glossary_count': len(glossary),
        'uncertainty_count': len(uncertainty),
        'verification_summary': verification.get('summary') if isinstance(verification, dict) else None,
    }
    for source, name, key in [
        (argv[1], 'aligned.json', 'aligned_json'),
        (argv[2], 'glossary.json', 'glossary_json'),
        (argv[4] if len(argv) >= 5 else '-', 'uncertainty.json', 'uncertainty_json'),
        (argv[5] if len(argv) >= 6 else '-', 'verification.json', 'verification_json'),
        (argv[6] if len(argv) >= 7 else '-', 'extras.json', 'extras_json'),
    ]:
        copied = copy_artifact(source, out_dir, name)
        if copied:
            result['artifacts'][key] = copied
    result['artifacts']['bilingual_md'] = 'bilingual.md'

    with open(os.path.join(out_dir, 'result.json'), 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    lines = ['# 双语对照翻译', '', f'- case_id: {case_id}', f"- status: {result['status']}", '']
    lines += ['| id | source | target | evidence |', '|---|---|---|---|']
    for seg in aligned:
        src = (seg.get('source') or '').replace('|', '\\|').replace('\n', '<br>')
        tgt = (seg.get('target') or '').replace('|', '\\|').replace('\n', '<br>')
        ev = seg.get('evidence') or {}
        evs = ev.get('source') or f"p{ev.get('page', seg.get('page', '?'))}-{ev.get('block', seg.get('block', '?'))}"
        lines.append(f"| {seg.get('id', '?')} | {src} | {tgt} | {evs} |")
    lines += ['', '## 术语表', '', '| term | locked translation | first location |', '|---|---|---|']
    for g in glossary:
        lines.append(f"| {g.get('term', '')} | {g.get('translation', '')} | {g.get('first_location', '')} |")
    for key in ('answer', 'back_translation', 'differences', 'corrections'):
        if key in extras:
            lines += ['', f'## {key}', '', '```json', json.dumps(extras[key], ensure_ascii=False, indent=1), '```']
    lines += ['', '## 不确定项与需人工确认', '']
    for item in uncertainty:
        lines.append(f"- {json.dumps(item, ensure_ascii=False)}")
    if isinstance(verification, dict) and verification.get('human_confirmation'):
        lines += ['', '### 自动核验提示（须逐条解决或列入不确定项）', '']
        for item in verification['human_confirmation']:
            lines.append(f"- {item.get('id')}: {item.get('detail')}")
    with open(os.path.join(out_dir, 'bilingual.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    print(json.dumps({'result': os.path.join(out_dir, 'result.json'),
                      'segments': len(aligned), 'status': result['status'],
                      'extra_fields': sorted(extras),
                      'missing_contract_fields': [u for u in uncertainty if isinstance(u, dict) and u.get('type') == 'missing_contract_field']},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
