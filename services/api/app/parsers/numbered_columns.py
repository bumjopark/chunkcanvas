"""Recover a reversed pair of numbered columns when both native text and geometry agree."""
import re
from collections import defaultdict

NUMBER = re.compile(r"^(\d{1,3})\.\s")
BODY = {"section_header", "paragraph", "list_item"}


def order_numbered_columns(blocks, texts):
    by_page = defaultdict(list)
    for i, b in enumerate(blocks):
        if len(b["regions"]) == 1 and b["type"] == "section_header" and (m := NUMBER.match(b["text"])):
            by_page[b["regions"][0]["pageIndex"]].append((i, int(m[1])))
    for page, headers in by_page.items():
        if len(headers) < 4:
            continue
        drops = [i for i in range(1, len(headers)) if headers[i][1] < headers[i-1][1]]
        if len(drops) != 1 or not 2 <= drops[0] <= len(headers) - 2:
            continue
        right, left = headers[:drops[0]], headers[drops[0]:]
        numbers = [n for _, n in left + right]
        if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            continue

        def box(index):
            return blocks[index]["regions"][0]["bbox"]

        first, pivot = right[0][0], left[0][0]
        rbox, lbox = box(first), box(pivot)
        if abs(lbox["y0"] - rbox["y0"]) > min(lbox["y1"] - lbox["y0"], rbox["y1"] - rbox["y0"]):
            continue
        left_edge = max(box(i)["x1"] for i, _ in left)
        right_edge = min(box(i)["x0"] for i, _ in right)
        if left_edge >= right_edge:
            continue
        gap = (left_edge + right_edge) / 2
        pt = texts[page]
        rank = {id(c): i for i, line in enumerate(pt.fragments) for c in line.chars}

        def ranks(b):
            return [rank[id(c)] for c in b.get("_chars", ()) if c.c.strip() and id(c) in rank]

        def in_column(i, on_left):
            b = blocks[i]
            return (b["type"] in BODY and len(b["regions"]) == 1 and b["regions"][0]["pageIndex"] == page
                    and (box(i)["x1"] < gap if on_left else box(i)["x0"] > gap))

        if not all(in_column(i, False) for i in range(first, pivot)):
            continue
        if not all(in_column(i, True) for i in range(pivot, left[-1][0] + 1)):
            continue
        right_ranks = [ranks(b) for b in blocks[first:pivot]]
        if not all(right_ranks):
            continue
        first_right = min(min(rs) for rs in right_ranks)
        end = left[-1][0] + 1
        while end < len(blocks) and blocks[end]["type"] in {"paragraph", "list_item"} and in_column(end, True):
            if not (rs := ranks(blocks[end])) or max(rs) >= first_right:
                break
            end += 1
        left_ranks = [ranks(b) for b in blocks[pivot:end]]
        if all(left_ranks) and max(max(rs) for rs in left_ranks) < first_right:
            blocks[first:end] = blocks[pivot:end] + blocks[first:pivot]
