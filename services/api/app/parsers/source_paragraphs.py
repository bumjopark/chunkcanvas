"""Source paragraph boundaries for documents printed to PDF."""

import errno
import re
import zipfile
from pathlib import Path

from defusedxml import ElementTree
from lxml import html, etree

from .. import safeio
from .source_words import BREAKS

MAX_SOURCE_BYTES = 4 * 1024 * 1024
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def compact(text: str) -> str:
    return re.sub(r"[\s\u200b\u00ad]+", "", text)


def html_paragraphs(path: Path, *, soft_wraps: bool = False):
    root = html.parse(str(path)).find("body")
    if root is None:
        return
    parts = []
    for event, node in etree.iterwalk(root, events=("start", "end")):
        if node.tag in BREAKS and not (soft_wraps and node.tag == "br" and node.get("data-soft-wrap") == "1") and parts:
            yield "".join(parts)
            parts.clear()
        text = node.text if event == "start" else node.tail
        if text:
            parts.append(text)
    if parts:
        yield "".join(parts)


def word_paragraphs(path: Path):
    with zipfile.ZipFile(path) as archive:
        with archive.open("word/document.xml") as doc:
            for _, node in ElementTree.iterparse(doc, events=("end",)):
                if node.tag == WORD + "p":
                    yield "".join(el.text or "" for el in node.iter(WORD + "t"))
                    node.clear()


def nested_word_lists(path: Path) -> dict:
    """Identify explicitly nested Word paragraphs by their unambiguous printed body."""
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > MAX_SOURCE_BYTES:
            return {}
        with archive.open(info) as doc:
            root = ElementTree.parse(doc).getroot()
    entries = {}
    previous = None
    for node in root.iter(WORD + "p"):
        text = compact("".join(el.text or "" for el in node.iter(WORD + "t")))
        numbering = node.find(f"{WORD}pPr/{WORD}numPr")
        level = numbering.find(WORD + "ilvl") if numbering is not None else None
        num = numbering.find(WORD + "numId") if numbering is not None else None
        indent = node.find(f"{WORD}pPr/{WORD}ind")
        hint = None
        if num is not None and num.get(WORD + "val", "0") != "0" and level is not None:
            value = level.get(WORD + "val")
            if value and re.fullmatch(r"[1-8]", value):
                hint = (int(value), None)
        elif previous and numbering is None and indent is not None and re.fullmatch(r"[1-9][0-9]*", indent.get(WORD + "left", "")):
            hint = (previous[0] + 1, previous[1])
        if text:
            entries[text] = hint if entries.get(text, hint) == hint else None
        previous = (hint[0], text) if hint and hint[1] is None and text else None
    hints = {k: (*v, False) for k, v in entries.items() if v}
    # A printed open-circle bullet in a symbol font may be decoded as a Latin o.
    for k, v in entries.items():
        if v and not v[1] and 'o' + k not in entries:
            hints['o' + k] = (*v, True)
    return hints


def apply_word_lists(blocks, hints):
    from .textlayer import strip_prefix

    previous = None
    for b in blocks:
        text = b['text']
        hint = hints.get(compact(text))
        if hint and b['type'] in ('list_item', 'paragraph'):
            depth, parent, bullet = hint
            if parent:
                lines = b.get('lines') or []
                prior = (previous or {}).get('lines') or []
                if (previous and previous.get('_listDepth') == depth - 1 and compact(previous['text']) == parent
                        and prior and lines and prior[-1]['pageIndex'] == lines[0]['pageIndex']
                        and prior[0]['xs'] and lines[0]['xs']
                        and abs(prior[0]['xs'][0] - lines[0]['xs'][0]) < .006):
                    b['type'], b['_listDepth'] = 'paragraph', depth
            elif b['type'] == 'list_item' and (not bullet or text.startswith('o ')):
                if bullet:
                    b['text'], b['lines'] = strip_prefix(text, b.get('lines') or [], 1)
                b['_listDepth'] = depth
        previous = b


def read_paragraphs(path: Path) -> str | None:
    """An absent, oversized or incomplete optional hint leaves the PDF usable."""
    try:
        return safeio.read_bytes(path, MAX_SOURCE_BYTES).decode("utf-8")
    except (FileNotFoundError, UnicodeDecodeError):
        return None
    except OSError as exc:
        if exc.errno == errno.EFBIG:
            return None
        raise


def write_paragraphs(path: Path, paragraphs) -> None:
    with path.open("wb") as out:
        for paragraph in paragraphs:
            text = compact(paragraph).encode("utf-8")
            if not text:
                continue
            if out.tell() + len(text) + 1 > MAX_SOURCE_BYTES:
                break
            out.write(text + b"\n")


def split_printed_paragraphs(blocks, source: str):
    """Layout sometimes assigns several source paragraphs to a single multi-region item."""
    starts = {p[:32] for p in source.splitlines() if p}
    output = []
    for block in blocks:
        lines = block.get("lines") or []
        text = block["text"]
        if block["type"] not in ("paragraph", "list_item", "caption") or len(lines) < 2:
            output.append(block)
            continue
        cuts = [i for i, line in enumerate(lines) if i and
                compact(text[line["start"]:line["end"]])[:32] in starts and
                not continues(text[max(0, line["start"] - 96):line["start"]], text[line["start"]:line["start"] + 96], source)]
        if not cuts:
            output.append(block)
            continue
        for first, end in zip([0, *cuts], [*cuts, len(lines)]):
            part = lines[first:end]
            start = part[0]["start"]
            regions = []
            for line in part:
                box = line["bbox"]
                if not regions or regions[-1]["pageIndex"] != line["pageIndex"] or box["y0"] < regions[-1]["bbox"]["y0"]:
                    regions.append({"pageIndex": line["pageIndex"], "bbox": dict(box)})
                else:
                    combined = regions[-1]["bbox"]
                    for key in box:
                        combined[key] = (min if key.endswith("0") else max)(combined[key], box[key])
            output.append({**block, "text": text[start:part[-1]["end"]], "regions": regions,
                           "lines": [{**line, "start": line["start"] - start, "end": line["end"] - start}
                                     for line in part]})
    return output


def continues(left: str, right: str, source: str) -> bool:
    """The adjoining printed ends occur together inside one source paragraph."""
    tail = compact(left[-96:])[-32:]
    head = compact(right[:96])[:32]
    return bool(tail and head and tail + head in source and tail + "\n" + head not in source)
