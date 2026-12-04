from app.parsers.damaged_text import repair
from app.parsers.hybrid_parser import _attach_text_layer, _repair_remaining_glyphs
from app.parsers.textlayer import read_page
import pymupdf


def test_only_unknown_glyphs_are_replaced_inside_layout_region():
    with pymupdf.open() as doc:
        page = doc.new_page(width=400, height=500)
        page.insert_text((30, 40), "rate 2 and fee 5")
        page.insert_text((30, 140), "rate 9 and fee 8")
        block = {"type": "paragraph", "text": "Note: rate \ufffd and fee \ufffd!", "regions": [
            {"pageIndex": 0, "bbox": {"x0": .05, "x1": .4, "y0": .04, "y1": .1}}]}
        layers = [read_page(page, 0)]
        _attach_text_layer(block, layers, {"kept": 0, "replaced": 0})
        assert block["text"] == "Note: rate \ufffd and fee \ufffd!"
        ocr_result = {**block, "text": "OCR spelled both values differently"}
        _repair_remaining_glyphs([block, ocr_result])
        assert block["text"] == "Note: rate 2 and fee 5!"
        assert ocr_result["text"] == "OCR spelled both values differently"


def test_cell_evidence_is_read_before_claiming_the_table_and_applied_after_ocr():
    from types import SimpleNamespace
    from docling_core.types.doc import TableData
    from app.parsers.docling_parser import _table_text

    with pymupdf.open() as doc:
        page = doc.new_page(width=200, height=200)
        page.insert_text((20, 35), "rate 2")
        page.insert_text((110, 35), "rate 9")
        cells = [{"text": "rate \ufffd", "start_col_offset_idx": c, "end_col_offset_idx": c + 1,
                  "start_row_offset_idx": 0, "end_row_offset_idx": 1,
                  "bbox": {"l": x, "t": 15, "r": x + 50, "b": 42, "coord_origin": "TOPLEFT"}}
                 for c, x in enumerate((18, 108))]
        item = SimpleNamespace(data=TableData(num_rows=1, num_cols=2, table_cells=cells))
        original = _table_text(item)
        block = {"type": "table", "text": original, "_damaged_table": item, "regions": [
            {"pageIndex": 0, "bbox": {"x0": .05, "x1": .95, "y0": .02, "y1": .25}}]}
        _attach_text_layer(block, [read_page(page, 0)], {"kept": 0, "replaced": 0})
        assert block["text"] == original and block["_chars"]
        _repair_remaining_glyphs([block])
        assert block["text"] == "| rate 2 | rate 9 |\n| --- | --- |"


def test_leaders_and_ambiguous_or_unusable_layer():
    assert repair("index \x08\ufffd\ufffd\ufffd2", "index ...2") == "index ...2"
    assert repair("a\ufffdb\ufffd \ufffd c", "axby z c") == "axby z c"
    assert repair("a\ufffdb", "axb ayb") == "a\ufffdb"
    assert repair("a\ufffdb", "a\ufffdb") == "a\ufffdb"


def test_table_covering_two_pages_releases_unused_cell_evidence():
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.new_page()
        box = {"x0": .1, "y0": .1, "x1": .8, "y1": .4}
        block = {"type": "table", "text": "| fee \ufffd |", "_damaged_table": object(),
                 "regions": [{"pageIndex": i, "bbox": box} for i in range(2)]}
        _attach_text_layer(block, [read_page(page, i) for i, page in enumerate(pdf)], {})
        assert "_damaged_table" not in block and "_repaired_table" not in block
        assert block["text"] == "| fee \ufffd |"
