import pytest

from app.convert import page_html, text_body
from app.parsers.source_paragraphs import compact, html_paragraphs


def extracted(tmp_path, text):
    path = tmp_path / "page.html"
    path.write_text(page_html(text_body(text)), encoding="utf-8")
    return [compact(p) for p in html_paragraphs(path, soft_wraps=True) if compact(p)]


def test_korean_prose_wraps_stay_together_but_blank_line_starts_a_paragraph(tmp_path):
    lines = ["오늘 오전에 담당자가 현장에서 직접 읽은 자료의 주요 내용을 함께 확인하고",
             "오후 회의에서 원본 문장과 결과를 비교하여 다음 절차를 논의할 예정이다."]
    assert extracted(tmp_path, "\n".join(lines) + "\n\n마지막 문단.") == [compact("".join(lines)), "마지막문단."]


def test_short_lists_and_fixed_width_records_keep_their_breaks(tmp_path):
    lines = ["North station", "South station", "Platform four"]
    assert extracted(tmp_path, "\n".join(lines)) == [compact(v) for v in lines]
    rows = [f"{i:04}     ; sample # readings of the north station in spring" for i in range(4)]
    assert extracted(tmp_path, "\n".join(rows)) == [compact(v) for v in rows]


@pytest.mark.parametrize("end", [".", "!", "?"])
def test_two_spaces_after_a_sentence_preserve_wrapped_prose(tmp_path, end):
    lines = [f"The first reading is complete{end}  The remaining observations",
             "will be reviewed when the team returns from the station."]
    assert extracted(tmp_path, "\n".join(lines)) == [compact("".join(lines))]


@pytest.mark.parametrize("gap", ["  ", "   ", ".   ", "!    "])
def test_aligned_columns_keep_their_printed_breaks(tmp_path, gap):
    lines = [f"North station{gap}daily readings from the platform",
             f"South station{gap}daily readings from the platform"]
    assert extracted(tmp_path, "\n".join(lines)) == [compact(line) for line in lines]


@pytest.mark.parametrize(("first", "second", "join"), [
    ("\t", "", True), ("\t\t", "", False), ("", "\t", False),
    ("\tNorth\t", "", False), ("\tNorth | ", "", False),
])
def test_single_paragraph_indent_preserves_printed_tabs(tmp_path, first, second, join):
    lines = [first + "The complete field notes from the coastal station",
             second + "were sent to the team in time for the meeting."]
    text = "\n".join(lines)
    assert lines[0] in text_body(text)
    expected = [compact("".join(lines))] if join else [compact(line) for line in lines]
    assert extracted(tmp_path, text) == expected
