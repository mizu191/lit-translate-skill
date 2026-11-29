#!/usr/bin/env python3
"""Independently validate the final result against case.json and local artifacts.

Usage:
  python validate_result.py /input/case.json /app/output/result.json

Exit 0: structurally complete success, or an honestly marked partial result.
Exit 1: case_id mismatch, missing/null required fields on success, empty success,
        duplicate segment IDs, missing evidence, or missing declared artifacts.
"""
import json
import os
import sys
from collections import Counter

from make_result import contract_fields, contract_spec, segments_of


def main():
    if len(sys.argv) != 3:
        print('usage: python validate_result.py CASE.json RESULT.json', file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding='utf-8') as f:
        case = json.load(f)
    result_path = sys.argv[2]
    with open(result_path, encoding='utf-8') as f:
        result = json.load(f)

    expected_id = case.get('case_id') or case.get('caseId') or case.get('id')
    contract = case.get('output_contract') or case.get('outputContract') or {}
    required = contract_fields(contract)
    errors = []
    warnings = []
    status = result.get('status')

    if result.get('case_id') != expected_id:
        errors.append(f"case_id mismatch: expected {expected_id!r}, got {result.get('case_id')!r}")
    if status not in {'success', 'partial', 'unable', 'refused'}:
        errors.append('invalid status')
    for field in required:
        if field not in result:
            errors.append(f"required contract field absent: {field}")
            continue
        value = result[field]
        if value is None:
            message = f"required contract field is null: {field}"
            (errors if status == 'success' else warnings).append(message)
            continue
        item_spec = contract_spec(contract, field).get('items')
        if isinstance(value, list) and isinstance(item_spec, dict):
            item_type = item_spec.get('type')
            nested_required = item_spec.get('required') or []
            for i, item in enumerate(value):
                if item_type in {'string', 'str', 'text'} and not isinstance(item, str):
                    errors.append(f"{field}[{i}] must be a string")
                if item_type == 'object' and not isinstance(item, dict):
                    errors.append(f"{field}[{i}] must be an object")
                if isinstance(item, dict):
                    for name in nested_required:
                        if name not in item or item[name] is None:
                            message = f"required nested field is missing/null: {field}[{i}].{name}"
                            (errors if status == 'success' else warnings).append(message)

    segments = segments_of(result.get('result'))
    if status == 'success' and not segments:
        errors.append('success result contains no translation segments')
    ids = [str(seg.get('id', '?')) for seg in segments]
    duplicates = sorted(k for k, v in Counter(ids).items() if v > 1)
    if duplicates:
        errors.append(f"duplicate segment IDs: {duplicates}")
    missing_evidence = [seg.get('id') for seg in segments
                        if not seg.get('evidence') and seg.get('page') is None and seg.get('block') is None]
    if missing_evidence:
        errors.append(f"segments without evidence: {missing_evidence}")

    out_dir = os.path.dirname(os.path.abspath(result_path))
    for key, name in (result.get('artifacts') or {}).items():
        if isinstance(name, str) and not os.path.exists(os.path.join(out_dir, name)):
            errors.append(f"declared artifact missing: {key} -> {name}")
    if not os.path.exists(os.path.join(out_dir, 'bilingual.md')):
        errors.append('bilingual.md missing')

    verification = result.get('verification') or {}
    summary = verification.get('summary') if isinstance(verification, dict) else None
    if isinstance(summary, dict):
        unresolved = summary.get('human_confirmation_count', 0)
        if status == 'success' and unresolved and not result.get('uncertainty'):
            errors.append('verification warnings remain but uncertainty is empty')

    report = {'valid': not errors, 'status': status, 'case_id': result.get('case_id'),
              'required_fields': required, 'segments': len(segments),
              'errors': errors, 'warnings': warnings}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
