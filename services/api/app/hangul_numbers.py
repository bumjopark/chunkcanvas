"""List counters and number shapes shared by the binary and XML Hangul readers."""
from dataclasses import dataclass
import re

NAMES = ("DIGIT", "CIRCLED_DIGIT", "ROMAN_CAPITAL", "ROMAN_SMALL", "LATIN_CAPITAL", "LATIN_SMALL",
         "CIRCLED_LATIN_CAPITAL", "CIRCLED_LATIN_SMALL", "HANGUL_SYLLABLE", "CIRCLED_HANGUL_SYLLABLE",
         "HANGUL_JAMO", "CIRCLED_HANGUL_JAMO")
SYLLABLES = "가나다라마바사아자차카타파하"
JAMO = "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"


def number_shape(value: int, kind) -> str:
    if isinstance(kind, int):
        kind = NAMES[kind] if 0 <= kind < len(NAMES) else "DIGIT"
    if kind in ("ROMAN_CAPITAL", "ROMAN_SMALL") and 0 < value < 4000:
        left, parts = value, []
        for digit, spelling in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
                                (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                                (5, "V"), (4, "IV"), (1, "I")):
            count, left = divmod(left, digit)
            parts.append(spelling * count)
        roman = "".join(parts)
        return roman if kind == "ROMAN_CAPITAL" else roman.lower()
    alphabets = {"LATIN_CAPITAL": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "LATIN_SMALL": "abcdefghijklmnopqrstuvwxyz",
                 "HANGUL_SYLLABLE": SYLLABLES, "HANGUL_JAMO": JAMO}
    if (alphabet := alphabets.get(kind)) and value > 0:
        result = ""
        while value:
            value, index = divmod(value - 1, len(alphabet))
            result = alphabet[index] + result
        return result
    circles = {"CIRCLED_DIGIT": (0x2460, 20), "CIRCLED_LATIN_CAPITAL": (0x24b6, 26),
               "CIRCLED_LATIN_SMALL": (0x24d0, 26), "CIRCLED_HANGUL_SYLLABLE": (0x326e, 14),
               "CIRCLED_HANGUL_JAMO": (0x3260, 14)}
    if kind in circles:
        code, length = circles[kind]
        if 1 <= value <= length:
            return chr(code + value - 1)
    return str(value)


def bullet_char(value):
    if isinstance(value, int):
        value = chr(value) if 0 < value <= 0x10ffff else ""
    if value in ("\uf06c", "\uf09f"):
        return {"\uf06c": "●", "\uf09f": "•"}[value]
    return value if value and value.isprintable() else "•"


@dataclass(frozen=True)
class Level:
    pattern: str
    shape: str | int = "DIGIT"
    start: int = 1


class ListNumbers:
    def __init__(self):
        self.definitions = {}
        self.counts = {}

    def marker(self, kind, key, depth):
        levels = self.definitions.get(key, ())
        if not (0 <= depth < len(levels)):
            return ""
        counters = self.counts.setdefault((kind, key), [level.start - 1 for level in levels])
        counters[depth] += 1
        for i in range(depth + 1, len(levels)):
            counters[i] = levels[i].start - 1

        def field(match):
            index = int(match[1]) - 1
            if 0 <= index < len(levels):
                return number_shape(max(levels[index].start, counters[index]), levels[index].shape)
            return match[0]

        return re.sub(r"\^([1-9]\d*)", field, levels[depth].pattern)
