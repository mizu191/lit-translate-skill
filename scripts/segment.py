#!/usr/bin/env python3
"""Segment PDF blocks or a direct text/Markdown input into translation units.

Usage:
  python segment.py INPUT.(json|txt|md) OUTPUT.json

JSON input: [{"page":1,"block":"b003","text":"...","kind":"body"}, ...]
Plain text/Markdown: blank-line-delimited paragraphs are accepted directly, with
source="input" evidence. PDF line wraps are joined; a hyphenated line break is
rejoined without the hyphen. A nonterminal block followed by lowercase text is
treated as a continuation, which covers common cross-page/column splits.
"""
import json
import os
import re
import sys

TERMINAL = re.compile(r'[.!?;:。！？；：]["\')\]]?\s*$')
ENDS_HYPHEN = re.compile(r'-\s*$')
STARTS_LOWER = re.compile(r'^[a-z]')
MATHISH = re.compile(r'[$\\]|\\begin|\\frac|\\sum|\\int|\\partial|\\left|\\right|\\alpha|\\beta')


def normalize_text(text, kind='body'):
    text = (text or '').strip()
    preserve_lines = kind in {'formula', 'table', 'code'} or bool(MATHISH.search(text))
    if not preserve_lines:
        text = re.sub(r'(\w)-\n(\w)', r'\1\2', text)
        text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)
        text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def plain_blocks(text, source_name):
    chunks = re.split(r'\n\s*\n', text.replace('\r\n', '\n').replace('\r', '\n'))
    blocks = []
    for i, chunk in enumerate(chunks, 1):
        if chunk.strip():
            blocks.append({'page': None, 'block': f'b{i:03d}', 'text': chunk.strip(),
                           'kind': 'body', 'source': source_name})
    return blocks


def segment(blocks):
    segments = []
    for b in blocks:
        kind = b.get('kind') or 'body'
        text = normalize_text(b.get('text'), kind)
        if not text:
            continue
        page = b.get('page')
        block = b.get('block') or b.get('id') or 'b000'
        source = b.get('source')
        if segments:
            prev = segments[-1]
            same_zone = prev['kind'] == kind and prev.get('source') == source
            mathish = bool(MATHISH.search(prev['text']) or MATHISH.search(text))
            ends_hyphen = bool(ENDS_HYPHEN.search(prev['text']))
            continuation = (same_zone and not mathish and prev['text']
                            and not TERMINAL.search(prev['text'])
                            and (STARTS_LOWER.match(text) or ends_hyphen))
            if not mathish and ends_hyphen:
                prev['text'] = prev['text'][:-1] + text
                prev['pages'] = prev.get('pages', []) + ([page] if page is not None else [])
                continue
            if continuation:
                prev['text'] += ' ' + text
                prev['pages'] = prev.get('pages', []) + ([page] if page is not None else [])
                continue
        if isinstance(page, int):
            seg_id = f'p{page:02d}-{block}'
        else:
            seg_id = f'input-{block}'
        segments.append({'id': seg_id, 'page': page, 'block': block, 'kind': kind,
                         'source': source, 'text': text, 'pages': [page] if page is not None else []})
    for s in segments:
        s['pages'] = list(dict.fromkeys(s.get('pages', [])))
        if len(s['pages']) <= 1:
            s.pop('pages', None)
    return segments


def main():
    if len(sys.argv) != 3:
        print('usage: python segment.py INPUT.(json|txt|md) OUTPUT.json', file=sys.stderr)
        sys.exit(2)
    input_path, output_path = sys.argv[1], sys.argv[2]
    try:
        with open(input_path, encoding='utf-8') as f:
            blocks = json.load(f)
        if isinstance(blocks, dict):
            blocks = blocks.get('blocks') or blocks.get('content') or []
    except json.JSONDecodeError:
        with open(input_path, encoding='utf-8') as f:
            blocks = plain_blocks(f.read(), os.path.basename(input_path))
    out = segment(blocks)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f'segmented {len(blocks)} blocks into {len(out)} paragraphs', file=sys.stderr)


if __name__ == '__main__':
    main()
