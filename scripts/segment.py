#!/usr/bin/env python3
"""Segment extracted text blocks into translation paragraphs with stable IDs.

Input (JSON): list of blocks, each with keys:
  page: int, block: str, text: str, kind: str (optional; default "body")
Output (JSON): list of segments:
  {"id":"p03-b012","page":3,"block":"b012","kind":"body","text":"..."}

Merges blocks that form one paragraph across a line/page/column break:
  - a block whose text does not end with sentence-terminal punctuation,
  - followed by a block whose text begins lowercase (continuation),
  - are joined with a single space.
Also merges a block ending with a hyphen (line-broken word) by re-joining.

Usage:
  python segment.py INPUT.json OUTPUT.json
"""
import json
import re
import sys

TERMINAL = re.compile(r'[.!?;:]["\')\]]?\s*$')
ENDS_HYPHEN = re.compile(r'-\s*$')
STARTS_LOWER = re.compile(r'^[a-z]')


def segment(blocks):
    segments = []
    for b in blocks:
        text = (b.get("text") or "").strip()
        if not text:
            continue
        page = b.get("page")
        block = b.get("block") or b.get("id") or "b000"
        kind = b.get("kind") or "body"
        if segments:
            prev = segments[-1]
            same_zone = (prev["kind"] == kind)
            continuation = (
                same_zone
                and prev["text"]
                and not TERMINAL.search(prev["text"])
                and (STARTS_LOWER.match(text) or ENDS_HYPHEN.search(prev["text"]))
            )
            if ENDS_HYPHEN.search(prev["text"]):
                prev["text"] = prev["text"][:-1] + text
                prev["pages"] = sorted(set(prev.get("pages", [prev["page"]]) + [page]))
                continue
            if continuation:
                prev["text"] = prev["text"] + " " + text
                prev["pages"] = sorted(set(prev.get("pages", [prev["page"]]) + [page]))
                continue
        seg_id = f"p{int(page):02d}-{block}" if isinstance(page, int) else f"p{page}-{block}"
        segments.append({
            "id": seg_id,
            "page": page,
            "block": block,
            "kind": kind,
            "text": text,
            "pages": [page],
        })
    # drop transient 'pages' when it equals a single page
    for s in segments:
        if len(s.get("pages", [])) <= 1:
            s.pop("pages", None)
    return segments


def main():
    if len(sys.argv) != 3:
        print("usage: python segment.py INPUT.json OUTPUT.json", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f:
        blocks = json.load(f)
    if isinstance(blocks, dict):
        blocks = blocks.get("blocks") or blocks.get("content") or []
    out = segment(blocks)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"segmented {len(blocks)} blocks into {len(out)} paragraphs", file=sys.stderr)


if __name__ == "__main__":
    main()
