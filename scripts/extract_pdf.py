#!/usr/bin/env python3
"""Fallback PDF text-layer extractor using the preinstalled pdftotext command.

Usage:
  python extract_pdf.py INPUT.pdf BLOCKS.json

Produces page/block locations for segment.py. It does not OCR scanned pages and
never guesses missing text; low-text pages are listed in the warnings field.
For two-column papers, prefer the platform PDF tool with bounding boxes when its
reading order is demonstrably better; inspect the extraction before translating.
"""
import json
import os
import re
import shutil
import subprocess
import sys


def kind_of(text):
    head = text.strip().split('\n', 1)[0].strip()
    if re.match(r'^(abstract|摘要)\b', head, re.I):
        return 'abstract'
    if re.match(r'^(fig(?:ure)?|table)\s*\.?\s*[S]?\d+', head, re.I):
        return 'caption' if head.lower().startswith(('fig', 'figure')) else 'table'
    if re.match(r'^\[\d+\]', head):
        return 'reference'
    if len(text) < 120 and not re.search(r'[.!?。！？]$', head):
        return 'heading'
    return 'body'


def main():
    if len(sys.argv) != 3:
        print('usage: python extract_pdf.py INPUT.pdf BLOCKS.json', file=sys.stderr)
        sys.exit(2)
    pdf, output = sys.argv[1], sys.argv[2]
    if not os.path.exists(pdf):
        print(f'ERROR: PDF not found: {pdf}', file=sys.stderr)
        sys.exit(2)
    exe = shutil.which('pdftotext')
    if not exe:
        print('ERROR: pdftotext unavailable; use the platform pdf-text-tool or OCR fallback', file=sys.stderr)
        sys.exit(3)
    proc = subprocess.run([exe, '-layout', '-enc', 'UTF-8', pdf, '-'],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode:
        print('ERROR: pdftotext failed: ' + proc.stderr.decode('utf-8', 'replace'), file=sys.stderr)
        sys.exit(proc.returncode)
    text = proc.stdout.decode('utf-8', 'replace')
    blocks = []
    warnings = []
    pages = text.split('\f')
    if pages and not pages[-1].strip():
        pages.pop()
    for page_no, page in enumerate(pages, 1):
        visible = re.sub(r'\s', '', page)
        if len(visible) < 20:
            warnings.append({'page': page_no, 'type': 'low_text_layer',
                             'detail': f'only {len(visible)} non-whitespace characters; OCR may be required'})
        chunks = re.split(r'\n\s*\n', page.replace('\r\n', '\n').replace('\r', '\n'))
        block_no = 0
        for chunk in chunks:
            chunk = chunk.strip('\n ')
            if not chunk.strip():
                continue
            block_no += 1
            blocks.append({'page': page_no, 'block': f'b{block_no:03d}',
                           'text': chunk, 'kind': kind_of(chunk),
                           'source': os.path.basename(pdf)})
    with open(output, 'w', encoding='utf-8') as f:
        json.dump({'source': os.path.basename(pdf), 'pages': len(pages),
                   'blocks': blocks, 'warnings': warnings}, f, ensure_ascii=False, indent=1)
    print(json.dumps({'pages': len(pages), 'blocks': len(blocks),
                      'warnings': warnings, 'output': output}, ensure_ascii=False))


if __name__ == '__main__':
    main()
