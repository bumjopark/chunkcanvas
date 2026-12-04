from app.parsers.base import _merge_continuations
from app.parsers.source_paragraphs import html_paragraphs, split_printed_paragraphs, write_paragraphs


def block(text, page):
    return {"type": "paragraph", "text": text, "regions": [
        {"pageIndex": page, "bbox": {"x0": 0.1, "x1": 0.9, "y0": 0.2, "y1": 0.3}}]}


def test_printed_paragraphs_survive_soft_page_breaks(tmp_path):
    page = tmp_path / "document.html"
    page.write_text("<html><body><p>alpha</p><p>rec<b>ord</b> continued</p><p>next row</p></body></html>")
    source = tmp_path / "source.txt"
    write_paragraphs(source, html_paragraphs(page))
    blocks = [block("alpha", 0), block("record", 0), block("continued", 1), block("next row", 2)]
    out = _merge_continuations(blocks, flow=True, source_paragraphs=source.read_text())
    assert [b["text"] for b in out] == ["alpha", "record continued", "next row"]
    # The same two words also occur inside another paragraph. Their explicit break wins.
    source.write_text("first\nsecond\nfirstsecond\n")
    assert len(_merge_continuations([block("first", 0), block("second", 1)], flow=True,
                                    source_paragraphs=source.read_text())) == 2


def test_legacy_flow_without_source_evidence_joins_same_page_column_tail():
    a = block("The second column continues with part", 0)
    b = block("of its paragraph.", 0)
    assert len(_merge_continuations([a.copy(), b], flow=True)) == 1
    assert len(_merge_continuations([a.copy(), b], flow=True,
                                    source_paragraphs="Thesecondcolumncontinueswithpart\nofitsparagraph.\n")) == 2


def test_separate_source_captions_inside_one_layout_box():
    b = block("first labellower label", 0)
    b["lines"] = [{"start": a, "end": z, **b["regions"][0]} for a, z in ((0, 11), (11, 22))]
    out = split_printed_paragraphs([b], "firstlabel\nlowerlabel\n")
    assert [p["text"] for p in out] == ["first label", "lower label"]
    assert [p["lines"][0]["start"] for p in out] == [0, 0]


def test_published_and_reused_source_hints_are_bounded_utf8(tmp_path):
    from app.config import Settings
    from app.storage import Storage
    from app.parsers.source_paragraphs import MAX_SOURCE_BYTES

    storage = Storage(Settings(data_dir=tmp_path / "data"))
    doc_id = "p" * 24
    parent = storage.doc_dir(doc_id)
    parent.mkdir()
    storage.write_json(doc_id, "job.json", {})
    converted = tmp_path / "converted"
    converted.mkdir()
    (converted / "source.pdf").write_bytes(b"%PDF-test")
    name = "source-paragraphs.txt"
    for contents, valid in [(b"x" * MAX_SOURCE_BYTES, True), (b"x" * (MAX_SOURCE_BYTES + 1), False),
                            (b"\xff", False)]:
        (converted / name).write_bytes(contents)
        storage.publish_prepared(doc_id, converted)
        assert (parent / name).exists() == valid
        # A document saved by an earlier version may already contain this sidecar.
        (parent / name).write_bytes(contents)
        with storage.job_workspace(doc_id) as work:
            assert (work / name).exists() == valid
            if valid:
                assert (work / name).read_bytes() == contents


def test_first_parse_keeps_readable_pdf_when_paragraph_hint_is_incomplete(tmp_path):
    import json
    from types import SimpleNamespace
    from app.parse_job import _parse
    from pdfs import text_pdf

    (tmp_path / "source.pdf").write_bytes(text_pdf(text="A readable paragraph."))
    (tmp_path / "source-paragraphs.txt").write_bytes(b"partial\xe2")
    (tmp_path / "job.json").write_text(json.dumps({"id": "test", "filename": "report.pdf", "fileHash": "test"}))
    args = SimpleNamespace(parser="pymupdf", defer_ocr=False, figures=0)
    assert _parse(args, tmp_path, None) == 0
    result = json.loads((tmp_path / "parsed.json").read_text())
    assert any("A readable paragraph." in b["text"] for b in result["blocks"])
