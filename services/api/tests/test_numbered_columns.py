from types import SimpleNamespace

from app.parsers.numbered_columns import order_numbered_columns


def test_column_swap_needs_consecutive_headings_and_independent_glyph_order():
    groups, fragments = [], []
    for n in range(1, 5):
        x, y = (.1 if n <= 2 else .55), (.2 if n % 2 else .5)
        group = []
        for kind, text, top in (("section_header", f"{n}. Part", y), ("paragraph", "body", y + .05)):
            glyph = SimpleNamespace(c="x")
            box = {"x0": x, "x1": x + .3, "y0": top, "y1": top + .04}
            fragments.append(SimpleNamespace(chars=[glyph]))
            group.append({"text": text, "type": kind, "regions": [{"pageIndex": 0, "bbox": box}], "_chars": [glyph]})
        groups.extend(group)
    inverted = groups[4:] + groups[:4]
    actual = list(inverted)
    order_numbered_columns(actual, [SimpleNamespace(fragments=fragments[4:] + fragments[:4])])
    assert actual == inverted
    order_numbered_columns(actual, [SimpleNamespace(fragments=fragments)])
    assert actual == groups
