"""Read undecodable glyphs from the same printed region without rewriting its healthy text."""
import re

DAMAGED = re.compile(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]+")


def _common_start(a: str, b: str) -> int:
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))


def repair(text: str, layer: str) -> str:
    if not DAMAGED.search(text) or not layer or DAMAGED.search(layer):
        return text
    reference = "".join(layer.split())
    if len(reference) > 8192:
        return text
    offsets = [i for i, ch in enumerate(text) if not ch.isspace() or DAMAGED.fullmatch(ch)]
    if len(offsets) == len(reference) and all(text[i] == ch or DAMAGED.fullmatch(text[i])
                                               for i, ch in zip(offsets, reference)):
        chars = list(text)
        for i, ch in zip(offsets, reference):
            chars[i] = ch
        return "".join(chars)

    def recover(match):
        span = match.group()
        left = "".join(text[max(0, match.start() - 48):match.start()].split())[-16:]
        right = "".join(text[match.end():match.end() + 48].split())[:16]
        widths = {len(span), span.count("\ufffd")}
        candidates = set()
        best = 0
        for width in widths:
            for start in range(len(reference) - width + 1):
                end = start + width
                before = _common_start(left[::-1], reference[max(0, start - len(left)):start][::-1])
                after = _common_start(right, reference[end:end + len(right)])
                if not before and not after:
                    continue
                # Prefer agreement on both sides. The edge of this exact PDF box also
                # anchors short labels whose only surviving letter is on one side.
                score = before + after + min(before, after) + int(not left and not start) + int(not right and end == len(reference))
                value = reference[start:end]
                if score > best:
                    candidates, best = {value}, score
                elif score == best:
                    candidates.add(value)
        if best >= 2 and len(candidates) == 1:
            return candidates.pop()
        if not left and not right and len(reference) in widths:
            return reference
        return span

    return DAMAGED.sub(recover, text)
