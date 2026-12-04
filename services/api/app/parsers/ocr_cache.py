"""Short-lived, bounded JSON cache shared only by the two passes of a single parse."""
import hashlib
import json
from pathlib import Path

from .. import safeio
from ..models import DocumentBlock

LIMIT = 16 * 1024 * 1024
NAME = "ocr-work.json"


def _valid_native(data: str) -> bool:
    """The native cache holds pre-finish blocks, without final IDs or reading order."""
    try:
        blocks = json.loads(data)
        if not isinstance(blocks, list):
            return False
        for i, block in enumerate(blocks):
            if not isinstance(block, dict):
                return False
            public = {k: v for k, v in block.items() if not k.startswith("_")}
            DocumentBlock.model_validate({**public, "id": str(i), "readingOrder": i}, strict=True)
        return True
    except (ValueError, RecursionError):
        return False


def table_inputs(page):
    """Key the printed table area and every text input the table model can read."""
    from docling_core.types.doc import DocItemLabel

    layout = page.predictions.layout
    if layout is None:
        return None
    tables = [c for c in layout.clusters if c.label in {DocItemLabel.TABLE, DocItemLabel.DOCUMENT_INDEX}]
    if not tables:
        return "empty"
    words = page.parsed_page.word_cells if page.parsed_page is not None else []
    if len(words) + sum(len(cluster.cells) for cluster in tables) > 5000:
        return None
    digest = hashlib.sha256(b"segmented" if page.parsed_page is not None else b"layout-only")
    for records in (tables, words):
        for record in records:
            digest.update(record.model_dump_json().encode())
            digest.update(b"\n")
        digest.update(b"\0")
    return digest.hexdigest()


class OcrCache:
    def __init__(self, folder: Path, recording: bool, *, keep_models: bool = False):
        self.path = folder / NAME
        self.recording = recording
        self.keep_models = keep_models
        self.converter = None
        self.entries = {}
        self.size = 0
        if not recording:
            try:
                entries = safeio.read_json(self.path, LIMIT)
                if isinstance(entries, dict):
                    self.entries = {k: v for k, v in entries.items() if isinstance(v, str)}
                    if "native" in self.entries and not _valid_native(self.entries["native"]):
                        del self.entries["native"]
            except (OSError, ValueError, RecursionError):
                pass  # A missing or incomplete optional cache is a cache miss.

    def store(self, key, data: str):
        size = len(data.encode("utf-8"))
        if self.recording and self.size + size <= LIMIT // 2:
            self.entries[key] = data
            self.size += size

    def flush(self):
        if self.recording and self.entries:
            data = json.dumps(self.entries, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            if len(data) <= LIMIT:
                self.path.write_bytes(data)

    def reuse_predictions(self, name, predict, model, signature=None):
        def run(result, batch):
            found = {}
            missing = []
            keys = {}
            for page in batch:
                stamp = signature(page) if signature else ""
                key = f"{name}-{page.page_no}-{stamp}" if stamp is not None else None
                keys[page.page_no] = key
                if not self.recording and key is not None and key in self.entries:
                    try:
                        found[page.page_no] = model.model_validate_json(self.entries[key])
                        continue
                    except ValueError:
                        pass
                missing.append(page)
            if missing:
                for page, value in zip(missing, predict(result, missing), strict=True):
                    found[page.page_no] = value
                    key = keys[page.page_no]
                    if self.recording and key is not None:
                        self.store(key, value.model_dump_json())
            return [found[page.page_no] for page in batch]

        return run
