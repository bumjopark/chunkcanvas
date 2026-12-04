from app.parsers.dense_tables import dense_pages, verified_grids


class Page:
    rotation = 0

    def __init__(self, number, words):
        self.number, self.words = number, words

    def get_text(self, mode):
        assert mode == "words"
        return self.words


def test_repeated_printed_numeric_grids_require_a_detected_table():
    words = [(x, y, x + 3, y + 3, str(x)) for y in range(0, 240, 10) for x in range(10)]
    pages = [Page(0, words), Page(1, []), Page(2, words)]
    assert dense_pages(pages[:2]) == set()
    assert dense_pages(pages) == {0, 2}
    row = "| " + " | ".join(str(i) for i in range(10)) + " |"
    table = {"type": "table", "text": "\n".join([row] * 24), "regions": [{"pageIndex": 2}]}
    assert verified_grids([table, {**table, "type": "paragraph"}]) == {2}


def test_table_predictions_are_reused_only_for_identical_layout_and_words(tmp_path):
    from types import SimpleNamespace
    from docling.datamodel.base_models import Cluster, LayoutPrediction, TableStructurePrediction
    from docling_core.types.doc import BoundingBox, DocItemLabel
    from docling_core.types.doc.page import BoundingRectangle, TextCell
    from app.parsers.ocr_cache import OcrCache, table_inputs

    bbox = BoundingBox(l=1, t=10, r=20, b=1)
    word = TextCell(rect=BoundingRectangle.from_bounding_box(bbox), text="12", orig="12", from_ocr=False)
    cluster = Cluster(id=1, label=DocItemLabel.TABLE, bbox=bbox)
    page = SimpleNamespace(page_no=1, parsed_page=SimpleNamespace(word_cells=[word]),
                           predictions=SimpleNamespace(layout=LayoutPrediction(clusters=[cluster])))
    calls = []

    def predict(result, batch):
        calls.append(len(batch))
        return [TableStructurePrediction() for _ in batch]

    cache = OcrCache(tmp_path, True)
    run = cache.reuse_predictions("table", predict, TableStructurePrediction, table_inputs)
    run(None, [page])
    cache.recording = False
    run(None, [page])
    assert calls == [1]
    word.text = "12.35"
    run(None, [page])
    word.text = "12"
    cluster.bbox.l = 2
    run(None, [page])
    cluster.bbox.l = 1
    cluster.cells = [word]
    run(None, [page])
    assert calls == [1, 1, 1, 1]


def test_incomplete_cache_or_invalid_prediction_is_recomputed(tmp_path):
    from types import SimpleNamespace
    from docling.datamodel.base_models import TableStructurePrediction
    from app.parsers.ocr_cache import NAME, OcrCache

    path = tmp_path / NAME
    path.write_text("{")
    assert OcrCache(tmp_path, False).entries == {}
    path.write_text('{"table-1-":"unfinished prediction","table-2-":17,"native":"[{}]"}')
    cache = OcrCache(tmp_path, False)
    assert set(cache.entries) == {"table-1-"}
    page = SimpleNamespace(page_no=1)
    calls = []

    def predict(_, batch):
        calls.extend(batch)
        return [TableStructurePrediction()]

    run = cache.reuse_predictions("table", predict, TableStructurePrediction)
    assert run(None, [page]) == [TableStructurePrediction()]
    assert calls == [page]


def test_round_trip_native_cache_before_final_ids(tmp_path):
    import json
    from app.parsers.ocr_cache import OcrCache

    block = {"type": "table", "text": "| A | B |", "level": None, "regions": [],
             "source": {"parser": "pymupdf"}, "_marker": None}
    cache = OcrCache(tmp_path, True)
    cache.store("native", json.dumps([block]))
    cache.flush()
    assert json.loads(OcrCache(tmp_path, False).entries["native"]) == [block]
