"""Reserve neural table recognition for pages without a large, readable native grid."""
from collections import Counter
import re

NUMBER = re.compile(r"[-+]?\d[\d,.]*%?")


def dense_pages(pdf) -> set[int]:
    candidates = set()
    for page in pdf:
        if page.rotation:
            continue
        rows = Counter(round(word[3] / 2) for word in page.get_text("words") if NUMBER.fullmatch(word[4]))
        if sum(count >= 8 for count in rows.values()) >= 24:
            candidates.add(page.number)
    # One numeric table is an ordinary layout task. Repeated grids dominate
    # a document's structure budget, particularly when they contain hundreds of cells.
    return candidates if len(candidates) >= 2 else set()


def verified_grids(blocks) -> set[int]:
    return {block["regions"][0]["pageIndex"] for block in blocks
            if block["type"] == "table" and block["regions"] and
            sum(NUMBER.fullmatch(cell.strip()) is not None for row in block["text"].splitlines()
                for cell in row.split("|")) >= 192}


def hybrid_pipeline(pages, deferred_ocr, cache):
    from docling.datamodel.base_models import LayoutPrediction, TableStructurePrediction
    from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline

    class HybridPipeline(StandardPdfPipeline):
        def _make_ocr_model(self, art_path):
            if deferred_ocr is None:
                return super()._make_ocr_model(art_path)
            # Use the installed OCR model's exact region selection without loading its weights.
            self.pipeline_options.do_ocr = False
            try:
                model = super()._make_ocr_model(art_path)
            finally:
                self.pipeline_options.do_ocr = True

            full_ocr = None

            def record_regions(result, batch):
                nonlocal full_ocr
                if cache is not None and not cache.recording:
                    if full_ocr is None:
                        full_ocr = super(HybridPipeline, self)._make_ocr_model(art_path)
                    yield from full_ocr(result, batch)
                    return
                for page in batch:
                    if page._backend and page._backend.is_valid():
                        if any(rect.area() > 0 for rect in model.get_ocr_rects(page)):
                            deferred_ocr.add(page.page_no)
                        else:
                            model.post_process_cells([], page, result)
                    yield page

            return record_regions

        def _init_models(self):
            super()._init_models()
            if cache:
                from .ocr_cache import table_inputs

                self.layout_model.predict_layout = cache.reuse_predictions(
                    "layout", self.layout_model.predict_layout, LayoutPrediction)
                self.table_model.predict_tables = cache.reuse_predictions(
                    "table", self.table_model.predict_tables, TableStructurePrediction, table_inputs)
            if not pages:
                return
            predict = self.table_model.predict_tables

            def predict_remaining(result, batch):
                other = [p for p in batch if p.page_no - 1 not in pages]
                predictions = iter(predict(result, other) if other else ())
                return [TableStructurePrediction() if p.page_no - 1 in pages else next(predictions) for p in batch]

            self.table_model.predict_tables = predict_remaining

    return HybridPipeline
